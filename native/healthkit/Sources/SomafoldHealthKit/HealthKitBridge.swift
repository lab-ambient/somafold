import Foundation
import HealthKit

/// One source per HealthKit sample type. Tokens are supplied by the host app's secure storage.
public actor HealthKitBridge {
    public enum BridgeError: Error { case unavailable, unsupportedType, invalidServer, invalidReply, cursorConflict }
    private struct Pending: Codable {
        var body: Data
        var batchID: String
        var nextCursor: String
        var nextAnchor: Data
    }
    private struct State: Codable {
        var cursor: String?
        var anchor: Data?
        var pending: Pending?
    }
    private let store: HKHealthStore
    private let directory: URL
    private let session: URLSession
    private var busy = false

    public init(directory: URL, store: HKHealthStore = HKHealthStore(), session: URLSession = .shared) throws {
        self.directory = directory
        self.store = store
        self.session = session
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
    }

    public static var supportedTypes: Set<HKSampleType> {
        [HKObjectType.quantityType(forIdentifier: .stepCount)!,
         HKObjectType.quantityType(forIdentifier: .restingHeartRate)!,
         HKObjectType.quantityType(forIdentifier: .heartRateVariabilitySDNN)!,
         HKObjectType.categoryType(forIdentifier: .sleepAnalysis)!]
    }

    /// Read-only permission request. An empty read result is not proof that permission was denied.
    public func requestAuthorization() async throws {
        guard HKHealthStore.isHealthDataAvailable() else { throw BridgeError.unavailable }
        try await store.requestAuthorization(toShare: [], read: Set(Self.supportedTypes.map { $0 as HKObjectType }))
    }

    /// Call in the foreground, or from a host-managed HealthKit background delivery handler.
    /// On network failure, the exact pending body is replayed before another query is made.
    public func synchronize(type: HKSampleType, sourceID: String, server: URL, token: String,
                            timeZone: TimeZone = .current) async throws {
        guard !busy else { return }
        busy = true
        defer { busy = false }
        guard Self.supportedTypes.contains(type) else { throw BridgeError.unsupportedType }
        guard server.scheme == "https" || ["localhost", "127.0.0.1", "::1"].contains(server.host ?? "") else {
            throw BridgeError.invalidServer
        }
        let safeID = Data((sourceID + ":" + type.identifier).utf8).base64EncodedString()
            .replacingOccurrences(of: "/", with: "_").replacingOccurrences(of: "+", with: "-")
        let file = directory.appendingPathComponent(safeID + ".json")
        var state = (try? Data(contentsOf: file)).flatMap { try? JSONDecoder().decode(State.self, from: $0) } ?? State()
        if state.cursor == nil && state.pending == nil {
            var components = URLComponents(url: server.appendingPathComponent("v1/sync/status"), resolvingAgainstBaseURL: false)!
            components.queryItems = [URLQueryItem(name: "source_id", value: sourceID)]
            var request = URLRequest(url: components.url!)
            request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
            let (data, response) = try await session.data(for: request)
            guard (response as? HTTPURLResponse)?.statusCode == 200,
                  let status = try JSONSerialization.jsonObject(with: data) as? [String: Any] else { throw BridgeError.invalidReply }
            // A nonempty server cursor with no local anchor needs explicit recovery, not a silent reset.
            if status["cursor"] is String { throw BridgeError.cursorConflict }
        }
        while true {
            if let pending = state.pending {
                var request = URLRequest(url: server.appendingPathComponent("v1/sync/batches"))
                request.httpMethod = "POST"
                request.httpBody = pending.body
                request.setValue("application/json", forHTTPHeaderField: "Content-Type")
                request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
                request.setValue(pending.batchID, forHTTPHeaderField: "Idempotency-Key")
                let (data, response) = try await session.data(for: request)
                if (response as? HTTPURLResponse)?.statusCode == 409 { throw BridgeError.cursorConflict }
                guard (response as? HTTPURLResponse)?.statusCode == 200,
                      let receipt = try JSONSerialization.jsonObject(with: data) as? [String: Any],
                      receipt["cursor"] as? String == pending.nextCursor else { throw BridgeError.invalidReply }
                state.cursor = pending.nextCursor
                state.anchor = pending.nextAnchor
                state.pending = nil
                try persist(state, at: file)
            }
            let anchor = try state.anchor.map { try NSKeyedUnarchiver.unarchivedObject(ofClass: HKQueryAnchor.self, from: $0) } ?? nil
            let page = try await read(type: type, anchor: anchor)
            guard let nextAnchor = page.2 else { throw BridgeError.invalidReply }
            if page.0.isEmpty && page.1.isEmpty {
                state.anchor = try NSKeyedArchiver.archivedData(withRootObject: nextAnchor, requiringSecureCoding: true)
                try persist(state, at: file)
                return
            }
            let rows = try page.0.map { ["observation": try canonical($0, sourceID: sourceID, timeZone: timeZone)] }
            let cursor = UUID().uuidString
            let batch = UUID().uuidString
            let body: [String: Any] = ["source_id": sourceID, "batch_id": batch,
                "previous_cursor": state.cursor as Any? ?? NSNull(), "next_cursor": cursor,
                "upserts": rows, "deletions": page.1.map { $0.uuid.uuidString }]
            state.pending = Pending(body: try JSONSerialization.data(withJSONObject: body, options: [.sortedKeys]),
                batchID: batch, nextCursor: cursor,
                nextAnchor: try NSKeyedArchiver.archivedData(withRootObject: nextAnchor, requiringSecureCoding: true))
            try persist(state, at: file)
        }
    }

    private func persist(_ state: State, at file: URL) throws {
        try JSONEncoder().encode(state).write(to: file, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
    }

    private func read(type: HKSampleType, anchor: HKQueryAnchor?) async throws -> ([HKSample], [HKDeletedObject], HKQueryAnchor?) {
        try await withCheckedThrowingContinuation { continuation in
            let query = HKAnchoredObjectQuery(type: type, predicate: nil, anchor: anchor, limit: 500) { _, samples, deleted, next, error in
                if let error = error { continuation.resume(throwing: error) }
                else { continuation.resume(returning: (samples ?? [], deleted ?? [], next)) }
            }
            store.execute(query)
        }
    }

    private func canonical(_ sample: HKSample, sourceID: String, timeZone: TimeZone) throws -> [String: Any] {
        let format = ISO8601DateFormatter()
        format.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        let zone = (sample.metadata?[HKMetadataKeyTimeZone] as? String).flatMap(TimeZone.init(identifier:)) ?? timeZone
        let device = sample.sourceRevision.source.bundleIdentifier + ":" + (sample.device?.localIdentifier ?? sample.device?.model ?? "unknown")
        var row: [String: Any] = ["source_id": sourceID, "external_id": sample.uuid.uuidString,
            "source_version": "1", "event_start": format.string(from: sample.startDate),
            "recorded_at": format.string(from: sample.endDate), "timezone": zone.identifier,
            "origin_kind": "device_derived", "quality": "unknown", "device_model": device,
            "algorithm_version": "healthkit-1:" + (sample.sourceRevision.version ?? "unknown")]
        if let sleep = sample as? HKCategorySample, sleep.categoryType.identifier == HKCategoryTypeIdentifier.sleepAnalysis.rawValue {
            let categories = [0: "in_bed", 1: "asleep", 2: "awake", 3: "light", 4: "deep", 5: "rem"]
            guard let category = categories[sleep.value] else { throw BridgeError.unsupportedType }
            row.merge(["metric_key": "sleep.interval", "event_end": format.string(from: sample.endDate),
                       "category": category, "value": NSNull(), "unit": NSNull()]) { _, new in new }
        } else if let value = sample as? HKQuantitySample {
            switch value.quantityType.identifier {
            case HKQuantityTypeIdentifier.stepCount.rawValue:
                row.merge(["metric_key": "activity.steps", "value": value.quantity.doubleValue(for: .count()),
                           "unit": "count", "event_end": format.string(from: sample.endDate)]) { _, new in new }
            case HKQuantityTypeIdentifier.restingHeartRate.rawValue:
                row.merge(["metric_key": "heart.resting_rate", "value": value.quantity.doubleValue(for: .count().unitDivided(by: .minute())), "unit": "bpm"]) { _, new in new }
            case HKQuantityTypeIdentifier.heartRateVariabilitySDNN.rawValue:
                row.merge(["metric_key": "heart.hrv_sdnn", "value": value.quantity.doubleValue(for: .secondUnit(with: .milli)), "unit": "ms"]) { _, new in new }
            default: throw BridgeError.unsupportedType
            }
        } else { throw BridgeError.unsupportedType }
        return row
    }
}
