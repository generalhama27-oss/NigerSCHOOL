package ne.nigerschool.parents

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.IOException

enum class Status { IDLE, ONLINE, OFFLINE, INVALID, CHANGE, CODE, ERROR, DENIED, SLOW }

class ParentModel(app: Application) : AndroidViewModel(app) {
    private val vault = Vault(app)
    private var session: JSONObject? = null
    private var access: String? = null
    var family by mutableStateOf<Family?>(null)
        private set
    var locked by mutableStateOf(vault.exists())
        private set
    var busy by mutableStateOf(false)
        private set
    var status by mutableStateOf(Status.IDLE)
        private set
    var username by mutableStateOf("")
        private set
    val demoAvailable = (app.applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0
    var demo by mutableStateOf(false)
        private set
    fun preview() {
        if (!demoAvailable || busy || locked || family != null || vault.exists()) return
        val json = getApplication<Application>().assets.open("demo.json").bufferedReader().use { it.readText() }
        demo = true
        username = "DÉMO"
        status = Status.IDLE
        family = Family(JSONObject(json))
    }
    private var stopped = false

    fun background() {
        stopped = true
        if (!demo && family != null) locked = true
    }
    fun foreground() { stopped = false }

    private suspend fun <T> io(block: () -> T) = withContext(Dispatchers.IO) { block() }

    private suspend fun wipe() {
        session = null
        access = null
        family = null
        username = ""
        locked = false
        io { vault.clear() }
    }

    private fun task(action: suspend () -> Unit) {
        if (busy) return
        busy = true
        viewModelScope.launch {
            try {
                action()
            } catch (_: Denied) {
                val hadCache = family != null
                runCatching { wipe() }
                status = if (hadCache) Status.DENIED else Status.INVALID
            } catch (e: ServerError) {
                status = when (e.status) {
                    429 -> Status.SLOW
                    409,422 -> if (family == null) Status.CHANGE else Status.CODE
                    else -> Status.ERROR
                }
            } catch (_: IOException) {
                status = Status.OFFLINE
            } catch (_: Exception) {
                status = Status.ERROR
            } finally {
                if (stopped && family != null) locked = true
                busy = false
            }
        }
    }

    private fun checkTokens(tokens: JSONObject) {
        val roles = tokens.getJSONArray("roles")
        if ((0 until roles.length()).none { roles.getString(it) == "parent" }) throw Denied()
    }

    fun login(host: String, user: String, password: String, replacement: String) = task {
        if (locked || family != null) return@task
        val api = Api(server(host))
        var tokens = io { api.call("auth/login",JSONObject().put("username",user.trim()).put("password",password)) }
        checkTokens(tokens)
        if (tokens.getBoolean("must_change_password")) {
            if (replacement.isBlank()) {
                status = Status.CHANGE
                return@task
            }
            tokens = io { api.call("auth/change-password",JSONObject()
                .put("current_password",password).put("new_password",replacement),tokens.getString("access_token")) }
            checkTokens(tokens)
        }
        val key = tokens.getString("access_token")
        val next = Family(io { api.call("family/snapshot",token=key) })
        val record = JSONObject().put("origin",api.origin).put("user",user.trim())
            .put("refresh_token",tokens.getString("refresh_token")).put("snapshot",next.raw)
        io { vault.save(record) }
        session = record
        username = user.trim()
        access = key
        family = next
        status = Status.ONLINE
    }

    fun unlock() = task {
        if (!locked) return@task
        val record = io { vault.read() }
        val restored = Family(record.getJSONObject("snapshot"))
        session = record
        username = record.getString("user")
        family = restored
        locked = false
        status = Status.OFFLINE
        fetch("")
    }

    fun sync(code: String = "") = task {
        if (!demo && !locked && family != null) fetch(code.trim())
    }

    private suspend fun fetch(code: String) {
        val record = checkNotNull(session)
        val api = Api(record.getString("origin"))
        suspend fun renew() {
            val tokens = io { api.call("auth/refresh",JSONObject().put("refresh_token",record.getString("refresh_token"))) }
            checkTokens(tokens)
            if (tokens.getBoolean("must_change_password")) throw Denied()
            record.put("refresh_token",tokens.getString("refresh_token"))
            access = tokens.getString("access_token")
            io { vault.save(record) }
        }
        suspend fun request(path: String, body: JSONObject? = null): JSONObject {
            if (access == null) renew()
            return try {
                io { api.call(path,body,access) }
            } catch (_: Denied) {
                renew()
                io { api.call(path,body,access) }
            }
        }
        if (code.isNotBlank()) request("family",JSONObject().put("code",code))
        val next = checkNotNull(family).update(request("family/snapshot"))
        record.put("snapshot",next.raw)
        try {
            io { vault.save(record) }
        } catch (e: Exception) {
            wipe()
            throw e
        }
        family = next
        status = Status.ONLINE
    }

    fun logout() = task {
        if (demo) {
            family = null
            demo = false
            username = ""
            return@task
        }
        val old = session ?: if (vault.exists()) runCatching { io { vault.read() } }.getOrNull() else null
        wipe()
        status = Status.IDLE
        if (old != null) runCatching {
            io { Api(old.getString("origin")).call("auth/logout",
                JSONObject().put("refresh_token",old.getString("refresh_token"))) }
        }
    }
}
