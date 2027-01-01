package ne.nigerschool.parents

import com.google.firebase.messaging.*
import com.google.android.gms.tasks.Tasks
import java.util.concurrent.TimeUnit

internal fun pushToken(app:android.app.Application):String? {
    if(!app.getSystemService(android.app.NotificationManager::class.java).areNotificationsEnabled()) return null
    return runCatching { Tasks.await(FirebaseMessaging.getInstance().token,8,TimeUnit.SECONDS) }.getOrNull()
}

class SignalService:FirebaseMessagingService() {
    override fun onNewToken(token:String) { if(Vault(this).exists()) schedule(this) }
    override fun onMessageReceived(message:RemoteMessage) {
        if(message.data["sync"]=="1" && Vault(this).exists()) schedule(this)
    }
}
