package ne.nigerschool.parents

import android.app.KeyguardManager
import android.net.ConnectivityManager
import android.net.Network
import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.Image
import androidx.compose.ui.res.painterResource
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.animateContentSize
import androidx.compose.ui.semantics.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.Alignment
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import org.json.JSONObject
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

private val teal = Color(0xff10514d)
private val mint = Color(0xffddf3e9)
private val page = Color(0xfff2f6f5)
private val zone = ZoneId.of("Africa/Niamey")
private val date = DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm").withZone(zone)
internal fun t(fr: String, en: String, ha: String) = when (Locale.getDefault().language) {
    "en" -> en
    "ha" -> ha
    else -> fr
}

class MainActivity : ComponentActivity() {
    private val model: ParentModel by viewModels()
    private val guard by lazy { checkNotNull(getSystemService(KeyguardManager::class.java)) }
    private val network by lazy { checkNotNull(getSystemService(ConnectivityManager::class.java)) }
    private val credential = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) {
        if (it.resultCode == RESULT_OK) model.unlock()
    }
    private var disconnected by mutableStateOf(false)
    private val callback = object : ConnectivityManager.NetworkCallback() {
        override fun onLost(network: Network) {
            runOnUiThread { disconnected = this@MainActivity.network.activeNetwork == null }
        }
        override fun onAvailable(network: Network) {
            runOnUiThread { disconnected = false; if (!model.demo && !model.locked && model.family != null) model.sync() }
        }
    }
    override fun onStart() {
        super.onStart()
        model.foreground()
        disconnected = network.activeNetwork == null
        network.registerDefaultNetworkCallback(callback)
    }
    override fun onStop() {
        network.unregisterNetworkCallback(callback)
        if (!isChangingConfigurations) model.background()
        super.onStop()
    }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        setContent {
            val data = model.family
            var campus by remember(data?.account) { mutableStateOf("") }
            val selected = if (model.locked) null else data?.schools?.let { schools ->
                schools.firstOrNull { it.school == campus } ?: schools.firstOrNull()
            }
            var guestBrand by remember(data?.account, model.locked) { mutableStateOf<JSONObject?>(null) }
            val brand = if (data == null && !model.locked) guestBrand else
                selected?.let { data?.raw?.optJSONObject("brands")?.optJSONObject(it.school) }
            val title = selected?.campus ?: brand?.optString("name")
            val primary = schoolColor(brand, "color", teal)
            val accent = schoolColor(brand, "accent", Color(0xffffb36a))
            val ink = if (primary.luminance() > .179f) Color.Black else Color.White
            val action = if (ink == Color.Black) Color(0xff203849) else primary
            MaterialTheme(colorScheme = lightColorScheme(primary = action, onPrimary = Color.White, background = page, surface = Color.White,
                onSurface = Color(0xff203849), secondaryContainer = primary.copy(alpha=.10f), onSecondaryContainer = action
            ), shapes = Shapes(small = RoundedCornerShape(12.dp), medium = RoundedCornerShape(20.dp))) {
                Column(Modifier.fillMaxSize().background(page).safeDrawingPadding().imePadding()) {
                    Column(Modifier.fillMaxWidth().background(primary)
                        .drawBehind {
                            val center = Offset(size.width * .94f, size.height)
                            for (scale in listOf(.55f, .85f, 1.15f)) {
                                drawCircle(mint.copy(alpha = .16f), size.height * scale, center, style = Stroke(2.dp.toPx()))
                            }
                            drawCircle(accent, 6.dp.toPx(), center.copy(y = size.height * .45f))
                        }.padding(horizontal = 22.dp, vertical = 16.dp)) {
                        if (title == null) {
                            Image(painterResource(R.drawable.brand_white), "NigerSCHOOL", Modifier.height(34.dp))
                            Text(t("Espace parents","Family portal","Dandalin iyaye"), color = mint, style = MaterialTheme.typography.labelLarge)
                        } else SchoolHeader(title, brand, ink)
                    }
                    if (model.busy) LinearProgressIndicator(Modifier.fillMaxWidth())
                    when {
                        model.locked -> Column(Modifier.verticalScroll(rememberScrollState()).padding(22.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                            Text(t("Données protégées sur cet appareil","Protected data on this device","An kiyaye bayanai a wayar nan"))
                            Button(enabled = !model.busy, onClick = {
                                @Suppress("DEPRECATION")
                                guard.createConfirmDeviceCredentialIntent("NigerSCHOOL",null)?.let { credential.launch(it) }
                            }) { Text(t("Déverrouiller","Unlock","Buɗe")) }
                            if (model.status == Status.ERROR) Text(t("Cache illisible. Reconnectez-vous.","Cache unavailable. Sign in again.","Sake shiga."))
                            TextButton(onClick = model::logout, enabled = !model.busy) {
                                Text(t("Effacer et changer de compte","Erase and switch account","Goge don canza asusu"))
                            }
                        }
                        data == null -> SignIn(model, guard.isDeviceSecure, disconnected) { guestBrand = it }
                        else -> key(data.account) { Dashboard(model,data,disconnected,campus) { campus=it } }
                    }
                }
            }
        }
    }
}

