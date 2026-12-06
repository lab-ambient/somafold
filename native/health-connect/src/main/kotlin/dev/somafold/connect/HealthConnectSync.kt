package dev.somafold.connect

import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.changes.DeletionChange
import androidx.health.connect.client.changes.UpsertionChange
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.Record
import androidx.health.connect.client.request.ChangesTokenRequest
import android.util.AtomicFile
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URI
import java.security.MessageDigest
import java.time.Instant
import java.time.ZoneId
import java.time.temporal.ChronoUnit
import java.util.UUID
import kotlin.reflect.KClass

/** Incremental read-only sync. One server source per record type and one instance per state file.
 * Keep state in context.noBackupFilesDir. Supply scoped tokens from the host's secure storage.
 */
class HealthConnectSync(private val client: HealthConnectClient, private val stateDirectory: File) {
    class RecoveryRequired(message: String) : Exception(message)
    class PermissionRequired : Exception("Restore Health Connect read permission before syncing.")
    private val lock = Mutex()
    private val reader = HealthConnectReader(client)

    suspend fun <T : Record> synchronize(type: KClass<T>, sourceID: String, server: URI, token: String) = lock.withLock {
        require(type in HealthConnectReader.supportedTypes) { "Unsupported record type" }
        require(server.scheme == "https" || (server.scheme == "http" && server.host in setOf("localhost", "127.0.0.1", "::1", "10.0.2.2"))) { "Use HTTPS outside loopback development" }
        require(!server.host.isNullOrBlank() && server.rawUserInfo == null && server.rawQuery == null && server.rawFragment == null) { "Use a plain service URL" }
        stateDirectory.mkdirs()
        val identity = "$server|$sourceID|${type.qualifiedName}"
        val name = MessageDigest.getInstance("SHA-256").digest(identity.toByteArray()).joinToString("") { "%02x".format(it) }
        val file = AtomicFile(File(stateDirectory, "$name.json"))
        suspend fun checkPermission() {
            if (HealthPermission.getReadPermission(type) !in client.permissionController.getGrantedPermissions()) throw PermissionRequired()
        }
        suspend fun save(value: JSONObject) = withContext(Dispatchers.IO) {
            val stream = file.startWrite()
            try { stream.write(value.toString().toByteArray()); file.finishWrite(stream) }
            catch (error: Exception) { file.failWrite(stream); throw error }
        }
        checkPermission()
        var state = withContext(Dispatchers.IO) {
            if (file.baseFile.exists()) {
                try { JSONObject(file.openRead().use { it.readBytes().toString(Charsets.UTF_8) }) }
                catch (_: Exception) { throw RecoveryRequired("Local sync state is unreadable. Reconnect a fresh source; do not silently reset the cursor.") }
            } else null
        }
        if (state == null) {
            val status = request(server, "v1/sync/status?source_id=${java.net.URLEncoder.encode(sourceID, "UTF-8")}", token)
            if (!status.isNull("cursor")) throw RecoveryRequired("This source already has a cursor. Restore its local state or connect a fresh source.")
            val now = Instant.now()
            // Anchor before snapshot: edits during pagination are replayed through Changes.
            val changes = client.getChangesToken(ChangesTokenRequest(setOf(type)))
            state = JSONObject().put("cursor", JSONObject.NULL).put("phase", "bootstrap")
                .put("token", changes).put("page", JSONObject.NULL)
                .put("start", now.minus(29, ChronoUnit.DAYS).toString()).put("end", now.toString())
                .put("timezone", ZoneId.systemDefault().id).put("pending", JSONArray()).put("caughtUp", false)
            save(state)
        }
        var current = state!!
        while (true) {
            checkPermission()
            val pending = current.getJSONArray("pending")
            if (pending.length() > 0) {
                val body = pending.getJSONObject(0)
                val receipt = request(server, "v1/sync/health-connect", token, body)
                check(receipt.optString("cursor") == body.getString("next_cursor")) { "Server did not acknowledge the exact batch cursor" }
                current.put("cursor", receipt.getString("cursor"))
                pending.remove(0)
                save(current)
                continue
            }
            if (current.has("after")) {
                val after = current.getJSONObject("after")
                after.keys().forEach { key -> current.put(key, after.get(key)) }
                current.remove("after")
                save(current)
            }
            if (current.optBoolean("caughtUp")) {
                current.put("caughtUp", false);save(current)
                return@withLock
            }
            val records = mutableListOf<JSONObject>()
            val deletions = mutableListOf<String>()
            val after = JSONObject()
            if (current.getString("phase") == "bootstrap") {
                val page = reader.readPage(type, Instant.parse(current.getString("start")), Instant.parse(current.getString("end")),
                    if (current.isNull("page")) null else current.getString("page"), 50)
                val items = JSONObject(page.json).getJSONArray("records")
                for (i in 0 until items.length()) records.add(items.getJSONObject(i))
                after.put("page", page.nextPageToken ?: JSONObject.NULL)
                if (page.nextPageToken == null) after.put("phase", "changes")
            } else {
                val changes = client.getChanges(current.getString("token"))
                if (changes.changesTokenExpired) throw RecoveryRequired("The Health Connect change token expired. Deletions may have been missed. Reconnect a fresh source through the workspace; existing records are retained until you explicitly replace them.")
                // Coalesce a page to its final operation per upstream record.
                val latest = linkedMapOf<String, JSONObject?>()
                changes.changes.forEach { change -> when (change) {
                    is UpsertionChange -> latest[change.record.metadata.id] = reader.encode(change.record)
                    is DeletionChange -> latest[change.recordId] = null
                } }
                latest.forEach { (id, record) -> if (record == null) deletions.add(id) else records.add(record) }
                after.put("token", changes.nextChangesToken).put("caughtUp", !changes.hasMore)
            }
            val groups = mutableListOf<MutableList<JSONObject>>()
            var group = mutableListOf<JSONObject>();var weight = 0
            records.forEach { record ->
                val count = maxOf(1, record.optJSONArray("stages")?.length() ?: 1)
                require(count <= 1000) { "A single sleep session exceeds the server observation limit; explicit split/reconciliation is required" }
                if (group.isNotEmpty() && (group.size >= 100 || weight + count > 1000)) { groups.add(group);group=mutableListOf();weight=0 }
                group.add(record);weight+=count
            }
            if (group.isNotEmpty()) groups.add(group)
            if (groups.isEmpty()) groups.add(mutableListOf())
            val queue = JSONArray();var cursor: Any = current.opt("cursor") ?: JSONObject.NULL
            groups.forEachIndexed { index, batch ->
                val next = UUID.randomUUID().toString()
                queue.put(JSONObject().put("source_id", sourceID).put("batch_id", UUID.randomUUID().toString())
                    .put("previous_cursor", cursor).put("next_cursor", next).put("timezone", current.getString("timezone"))
                    .put("records", JSONArray(batch)).put("deletions", JSONArray(if (index == groups.lastIndex) deletions else emptyList<String>())))
                cursor = next
            }
            // Exact pending bodies and next HC token survive process death before upload.
            current.put("pending", queue).put("after", after)
            save(current)
        }
    }

