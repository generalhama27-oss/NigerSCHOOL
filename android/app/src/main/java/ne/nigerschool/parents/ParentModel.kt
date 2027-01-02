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
import kotlinx.coroutines.sync.withLock

enum class Status { IDLE, ONLINE, OFFLINE, INVALID, CHANGE, CODE, ERROR, DENIED, SLOW, SENT, UNCERTAIN, SAVED, MISSING }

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
    var opened by mutableStateOf<ByteArray?>(null)
        private set
    fun closeFile() { opened=null }

    var pending by mutableStateOf(0)
        private set
    var rejected by mutableStateOf(0)
        private set

    private fun counts(record:JSONObject) {
        pending=Outbox(record).size
        rejected=record.optInt("rejected")
    }

    internal suspend fun refreshInBackground() {
        if(!vault.exists()) return
        val record=io { vault.read() }
        session=record
        family=Family(record.getJSONObject("snapshot"))
        try { fetch("") } catch(_:Denied) { wipe() }
    }

    private var stopped = false

    fun background() {
        stopped = true
        closeFile()
        if (!demo && family != null) locked = true
    }
    fun foreground() { stopped = false }

    private suspend fun <T> io(block: () -> T) = withContext(Dispatchers.IO) { block() }

    private suspend fun wipe() {
        closeFile()
        cancelNotice(getApplication())
        pending=0
        rejected=0
        getApplication<Application>().getSystemService(android.app.job.JobScheduler::class.java).cancelAll()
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
            sessionLock.withLock {
            try {
                if(session!=null && !locked) {
                    if(!vault.exists()) throw Denied()
                    val latest=io { vault.read() }
                    family=checkNotNull(family).update(latest.getJSONObject("snapshot"))
                    session=latest
                    counts(latest)
                }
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
                if (stopped && !demo && family != null) { closeFile(); locked = true }
                busy = false
            }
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
        schedule(getApplication(),true)
        schedule(getApplication())
        status = Status.ONLINE
    }

    fun unlock() = task {
        if (!locked) return@task
        val record = io { vault.read() }
        val restored = Family(record.getJSONObject("snapshot"))
        session = record
        username = record.getString("user")
        family = restored
        counts(record)
        schedule(getApplication(),true)
        locked = false
        status = Status.OFFLINE
        fetch("")
    }

    fun sync(code: String = "") = task {
        if (!demo && !locked && family != null && opened==null) fetch(code.trim())
    }

    private suspend fun <T> authorized(block:(Api,String)->T):T {
        val record = checkNotNull(session)
        val api = Api(record.getString("origin"))
        suspend fun renew() = withContext(kotlinx.coroutines.NonCancellable) {
            val tokens = io { api.call("auth/refresh",JSONObject().put("refresh_token",record.getString("refresh_token"))) }
            checkTokens(tokens)
            if (tokens.getBoolean("must_change_password")) throw Denied()
            record.put("refresh_token",tokens.getString("refresh_token"))
            access = tokens.getString("access_token")
            io { vault.save(record) }
        }
        if (access == null) renew()
        return try {
            io { block(api,checkNotNull(access)) }
        } catch (_: Denied) {
            renew()
            io { block(api,checkNotNull(access)) }
        }
    }

    private suspend fun fetch(code:String) {
        val record=checkNotNull(session)
        if(code.isNotBlank()) authorized { api,key -> api.call("family",JSONObject().put("code",code),key) }
        Outbox(record).drain({
            io { vault.save(record) }
            counts(record)
        }) { action -> authorized { api,key -> api.call("family/outbox",action,key) } }
        val previous=checkNotNull(family)
        val next=previous.update(authorized { api,key -> api.call("family/snapshot",token=key) })
        record.put("snapshot",next.raw)
        try {
            io { vault.prune(next); vault.save(record) }
        } catch(e:Exception) {
            wipe()
            throw e
        }
        family=next
        val token=io { pushToken(getApplication()) }
        if(token!=null && (token!=record.field("device") ||
                System.currentTimeMillis()-record.optLong("registered")>86400000L)) {
            authorized { api,key -> api.call("family/device",JSONObject().put("token",token),key) }
            record.put("device",token).put("registered",System.currentTimeMillis())
            io { vault.save(record) }
        }
        status=Status.ONLINE
        val count=(next.updates()-previous.updates()).size
        if(count>0) runCatching { notifyChanges(getApplication(),count) }
    }

    fun open(doc:Document) = task {
        val current=family ?: return@task
        if(locked || doc !in current.documents()) return@task
        if(demo) {
            val sample = when (doc.path) {
                "family/reports/demo-a.pdf" -> "demo-a.pdf"
                "family/reports/demo-b.pdf" -> "demo-b.pdf"
                else -> "sample.pdf"
            }
            opened=io { getApplication<Application>().assets.open(sample).use { it.readBytes() } }
            return@task
        }
        val cached=io { vault.cached(current.account,doc) }
        if(cached!=null) {
            opened=cached
            return@task
        }
        try {
            val bytes=authorized { api,key -> api.download(doc,key) }
            io { vault.keep(current.account,doc,bytes) }
            opened=bytes
        } catch(e:ServerError) {
            if(e.status!=404) throw e
            fetch("")
            status=Status.MISSING
        }
    }

    fun submit(path:String, body:JSONObject, accepted:()->Unit) = task {
        if(locked || family==null || demo) return@task
        val record=checkNotNull(session)
        Outbox(record).add(path,body)
        io { vault.save(record) }
        counts(record)
        accepted()
        try {
            fetch("")
            status=if(rejected>0) Status.MISSING else Status.SENT
        } finally {
            if(pending>0) schedule(getApplication())
        }
    }

    fun dismissRejected() = task {
        val record=checkNotNull(session)
        record.remove("rejected")
        io { vault.save(record) }
        counts(record)
    }

    fun logout() = task {
        if (demo) {
            family = null
            demo = false
            username = ""
            return@task
        }
        val old = if (vault.exists()) runCatching { io { vault.read() } }.getOrNull() else null
        wipe()
        status = Status.IDLE
        if (old != null) runCatching {
            io { Api(old.getString("origin")).call("auth/logout",
                JSONObject().put("refresh_token",old.getString("refresh_token"))) }
        }
    }
}
