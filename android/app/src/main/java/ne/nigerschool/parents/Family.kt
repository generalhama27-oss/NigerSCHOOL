package ne.nigerschool.parents

import org.json.JSONObject
import java.net.URI
import java.io.ByteArrayOutputStream
import java.time.Instant

fun server(input: String): String {
    val uri = URI(input.trim())
    require(uri.scheme == "https" && uri.host != null && uri.userInfo == null &&
        uri.rawQuery == null && uri.fragment == null && uri.path in listOf("", "/") &&
        (uri.port == -1 || uri.port in 1..65535))
    return uri.toASCIIString().trimEnd('/')
}

// Only accept a school sign-in link on the exact HTTPS origin entered by the user.
fun schoolLink(input: String): Pair<String,String>? {
    val match = Regex("https://[^/?#]+/\\?school=([a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12})")
        .matchEntire(input.trim()) ?: return null
    val origin = runCatching { server(input.trim().substringBefore('?')) }.getOrNull() ?: return null
    return origin to match.groupValues[1]
}

fun JSONObject.rows(key: String): List<JSONObject> {
    val array = getJSONArray(key)
    return List(array.length()) { array.getJSONObject(it) }
}

fun JSONObject.field(key: String) = if (isNull(key)) "" else get(key).toString()

data class Child(val school: String, val id: String, val campus: String, val name: String, val grade: String)

class Family(val raw: JSONObject) {
    val account = raw.getString("account")
    val synced: Instant = Instant.parse(raw.getString("synced"))
    val children = raw.rows("children").map {
        Child(it.getString("school_id"), it.getString("child_id"), it.getString("school_name"),
            it.getString("first_name") + " " + it.getString("last_name"),
            listOf(it.field("class_name"), it.field("matricule"), it.field("year_label")).filter(String::isNotBlank).joinToString(" · "))
    }
    val schools = children.distinctBy { it.school }
    private val sections = listOf("posts","alerts","reports","bills","papers").associateWith { raw.rows(it) }

    init {
        require(raw.getInt("schema") == 1 && account.isNotBlank())
        val allowed = children.map { it.school to it.id }.toSet()
        require(sections.values.flatten().all {
            (it.getString("school_id") to it.getString("child_id")) in allowed
        })
    }

    fun entries(child: Child, key: String) = sections.getValue(key).filter {
        it.getString("school_id") == child.school && it.getString("child_id") == child.id
    }
    fun documents() = sections.flatMap { (section, entries) ->
        entries.flatMap { files(section, it) }
    }.toSet()

    fun updates() = sections.flatMap { (section, entries) ->
        entries.mapNotNull {
            val change = when(section) {
                "posts" -> it.field("staff_reply")
                "papers" -> it.field("updated")
                "alerts" -> it.field("changed_at")
                "bills" -> it.field("balance")
                else -> it.field("version")
            }
            it.field("id").takeIf(String::isNotEmpty)?.let { id -> "$section/$id/$change" }
        }
    }.toSet()

    fun update(next: JSONObject) = Family(next).also { require(it.account == account) }
}

class Denied : Exception()
class ServerError(val status: Int) : Exception()

data class Document(val path:String, val version:String = "")

fun files(section:String, row:JSONObject): List<Document> {
    val id=row.field("id")
    if (id.isBlank()) return emptyList()
    return when(section) {
        "reports" -> listOf(Document("family/reports/$id.pdf"))
        "posts" -> if (row.field("filename").isNotBlank()) listOf(Document("family/communications/$id/file")) else emptyList()
        "papers" -> if (row.field("status")=="ready") listOf(Document("family/papers/$id/file")) else emptyList()
        "bills" -> listOf(Document("family/billing/$id.pdf",row.field("balance"))) +
            (if(row.isNull("receipts")) emptyList() else row.rows("receipts").map {
                Document("family/billing/$id.pdf?receipt="+it.getString("id"))
            })
        else -> emptyList()
    }
}

internal fun responseObject(path:String,bytes:ByteArray):JSONObject {
    if(bytes.isEmpty()) return JSONObject()
    val text=String(bytes,Charsets.UTF_8)
    // POST /family renvoie la liste des enfants, puis on recharge le snapshot complet.
    return if(path=="family") JSONObject().put("children",org.json.JSONArray(text)) else JSONObject(text)
}

class Api(val origin: String) {
    fun call(path: String, body: JSONObject? = null, token: String? = null): JSONObject {
        val result = exchange(path,body,token,false)
        return responseObject(path,result)
    }

    fun download(doc:Document,token:String) = exchange(doc.path,null,token,true)

    private fun exchange(path:String,body:JSONObject?,token:String?,binary:Boolean):ByteArray {
        val url = URI(server(origin) + "/api/v1/" + path).toURL()
        val c = url.openConnection() as javax.net.ssl.HttpsURLConnection
        try {
            c.connectTimeout = 10000
            c.readTimeout = 25000
            c.instanceFollowRedirects = false
            c.useCaches = false
            c.setRequestProperty("Accept", if(binary) "application/pdf,image/jpeg,image/png" else "application/json")
            if (token != null) c.setRequestProperty("Authorization", "Bearer $token")
            if (body != null) {
                c.requestMethod = "POST"
                c.doOutput = true
                c.setRequestProperty("Content-Type", "application/json")
                val bytes = body.toString().toByteArray()
                c.setFixedLengthStreamingMode(bytes.size)
                c.outputStream.use { it.write(bytes) }
            }
            val status = c.responseCode
            if (status in listOf(401,403)) throw Denied()
            if (status !in 200..299) throw ServerError(status)
            if (status == 204) return ByteArray(0)
            if(binary) require(c.contentType?.substringBefore(';') in setOf("application/pdf","image/jpeg","image/png"))
            return c.inputStream.use { stream ->
                val out = ByteArrayOutputStream()
                val buffer=ByteArray(16384)
                while(true) {
                    val n=stream.read(buffer)
                    if(n<0) break
                    require(out.size()+n<=16*1024*1024)
                    out.write(buffer,0,n)
                }
                out.toByteArray()
            }
        } finally {
            c.disconnect()
        }
    }
}
