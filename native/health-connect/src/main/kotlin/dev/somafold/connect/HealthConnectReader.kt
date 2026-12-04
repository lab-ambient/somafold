package dev.somafold.connect

import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.*
import androidx.health.connect.client.request.ReadRecordsRequest
import androidx.health.connect.client.time.TimeRangeFilter
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import kotlin.reflect.KClass

/** Optional, read-only platform adapter. The host owns consent and file sharing. */
class HealthConnectReader(private val client: HealthConnectClient) {
    companion object {
        val supportedTypes: Set<KClass<out Record>> = setOf(
            StepsRecord::class, RestingHeartRateRecord::class,
            HeartRateVariabilityRmssdRecord::class, SleepSessionRecord::class
        )
        val permissions: Set<String> = supportedTypes.map { HealthPermission.getReadPermission(it) }.toSet()
    }

    /** Export one bounded page, preserving the Health Connect pagination token.
     * Import its records with health-connect-json. Do not combine overlapping exports
     * from mutable sessions: the core intentionally rejects unversioned replacements.
     */
    suspend fun <T : Record> readPage(type: KClass<T>, start: Instant, end: Instant,
                                      pageToken: String? = null, pageSize: Int = 100): ExportPage {
        require(type in supportedTypes) { "Unsupported Health Connect record type" }
        require(start < end && pageSize in 1..100) { "Invalid interval or page size" }
        check(HealthPermission.getReadPermission(type) in client.permissionController.getGrantedPermissions()) {
            "Read permission is required for this record type"
        }
        val response = client.readRecords(ReadRecordsRequest(
            recordType = type, timeRangeFilter = TimeRangeFilter.between(start, end),
            pageSize = pageSize, pageToken = pageToken
        ))
        val records = JSONArray()
        response.records.forEach { records.put(encode(it)) }
        return ExportPage(JSONObject().put("records", records).toString(), response.pageToken)
    }

    data class ExportPage(val json: String, val nextPageToken: String?)

    internal fun encode(record: Record): JSONObject {
        val metadata = record.metadata
        val result = JSONObject().put("metadata", JSONObject()
            .put("id", metadata.id).put("lastModifiedTime", metadata.lastModifiedTime.toString())
            .put("dataOrigin", metadata.dataOrigin.packageName))
        when (record) {
            is StepsRecord -> result.put("recordType", "StepsRecord")
                .put("startTime", record.startTime.toString()).put("endTime", record.endTime.toString())
                .put("count", record.count)
            is RestingHeartRateRecord -> result.put("recordType", "RestingHeartRateRecord")
                .put("time", record.time.toString()).put("beatsPerMinute", record.beatsPerMinute)
            is HeartRateVariabilityRmssdRecord -> result.put("recordType", "HeartRateVariabilityRmssdRecord")
                .put("time", record.time.toString()).put("heartRateVariabilityMillis", record.heartRateVariabilityMillis)
            is SleepSessionRecord -> {
                val stages = JSONArray()
                record.stages.forEach { stages.put(JSONObject().put("startTime", it.startTime.toString())
                    .put("endTime", it.endTime.toString()).put("stage", it.stage)) }
                result.put("recordType", "SleepSessionRecord").put("startTime", record.startTime.toString())
                    .put("endTime", record.endTime.toString()).put("stages", stages)
            }
            else -> error("Unsupported record type")
        }
        return result
    }
}
