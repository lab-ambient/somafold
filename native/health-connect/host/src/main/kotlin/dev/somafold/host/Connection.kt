package dev.somafold.host

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.*
import dev.somafold.connect.HealthConnectSync
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import org.json.JSONObject
import java.io.File
import java.net.URI
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

internal object Connection {
    private const val ALIAS = "somafold-connector-v1"
    val types = linkedMapOf("Steps" to StepsRecord::class, "Resting heart rate" to RestingHeartRateRecord::class,
        "HRV RMSSD" to HeartRateVariabilityRmssdRecord::class, "Sleep" to SleepSessionRecord::class)
    val mutex = Mutex()
    private fun file(c: Context) = AtomicFile(File(c.noBackupFilesDir, "connection.enc"))
    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").apply {
            init(KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
        }.generateKey()
    }
    fun read(c: Context): JSONObject? {
        val f=file(c); if (!f.baseFile.exists()) return null
        val bytes=f.openRead().use { it.readBytes() }
        require(bytes.size >= 28) { "Connection storage is damaged; reconnect explicitly." }
        val cipher=Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE,key(),GCMParameterSpec(128,bytes.copyOfRange(0,12)))
        return JSONObject(String(cipher.doFinal(bytes.copyOfRange(12,bytes.size)),Charsets.UTF_8))
    }
    fun save(c: Context, value: JSONObject) {
        val uri=URI(value.getString("url"))
        require(uri.scheme=="https" && !uri.host.isNullOrBlank() && uri.rawUserInfo==null && uri.rawQuery==null && uri.rawFragment==null) { "Enter a plain HTTPS service URL." }
        require(value.getString("source").isNotBlank() && value.getString("token").isNotBlank() && value.getString("type") in types) { "Source, scoped token and supported record type are required." }
        val cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,key())
        val f=file(c);val stream=f.startWrite()
        try { stream.write(cipher.iv+cipher.doFinal(value.toString().toByteArray()));f.finishWrite(stream) }
        catch(e:Exception) { f.failWrite(stream);throw e }
    }
    fun disconnect(c: Context) { file(c).delete() }
    fun status(c: Context, message: String) { c.getSharedPreferences("status",0).edit().putString("last",message).apply() }
    fun status(c: Context) = c.getSharedPreferences("status",0).getString("last","Not yet synchronized")!!
    suspend fun sync(c: Context, background: Boolean) = mutex.withLock {
        val settings=read(c) ?: error("Connect a source first.")
        val hc=HealthConnectClient.getOrCreate(c)
        val type=types.getValue(settings.getString("type"))
        val granted=hc.permissionController.getGrantedPermissions()
        require(HealthPermission.getReadPermission(type) in granted) { "Read permission is missing. Restore it before syncing." }
        if(background) require(HealthPermission.PERMISSION_READ_HEALTH_DATA_IN_BACKGROUND in granted) { "Background access is missing. Open the app to restore permission." }
        HealthConnectSync(hc,File(c.noBackupFilesDir,"sync")).synchronize(type,settings.getString("source"),URI(settings.getString("url")),settings.getString("token"))
        status(c,"Synchronized at " + java.time.Instant.now())
    }
}