    private suspend fun request(server: URI, path: String, token: String, body: JSONObject? = null): JSONObject = withContext(Dispatchers.IO) {
        val base = server.toString().trimEnd('/') + "/"
        val connection = URI(base + path).toURL().openConnection() as HttpURLConnection
        try {
            connection.instanceFollowRedirects = false
            connection.connectTimeout=15000;connection.readTimeout=30000
            connection.setRequestProperty("Authorization", "Bearer $token")
            if (body != null) {
                connection.requestMethod="POST";connection.doOutput=true
                connection.setRequestProperty("Content-Type", "application/json")
                connection.setRequestProperty("Idempotency-Key", body.getString("batch_id"))
                connection.outputStream.use { it.write(body.toString().toByteArray()) }
            }
            if (connection.responseCode == 408 || connection.responseCode == 429 || connection.responseCode >= 500)
                throw java.io.IOException("Service temporarily unavailable; pending data has been retained.")
            if (connection.responseCode == 409) throw RecoveryRequired("The service rejected a cursor or source-version conflict. Pending data has been retained.")
            check(connection.responseCode == 200) { "Sync failed with HTTP ${connection.responseCode}; pending data has been retained." }
            JSONObject(connection.inputStream.use { it.readBytes().toString(Charsets.UTF_8) })
        } finally { connection.disconnect() }
    }
}
