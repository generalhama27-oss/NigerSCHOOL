package ne.nigerschool.parents

import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

@RunWith(AndroidJUnit4::class)
class DeviceTest {
    @Test fun demoDoesNotPersistOrMixAccounts() {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        val vault = Vault(ctx)
        vault.clear()
        ActivityScenario.launch(MainActivity::class.java).use { activity ->
            activity.onActivity {
                val vm = androidx.lifecycle.ViewModelProvider(it)[ParentModel::class.java]
                vm.preview()
                val family = checkNotNull(vm.family)
                assertTrue(vm.demo)
                assertEquals(2, family.schools.size)
                assertEquals(3, family.children.size)
                assertEquals(22000L, family.entries(family.children.first(), "bills").single().getLong("balance"))
                assertEquals(0L, family.entries(family.children.last(), "bills").single().getLong("balance"))
                assertFalse(vault.exists())
            }
            InstrumentationRegistry.getInstrumentation().waitForIdleSync()
            activity.onActivity {
                val vm = androidx.lifecycle.ViewModelProvider(it)[ParentModel::class.java]
                vm.logout()
                assertNull(vm.family)
                assertFalse(vault.exists())
            }
        }
    }

    @Test fun encryptedDocumentsSurviveOfflineAndRespectScope() {
        val ctx=InstrumentationRegistry.getInstrumentation().targetContext
        val vault=Vault(ctx)
        vault.clear()
        val raw=JSONObject(ctx.assets.open("demo.json").bufferedReader().use { it.readText() })
        val family=Family(raw)
        val doc=family.documents().first()
        val pdf=ctx.assets.open("sample.pdf").use { it.readBytes() }
        try {
            vault.keep(family.account,doc,pdf)
            assertNull(vault.cached("another-parent",doc))
            val restored=checkNotNull(Vault(ctx).cached(family.account,doc))
            assertArrayEquals(pdf,restored)
            val rendered=pageOf(ctx,restored,0)
            assertEquals(2,rendered.second)
            pageOf(ctx,restored,1).first.recycle()
            assertTrue(rendered.first.width>0)
            rendered.first.recycle()
            val dir=File(ctx.noBackupFilesDir,"attachments")
            assertFalse(dir.listFiles()!!.single().readText().contains("%PDF"))
            raw.put("posts",org.json.JSONArray())
            vault.prune(Family(raw))
            assertNull(vault.cached(family.account,doc))
            vault.keep(family.account,doc,pdf)
        } finally { vault.clear() }
        assertNull(vault.cached(family.account,doc))
    }

    @Test fun protectedCacheAndOfflineLaunch() {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        val vault = Vault(ctx)
        vault.clear()
        try {
            val raw = JSONObject("""{"schema":1,"account":"demo-parent","synced":"2027-01-01T11:00:00Z",
                "children":[{"school_id":"a","child_id":"1","school_name":"DEMO-A","first_name":"A","last_name":"Démo"},
                {"school_id":"b","child_id":"2","school_name":"DEMO-B","first_name":"B","last_name":"Démo"}],
                "bills":[],"reports":[],"posts":[],"alerts":[],"papers":[]}""")
            val record=JSONObject()
            Outbox(record).add("family/papers/1",JSONObject().put("description","secret-document"))
            vault.save(record.put("snapshot",raw).put("user","demo-parent")
                .put("origin","https://127.0.0.1:1").put("refresh_token","offline-test"))
            val file = File(ctx.noBackupFilesDir,"family.cache")
            assertFalse(file.readText().contains("demo-parent"))
            assertFalse(file.readText().contains("secret-document"))
            assertEquals(1,Outbox(Vault(ctx).read()).size)
            assertEquals(2,Family(Vault(ctx).read().getJSONObject("snapshot")).schools.size)
            ActivityScenario.launch(MainActivity::class.java).use { activity ->
                activity.onActivity {
                    val vm = androidx.lifecycle.ViewModelProvider(it)[ParentModel::class.java]
                    assertTrue(vm.locked)
                    assertNull(vm.family)
                    // Simuler le retour positif du déverrouillage système.
                    vm.unlock()
                }
                val deadline = android.os.SystemClock.elapsedRealtime() + 20000
                var ready = false
                while (!ready && android.os.SystemClock.elapsedRealtime() < deadline) {
                    Thread.sleep(100)
                    activity.onActivity {
                        val vm = androidx.lifecycle.ViewModelProvider(it)[ParentModel::class.java]
                        ready = !vm.busy && vm.family != null
                    }
                }
                assertTrue(ready)
                activity.onActivity {
                    val vm = androidx.lifecycle.ViewModelProvider(it)[ParentModel::class.java]
                    assertEquals(Status.OFFLINE,vm.status)
                    assertEquals(1,vm.pending)
                    assertEquals(2,vm.family!!.schools.size)
                    assertFalse(vm.locked)
                    vm.background()
                    assertTrue(vm.locked)
                }
            }
            file.writeBytes(file.readBytes().apply { this[lastIndex]=(this[lastIndex].toInt() xor 1).toByte() })
            assertTrue(runCatching { vault.read() }.isFailure)
        } finally {
            vault.clear()
        }
        assertFalse(Vault(ctx).exists())
    }
}
