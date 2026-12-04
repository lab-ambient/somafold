# Somafold HealthKit

Optional iOS 16+ Swift package. The Python core has no HealthKit dependency.

Add this local Swift package to your host app. Enable the HealthKit capability and add `NSHealthShareUsageDescription` explaining the read purpose. Request only the types your product needs; the provided convenience request covers all four supported types. The bridge never writes to HealthKit.

```swift
let bridge = try HealthKitBridge(directory: applicationSupport.appendingPathComponent("Somafold"))
try await bridge.requestAuthorization()
try await bridge.synchronize(type: HKObjectType.quantityType(forIdentifier: .stepCount)!,
    sourceID: sourceID, server: serverURL, token: tokenFromKeychain)
```

Use a separate Somafold source and scoped connector token for each sample type. The host owns Keychain storage, account selection, consent UI and foreground/background scheduling. Calls are serialized by the actor; call sequentially for each type. Use HTTPS except for loopback development. Never embed a service administrator token in a distributed app.

Steps, resting heart rate, SDNN and sleep are mapped directly to canonical records. Anchored pages are limited to 500 samples. Pending bodies and anchors are persisted with file protection; a failed request is replayed exactly. A server cursor that disagrees with local state causes a conflict, not a silent reset. After local state loss, provision a fresh source or perform an explicit operator reconciliation. Revoked read access can appear as empty reads; the bridge cannot infer permission denial from emptiness.

Build on macOS with Xcode:

```sh
xcrun --sdk iphonesimulator swiftc -parse-as-library -emit-module -module-name SomafoldHealthKit \
  -target arm64-apple-ios16.0-simulator -sdk "$(xcrun --sdk iphonesimulator --show-sdk-path)" \
  Sources/SomafoldHealthKit/HealthKitBridge.swift -emit-module-path /tmp/SomafoldHealthKit.swiftmodule
```

This checks compilation, not real-device authorization, background delivery or sensor accuracy. A signed host app and physical-device acceptance remain necessary.
