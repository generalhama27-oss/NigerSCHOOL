package ne.nigerschool.parents

import android.app.job.*
import android.content.ComponentName
import android.content.Context
import kotlinx.coroutines.*
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID

internal val sessionLock = Mutex()

internal class Outbox(private val record:JSONObject) {
    private val queue = record.optJSONArray("queue") ?: JSONArray().also { record.put("queue",it) }
    val size get() = queue.length()
    fun add(path:String,body:JSONObject) {
        require(size < 100)
        queue.put(JSONObject().put("id",UUID.randomUUID().toString()).put("path",path).put("body",body))
    }

    suspend fun drain(save:suspend ()->Unit, send:suspend (JSONObject)->Unit) {
        while(size>0) {
            try {
                send(queue.getJSONObject(0))
            } catch (e:ServerError) {
                if(e.status !in listOf(409,410,422)) throw e
                record.put("rejected",record.optInt("rejected")+1)
            }
            queue.remove(0)
            save()
        }
    }
}

internal fun schedule(ctx:Context, periodic:Boolean=false) {
    val job=JobInfo.Builder(if(periodic) 81 else 82,ComponentName(ctx,FamilyJob::class.java))
        .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true)
    if(periodic) job.setPeriodic(30*60_000L)
    ctx.getSystemService(JobScheduler::class.java).schedule(job.build())
}

class FamilyJob:JobService() {
    private val jobs=mutableMapOf<Int,Job>()
    override fun onStartJob(params:JobParameters):Boolean {
        jobs[params.jobId]=CoroutineScope(Dispatchers.Main).launch {
            val retry=try {
                sessionLock.withLock { ParentModel(application).refreshInBackground() }
                false
            } catch(e:CancellationException) { throw e }
              catch(_:Exception) { true }
            jobs.remove(params.jobId)
            jobFinished(params,retry)
        }
        return true
    }
    override fun onStopJob(params:JobParameters):Boolean {
        jobs.remove(params.jobId)?.cancel()
        return true
    }
}
