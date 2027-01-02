package ne.nigerschool.parents

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import org.json.JSONObject
import java.time.Instant

@Composable
fun NotificationOptIn() {
    if (Build.VERSION.SDK_INT < 33) return
    val context = LocalContext.current
    val permission = Manifest.permission.POST_NOTIFICATIONS
    var enabled by remember { mutableStateOf(context.checkSelfPermission(permission)==PackageManager.PERMISSION_GRANTED) }
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { enabled=it }
    if(!enabled) TextButton(onClick={launcher.launch(permission)}) {
        Text(t("Alertes à la synchronisation","Sync notifications","Sanarwar sabuntawa"))
    }
}

@Composable
fun ComposeMessage(model:ParentModel,path:String,paper:Boolean=false) {
    var value by remember(path) { mutableStateOf("") }
    var confirm by remember(path) { mutableStateOf(false) }
    val label=if(paper) t("Demander un document","Request document","Nemi takarda")
        else t("Répondre","Reply","Amsa")
    val max=if(paper) 600 else 3000
    OutlinedTextField(value,{if(it.length<=max)value=it},Modifier.fillMaxWidth(),
        enabled=!model.busy,label={Text(label)},maxLines=5,
        supportingText={Text("${value.length} / $max")},shape=MaterialTheme.shapes.medium)
    Button(enabled=!model.busy && value.trim().length >= (if(paper) 2 else 1),onClick={confirm=true}) { Text(label) }
    if(confirm) AlertDialog(onDismissRequest={confirm=false},title={Text(label)},
        text={Text(value,maxLines=8)},confirmButton={
            TextButton(onClick={
                confirm=false
                model.submit(path,JSONObject().put(if(paper)"description" else "reply",value.trim())) { value="" }
            }) {Text(t("Envoyer","Send","Aika"))}
        },dismissButton={TextButton(onClick={confirm=false}){Text(t("Annuler","Cancel","Soke"))}})
}

@Composable
fun Actions(model:ParentModel,section:String,row:JSONObject) {
    files(section,row).forEachIndexed { index, file ->
        val label=when(section) {
            "reports" -> t("Bulletin PDF","Report PDF","Sakamako PDF")
            "bills" -> if(index==0) t("Facture PDF","Invoice PDF","Takardar kuɗi PDF")
                else t("Reçu","Receipt","Rasit")+" · "+row.rows("receipts")[index-1].field("amount")+" XOF"
            "posts" -> row.field("filename")
            else -> t("Ouvrir le document","Open document","Buɗe takarda")
        }
        FilledTonalButton(modifier=Modifier.fillMaxWidth(),enabled=!model.busy,onClick={model.open(file)}) { Text(label) }
    }
    if(model.demo || row.field("id").isEmpty()) return
    val id=row.field("id")
    val path="family/communications/$id/"+row.field("child_id")
    val read=row.field("read_at")
    val reply=row.field("staff_reply")
    val unread=read.isEmpty() || (reply.isNotEmpty() && Instant.parse(reply)>Instant.parse(read))
    val action=when {
        section=="posts" && unread -> "$path/read"
        section=="alerts" && unread -> "family/alerts/$id/read"
        section=="papers" && row.field("updated").isNotEmpty() && row.field("seen").isEmpty() -> "family/papers/$id/read"
        else -> null
    }
    if(action!=null) TextButton(enabled=!model.busy,onClick={model.submit(action,JSONObject()) {}}) {
        Text(t("Accuser réception","Mark as read","An karanta"))
    }
    if(section!="posts") return
    if(row.field("kind")=="homework" && row.field("completed_at").isEmpty())
        Button(enabled=!model.busy,onClick={model.submit(path,JSONObject()) {}}) {
            Text(t("Marquer comme fait","Mark done","An gama"))
        }
    if(row.field("kind")=="message") ComposeMessage(model,path)
}