@Composable
private fun Notice(status: Status) {
    val text = when(status) {
        Status.SENT -> t("Envoi confirmé","Sent","An aika")
        Status.SAVED -> t("Envoi confirmé. Actualisez pour le voir.","Sent. Refresh to see changes.","An aika. Sabunta.")
        Status.UNCERTAIN -> t("Envoi non confirmé. Actualisez avant de réessayer.","Unconfirmed. Refresh before retrying.","Sabunta kafin sake aikawa.")
        Status.MISSING -> t("Élément indisponible. Actualisez.","Item unavailable. Refresh.","Babu wannan abu. Sabunta.")
        Status.IDLE -> return
        Status.ONLINE -> t("Synchronisation réussie","Synced","An sabunta")
        Status.OFFLINE -> t("Serveur inaccessible · hors ligne","Server unavailable · offline","Ba a haɗe da uwar garke ba")
        Status.INVALID -> t("Vérifiez le compte parent et le mot de passe.","Check parent account and password.","Duba asusu da kalmar sirri.")
        Status.DENIED -> t("Accès expiré. Copie locale effacée.","Access expired. Local copy erased.","An goge bayanan gida. Sake shiga.")
        Status.CHANGE -> t("Définissez un nouveau mot de passe fort.","Choose a strong new password.","Zaɓi sabuwar kalmar sirri mai ƙarfi.")
        Status.CODE -> t("Code invalide ou déjà utilisé.","Invalid or used code.","Lambar ba ta aiki.")
        Status.SLOW -> t("Réessayez plus tard.","Try later.","Sake gwadawa daga baya.")
        Status.ERROR -> t("Échec. Vérifiez le serveur et réessayez.","Check the server and try again.","Duba uwar garke ku sake gwadawa.")
    }
    Banner(text, status !in listOf(Status.ONLINE, Status.SENT, Status.SAVED))
}

@Composable
private fun Banner(text: String, warning: Boolean) {
    Surface(color = if (warning) Color(0xffffefd9) else mint,
        contentColor = if (warning) Color(0xff77360c) else teal,
        shape = MaterialTheme.shapes.small,
        modifier = Modifier.fillMaxWidth().animateContentSize().semantics { liveRegion = LiveRegionMode.Polite }) {
        Text(text, Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
            style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)
    }
}

