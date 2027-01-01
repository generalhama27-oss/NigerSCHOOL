package ne.nigerschool.parents

import android.Manifest
import android.app.*
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build

private const val CHANNEL = "updates"
internal fun cancelNotice(app:Application) {
    (app.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager).cancel(8)
}

internal fun notifyChanges(app:Application,count:Int) {
    if(Build.VERSION.SDK_INT>=33 && app.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
        !=PackageManager.PERMISSION_GRANTED) return
    val manager=app.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    if (!manager.areNotificationsEnabled()) return
    manager.createNotificationChannel(NotificationChannel(CHANNEL,t("Actualités","Updates","Labari"),
        NotificationManager.IMPORTANCE_DEFAULT))
    val intent=app.packageManager.getLaunchIntentForPackage(app.packageName) ?: return
    val open=PendingIntent.getActivity(app,0,intent,PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    manager.notify(8, Notification.Builder(app,CHANNEL)
        .setContentTitle("NigerSCHOOL")
        .setContentText(t("Mises à jour","Updates","Sabuntawa")+" · "+count)
        .setVisibility(Notification.VISIBILITY_SECRET)
        .setSmallIcon(android.R.drawable.ic_dialog_info)
        .setContentIntent(open).setAutoCancel(true).build())
}
