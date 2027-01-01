package ne.nigerschool.parents

import org.json.JSONObject
import java.net.URI
import java.time.Instant

fun server(input: String): String {
    val uri = URI(input.trim())
    require(uri.scheme == "https" && uri.host != null && uri.userInfo == null &&
        uri.rawQuery == null && uri.fragment == null && uri.path in listOf("", "/") &&
        (uri.port == -1 || uri.port in 1..65535))
    return uri.toASCIIString().trimEnd('/')
}

fun JSONObject.rows(key: String): List<JSONObject> {
    val array = getJSONArray(key)
    return List(array.length()) { array.getJSONObject(it) }
}

fun JSONObject.field(key: String) = if (isNull(key)) "" else getString(key)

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
    fun update(next: JSONObject) = Family(next).also { require(it.account == account) }
}

class Denied : Exception()
class ServerError(val status: Int) : Exception()

class Api(val origin: String) {
    fun call(path: String, body: JSONObject? = null, token: String? = null): JSONObject {
        val url = URI(server(origin) + "/api/v1/" + path).toURL()
        val c = url.openConnection() as javax.net.ssl.HttpsURLConnection
        try {
            c.connectTimeout = 10000
            c.readTimeout = 25000
            c.instanceFollowRedirects = false
            c.useCaches = false
            c.setRequestProperty("Accept", "application/json")
            if (token != null) c.setRequestProperty("Authorization", "Bearer $token")
            if (body != null) {
                c.requestMethod = "POST"
                c.doOutput = true
                c.setRequestProperty("Content-Type", "application/json")
                c.outputStream.use { it.write(body.toString().toByteArray()) }
            }
            val status = c.responseCode
            if (status in listOf(401,403)) throw Denied()
            if (status !in 200..299) throw ServerError(status)
            if (status == 204) return JSONObject()
            return JSONObject(c.inputStream.bufferedReader().use { it.readText() })
        } finally {
            c.disconnect()
        }
    }
}
