package dev.somafold.host

import android.os.Bundle
import android.text.InputType
import android.widget.*
import androidx.activity.ComponentActivity
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.HealthConnectFeatures
import androidx.health.connect.client.PermissionController
import androidx.health.connect.client.permission.HealthPermission
import androidx.lifecycle.lifecycleScope
import androidx.work.*
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.withLock
import org.json.JSONObject
import java.util.concurrent.TimeUnit

class MainActivity: ComponentActivity() {
    private lateinit var status: TextView
    private lateinit var url: EditText
    private lateinit var source: EditText
    private lateinit var token: EditText
    private lateinit var type: Spinner
    private val permission = registerForActivityResult(PermissionController.createRequestPermissionResultContract()) { status.text="Permission choice saved. Sync now, or enable scheduling after granting background access." }
    private fun action(block:suspend ()->Unit) { lifecycleScope.launch { try { block() } catch(e:CancellationException) { throw e } catch(e:Exception) { status.text=e.message ?: "Action failed; existing records retained." } } }
    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val layout=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL;setPadding(24,24,24,24) }
        fun text(value:String) { layout.addView(TextView(this).apply { text=value }) }
        fun field(hint:String, secret:Boolean=false)=EditText(this).apply { this.hint=hint;isSingleLine=true;if(secret)inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD;layout.addView(this) }
        fun button(title:String, f:()->Unit) { layout.addView(Button(this).apply { text=title;setOnClickListener { f() } }) }
        text("Somafold Connector — experimental")
        text("Read-only Health Connect upload to your HTTPS service. Create one source per record type in the workspace and use its scoped token. No data is uploaded until you connect and sync.")
        url=field("HTTPS service URL");source=field("Source ID");token=field("Source-scoped token",true)
        type=Spinner(this).apply { adapter=ArrayAdapter(this@MainActivity,android.R.layout.simple_spinner_dropdown_item,Connection.types.keys.toList());layout.addView(this) }
        status=TextView(this);layout.addView(status);status.text=Connection.status(this)
        button("Save connection") { action {
            stopScheduling()
            Connection.mutex.withLock { Connection.save(this@MainActivity,JSONObject().put("url",url.text.toString().trim()).put("source",source.text.toString().trim()).put("token",token.text.toString().trim()).put("type",type.selectedItem.toString())) }
            token.text.clear();status.text="Saved in private encrypted storage; periodic scheduling stopped. Grant read permission, then sync or explicitly enable scheduling."
        } }
        button("Grant read permission") { action { available();permission.launch(setOf(HealthPermission.getReadPermission(Connection.types.getValue(type.selectedItem.toString())))) } }
        button("Sync now") { action { available();Connection.sync(this@MainActivity,false);status.text=Connection.status(this@MainActivity) } }
        button("Grant background access") { action {
            available();val hc=HealthConnectClient.getOrCreate(this@MainActivity)
            require(hc.features.getFeatureStatus(HealthConnectFeatures.FEATURE_READ_HEALTH_DATA_IN_BACKGROUND)==HealthConnectFeatures.FEATURE_STATUS_AVAILABLE) { "Background access unavailable on this device. Use Sync now." }
            permission.launch(setOf(HealthPermission.PERMISSION_READ_HEALTH_DATA_IN_BACKGROUND))
        } }
        button("Enable periodic sync") { action {
            available();val saved=Connection.read(this@MainActivity) ?: error("Save a connection first.")
            val grants=HealthConnectClient.getOrCreate(this@MainActivity).permissionController.getGrantedPermissions()
            require(HealthPermission.PERMISSION_READ_HEALTH_DATA_IN_BACKGROUND in grants) { "Grant background access first." }
            require(HealthPermission.getReadPermission(Connection.types.getValue(saved.getString("type"))) in grants) { "Grant read permission for the saved record type first." }
            val job=PeriodicWorkRequestBuilder<SyncWorker>(15,TimeUnit.MINUTES).setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()).setBackoffCriteria(BackoffPolicy.EXPONENTIAL,30,TimeUnit.SECONDS).build()
            WorkManager.getInstance(this@MainActivity).enqueueUniquePeriodicWork("somafold-sync",ExistingPeriodicWorkPolicy.UPDATE,job)
            status.text="Periodic sync enabled. Android controls timing; 15 minutes is a minimum interval, not a delivery guarantee."
        } }
        button("Refresh status") { status.text=Connection.status(this) }
        button("Stop and disconnect") { action {
            stopScheduling()
            Connection.mutex.withLock { Connection.disconnect(this@MainActivity) }
            status.text="Scheduling stopped and saved credentials removed. Existing server records and local pending state remain. Clear app storage to erase local pending state. An already sent request may complete."
        } }
        button("Privacy and recovery") { startActivity(android.content.Intent(this,PrivacyActivity::class.java)) }
        setContentView(ScrollView(this).apply { addView(layout) })
        action { Connection.read(this@MainActivity)?.let { url.setText(it.getString("url"));source.setText(it.getString("source"));type.setSelection(Connection.types.keys.indexOf(it.getString("type"))) } }
    }
    private suspend fun stopScheduling() {
        WorkManager.getInstance(this@MainActivity).cancelUniqueWork("somafold-sync").await()
    }
    private fun available() { require(HealthConnectClient.getSdkStatus(this)==HealthConnectClient.SDK_AVAILABLE) { "Health Connect unavailable or needs updating on this device." } }
}
class PrivacyActivity: ComponentActivity() {
    override fun onCreate(state:Bundle?) { super.onCreate(state);setContentView(TextView(this).apply {
        setPadding(24,48,24,24)
        text="Somafold Connector reads only granted record types and sends them to your configured HTTPS service. No analytics or third-party AI calls are included. Credentials are encrypted with Android Keystore; queued health records remain in app-private, no-backup storage (not separately encrypted). Android controls background scheduling. Revoke access in Health Connect or stop scheduling in the app. Disconnect does not delete existing server records. Erase them explicitly through the Somafold workspace; clear app storage to erase local state. If a change token expires or state is lost, reconnect a fresh source after reviewing existing records; the connector never silently resets a cursor. This experimental app has not established physical-device reliability or medical usefulness."
    }) }
}