@Composable
private fun SignIn(model: ParentModel, secure: Boolean, disconnected: Boolean, showBrand:(JSONObject?)->Unit) {
    var host by remember { mutableStateOf("") }
    val link = remember(host) { schoolLink(host) }
    LaunchedEffect(link,disconnected) {
        showBrand(null)
        if (link != null && !disconnected) {
            val identity = withContext(Dispatchers.IO) {
                runCatching { Api(link.first).call("configuration/login/"+link.second) }.getOrNull()
            }
            showBrand(identity)
        }
    }
    var user by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var replacement by remember { mutableStateOf("") }
    var change by remember { mutableStateOf(false) }
    LaunchedEffect(model.status) { if (model.status == Status.CHANGE) change = true }
    Column(Modifier.verticalScroll(rememberScrollState()).padding(24.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Text(t("Mes enfants","My children","’Ya’yana"),color = teal, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.headlineMedium)
        if (disconnected) Banner(t("Hors connexion · connectez cet appareil pour ouvrir une session.",
            "Offline · connect this device to sign in.", "Babu intanet · haɗa wayar don shiga."), true)
        Text(t("Première connexion en ligne avec l’adresse fournie par l’école.",
            "First sign in online using the school address.","Da farko ku shiga da adireshin makaranta."))
        if (model.demoAvailable) FilledTonalButton(onClick=model::preview, enabled=!model.busy) {
            Text(t("Essayer les deux écoles","Try both schools","Gwada makarantu biyu"))
        }
        if (!secure) Text(t("Activez le verrouillage de l’écran avant de vous connecter.",
            "Enable device screen lock first.","Kunna makullin waya tukuna."))
        OutlinedTextField(host,{host=it},Modifier.fillMaxWidth(),singleLine=true,
            label={ Text(t("Serveur ou lien HTTPS de l’école","School HTTPS server or link","Uwar garke ko mahaɗin HTTPS")) },placeholder={Text("https://…")})
        OutlinedTextField(user,{user=it},Modifier.fillMaxWidth(),singleLine=true,
            label={Text(t("Identifiant","Username","Sunan asusu"))})
        OutlinedTextField(password,{password=it},Modifier.fillMaxWidth(),singleLine=true,
            visualTransformation=PasswordVisualTransformation(),label={Text(t("Mot de passe","Password","Kalmar sirri"))})
        if (change) OutlinedTextField(replacement,{replacement=it},Modifier.fillMaxWidth(),singleLine=true,
            visualTransformation=PasswordVisualTransformation(),label={Text(t("Nouveau mot de passe","New password","Sabuwar kalmar sirri"))})
        if (!disconnected || model.status != Status.OFFLINE) Notice(model.status)
        Button(onClick={model.login(link?.first ?: host,user,password,replacement)},modifier=Modifier.fillMaxWidth(),
            enabled=secure && !model.busy && host.isNotBlank() && user.isNotBlank() && password.isNotEmpty()) {
            Text(t("Se connecter","Sign in","Shiga"))
        }
    }
}

@Composable
private fun Choices(values: List<String>, index: Int, select: (Int)->Unit) {
    val active = MaterialTheme.colorScheme.primary
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement=Arrangement.spacedBy(8.dp)) {
        values.forEachIndexed { i, title ->
            val tint by animateColorAsState(if (i == index) active else Color(0xff879c97), label = "chip")
            FilterChip(border=BorderStroke(1.dp,tint),selected=i==index,onClick={select(i)},label={Text(title)}, shape=RoundedCornerShape(24.dp),
                colors=FilterChipDefaults.filterChipColors(containerColor=Color.White,
                    selectedContainerColor=active, selectedLabelColor=Color.White))
        }
    }
}

