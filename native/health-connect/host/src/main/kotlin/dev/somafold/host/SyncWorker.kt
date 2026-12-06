package dev.somafold.host

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import dev.somafold.connect.HealthConnectSync
import kotlinx.coroutines.CancellationException
import java.io.IOException

class SyncWorker(context: Context, params: WorkerParameters): CoroutineWorker(context,params) {
    override suspend fun doWork(): Result = try {
        Connection.sync(applicationContext,true);Result.success()
    } catch(e:CancellationException) { throw e
    } catch(e:HealthConnectSync.RecoveryRequired) {
        Connection.status(applicationContext,"Reconnect required: " + e.message);Result.failure()
    } catch(e:HealthConnectSync.PermissionRequired) {
        Connection.status(applicationContext,"Read permission revoked; open the app to restore it.");Result.failure()
    } catch(e:IOException) {
        Connection.status(applicationContext,"Network unavailable; queued records retained for retry.");Result.retry()
    } catch(e:Exception) {
        Connection.status(applicationContext,"Sync paused. Open the app and check connection/permissions; queued records retained.");Result.failure()
    }
}