@Composable
private fun Dashboard(model: ParentModel, data: Family, disconnected: Boolean, campus:String, chooseSchool:(String)->Unit) {
    var leaving by remember { mutableStateOf(false) }
    if(leaving) AlertDialog(onDismissRequest={leaving=false},
        title={Text(t("Effacer les envois en attente ?","Discard pending messages?","A goge saƙonnin da ke jira?"))},
        confirmButton={TextButton(onClick={leaving=false; model.logout()}) { Text(t("Effacer","Discard","Goge")) }},
        dismissButton={TextButton(onClick={leaving=false}) { Text(t("Annuler","Cancel","Soke")) }})
    var pupil by remember { mutableStateOf("") }
    var tab by remember { mutableIntStateOf(0) }
    var linking by remember { mutableStateOf(false) }
    var code by remember { mutableStateOf("") }
    val pos = data.schools.indexOfFirst { it.school == campus }.coerceAtLeast(0)
    val children = data.children.filter { it.school == data.schools.getOrNull(pos)?.school }
    val chosen = children.indexOfFirst { it.id == pupil }.coerceAtLeast(0)
    val child = children.getOrNull(chosen)
    val keys = listOf("posts","alerts","reports","bills","papers")
    val tabs = listOf(t("Actualités","Updates","Labari"),t("Présences","Attendance","Halarta"),
        t("Bulletins","Reports","Sakamako"),t("Frais","Fees","Kuɗi"),t("Demandes","Requests","Buƙatu"))
    val entries = child?.let { data.entries(it,keys[tab]) }.orEmpty()
    model.opened?.let { Reader(it,model::closeFile) }
    LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(16.dp),verticalArrangement=Arrangement.spacedBy(10.dp)) {
        item {
            if (!model.demo && (disconnected || model.status == Status.OFFLINE)) {
                Banner(t("Hors connexion · dernière copie disponible", "Offline · last saved copy",
                    "Babu intanet · bayanan da aka adana")+" · "+date.format(data.synced)+" · Niamey", true)
            }
            if(model.pending>0) Banner(t("En attente · envoi automatique","Queued · automatic delivery","Jiran aikawa kai tsaye")+" · "+model.pending, false)
            if(model.rejected>0) TextButton(onClick=model::dismissRejected,enabled=!model.busy) {
                Text(t("Envois refusés · compris","Rejected · dismiss","An ƙi · rufe")+" · "+model.rejected)
            }
            if (model.status != Status.OFFLINE && !(disconnected && model.status == Status.ONLINE)) Notice(model.status)
            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {
                if (model.demo) Text(t("Données fictives","Sample data","Misali"),color=MaterialTheme.colorScheme.primary)
                else TextButton(onClick={model.sync()},enabled=!model.busy){Text(t("Actualiser","Refresh","Sabunta"))}
                TextButton(onClick={if(model.pending>0) leaving=true else model.logout()},enabled=!model.busy){Text(if(model.demo) t("Quitter","Exit","Fita") else t("Déconnexion","Sign out","Fita"))}
            }
            if(!model.demo) NotificationOptIn()
            Text(model.username+" · "+date.format(data.synced)+" · Niamey",style=MaterialTheme.typography.bodySmall)
            Choices(data.schools.map { it.campus },pos) { chooseSchool(data.schools[it].school);pupil="" }
            Choices(children.map { it.name },chosen) { pupil=children[it].id }
            if (!model.demo) TextButton(onClick={linking=!linking}) { Text(t("+ Rattacher une école","+ Link a school","+ Haɗa makaranta")) }
            if (linking) {
                OutlinedTextField(code,{code=it},singleLine=true,label={Text(t("Code du secrétariat","School invitation code","Lambar makaranta"))})
                Button(enabled=!model.busy && code.trim().length>=12,onClick={model.sync(code);code="";linking=false}) {
                    Text(t("Valider en ligne","Link online","Tabbatar"))
                }
            }
        }
        if(child==null) item { Text(t("Aucun enfant rattaché","No linked child","Babu yaro")) }
        else {
            item {
                Column(Modifier.fillMaxWidth().background(Brush.horizontalGradient(listOf(MaterialTheme.colorScheme.secondaryContainer, Color.White)), RoundedCornerShape(20.dp)).padding(16.dp)) {
                    Text(child.name,Modifier.semantics { heading() },color=MaterialTheme.colorScheme.primary,style=MaterialTheme.typography.titleLarge,fontWeight=FontWeight.Bold)
                    Text(child.campus)
                    Text(child.grade, color=MaterialTheme.colorScheme.primary, style=MaterialTheme.typography.labelLarge)
                }
                Choices(tabs,tab){tab=it}
                if(tab==3) Text(t("Reste à payer","Outstanding","Ragowa")+" · "+
                    entries.sumOf { it.getLong("balance") }+" XOF",fontWeight=FontWeight.Bold)
            }
            if(entries.isEmpty()) item {
                Banner(t("Aucune donnée","No records","Babu bayani")+" · "+tabs[tab], false)
            }
            if(tab==4 && !model.demo && data.raw.optJSONArray("paper_children")?.let { a ->
                (0 until a.length()).any { a.getString(it)==child.id }
            }==true) item { key(child.id) { ComposeMessage(model,"family/papers/"+child.id,true) } }
            items(entries) { row ->
                key(child.id,tab,row.field("id")) { Detail(keys[tab],row,model) }
            }
        }
    }
}

private fun day(value:String) = if(value.isBlank()) "" else runCatching {
    OffsetDateTime.parse(value).atZoneSameInstant(zone).toLocalDate().toString()
}.getOrDefault(value)

@Composable
private fun Detail(key:String, r:JSONObject, model:ParentModel) {
    fun f(name:String)=r.field(name)
    val status = mapOf("ready" to t("Disponible","Ready","An shirya"),"refused" to t("Refusée","Declined","An ƙi"),
        "pending" to t("En attente","Pending","Jira"),"processing" to t("En traitement","Processing","Ana aiki"),
        "absent" to t("Absence","Absent","Rashi"),"late" to t("Retard","Late","Jinkiri"),
        "test" to t("Contrôle","Test","Gwaji"),"homework" to t("Devoir","Homework","Aikin gida"),
        "notice" to t("Annonce","Notice","Sanarwa"),"message" to t("Message","Message","Saƙo"),
        "document" to t("Document","Document","Takarda"))
    Card(colors=CardDefaults.cardColors(containerColor=Color.White),modifier=Modifier.fillMaxWidth(),
        border=BorderStroke(1.dp, Color(0xffdbe8e5))) {
        Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(6.dp)) {
            val title = when(key){
                "posts" -> f("title")
                "reports" -> f("school_year")+" · "+f("period")+" · v"+f("version")
                "bills" -> f("label")
                "alerts" -> status[f("state")] ?: f("state")
                else -> f("description")
            }
            Box(Modifier.size(32.dp, 4.dp).background(Color(0xffed842f), RoundedCornerShape(2.dp)))
            Text(title,Modifier.semantics { heading() },fontWeight=FontWeight.Bold,color=MaterialTheme.colorScheme.primary,style=MaterialTheme.typography.titleMedium)
            when(key) {
                "posts" -> {
                    Text(listOfNotNull(status[f("kind")], f("subject"),day(f("published"))).filter(String::isNotBlank).joinToString(" · "))
                    Text(f("body"))
                    if(f("due_at").isNotEmpty()) Banner(t("Échéance","Due","Rana")+" · "+day(f("due_at")), true)
                    if(f("completed_at").isNotEmpty()) Text("✓ "+day(f("completed_at")))
                    r.rows("replies").forEach { Text(day(it.field("sent"))+" · "+it.field("body")) }
                }
                "reports" -> {
                    if(f("average").isNotEmpty()) Banner(t("Moyenne","Average","Matsakaici")+" · "+f("average")+" / "+f("scale"), false)
                    if(f("position_in_class").isNotEmpty()) Text(t("Rang","Rank","Matsayi")+" · "+f("position_in_class"))
                    if(f("decision").isNotEmpty()) Text(f("decision"))
                }
                "bills" -> {
                    Banner(t("Solde / total","Balance / total","Ragowa / jimilla")+" · "+f("balance")+" / "+f("total_amount")+" XOF", false)
                    Text(f("invoice_number")+"  "+f("due_date"))
                }
                "alerts" -> Text(f("day")+"  "+f("lesson")+(if(f("minutes").isNotEmpty()) " · "+f("minutes")+" min" else ""))
                else -> Text((status[f("status")] ?: f("status"))+" · "+day(f("created"))+"  "+f("note"))
            }
            Actions(model,key,r)
        }
    }
}

private fun schoolColor(brand: JSONObject?, key: String, fallback: Color): Color {
    val hex = brand?.optString(key) ?: return fallback
    if (!hex.matches(Regex("#[0-9a-fA-F]{6}"))) return fallback
    return Color(android.graphics.Color.parseColor(hex))
}

@Composable
private fun SchoolHeader(name: String, brand: JSONObject?, ink: Color) {
    val logo = brand?.optString("logo").orEmpty()
    val bitmap = remember(logo) {
        runCatching {
            require(logo.startsWith("data:image/png;base64,") && logo.length <= 180000)
            val bytes = android.util.Base64.decode(logo.substringAfter(','), android.util.Base64.DEFAULT)
            val bounds = android.graphics.BitmapFactory.Options().apply { inJustDecodeBounds = true }
            android.graphics.BitmapFactory.decodeByteArray(bytes,0,bytes.size,bounds)
            require(bounds.outWidth in 1..512 && bounds.outHeight in 1..512)
            android.graphics.BitmapFactory.decodeByteArray(bytes,0,bytes.size)?.asImageBitmap()
        }.getOrNull()
    }
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        if (bitmap != null) Image(bitmap, null, Modifier.size(48.dp).background(Color.White, RoundedCornerShape(12.dp)).padding(4.dp))
        Column(Modifier.weight(1f)) {
            Text(name, color=ink, fontWeight=FontWeight.Bold, maxLines=2, overflow=TextOverflow.Ellipsis)
            val motto = brand?.optString("motto").orEmpty()
            if (motto.isNotBlank()) Text(motto, color=ink, style=MaterialTheme.typography.labelMedium, maxLines=1, overflow=TextOverflow.Ellipsis)
        }
    }
}
