package ne.nigerschool.parents

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class FamilyTest {
    private fun sample() = JSONObject("""{
        "schema":1,"account":"parent","synced":"2027-01-01T11:00:00+00:00",
        "children":[
            {"school_id":"a","child_id":"1","school_name":"École A","first_name":"Aya","last_name":"Démo"},
            {"school_id":"b","child_id":"2","school_name":"École B","first_name":"Ali","last_name":"Démo"}],
        "bills":[{"school_id":"b","child_id":"2","balance":22000}],
        "posts":[],"alerts":[],"reports":[],"papers":[]
    }""")

    @Test fun separatesSchoolsAndRestoresOffline() {
        val cached = Family(JSONObject(sample().toString()))
        assertEquals(2,cached.schools.size)
        assertEquals("2027-01-01T11:00:00Z",cached.synced.toString())
        assertTrue(cached.entries(cached.children.first(),"bills").isEmpty())
        assertEquals(22000,cached.entries(cached.children.last(),"bills").single().getInt("balance"))
    }

    @Test fun removesRevokedSchoolOnReplacement() {
        val data = sample()
        data.getJSONArray("children").remove(1)
        data.getJSONArray("bills").remove(0)
        val updated = Family(sample()).update(data)
        assertEquals("a", updated.schools.single().school)
        assertTrue(updated.raw.rows("bills").isEmpty())
    }

    @Test fun refusesPartialOrForeignSnapshots() {
        val current = Family(sample())
        assertTrue(runCatching { current.update(sample().put("account","other")) }.isFailure)
        assertTrue(runCatching { current.update(sample().apply { remove("posts") }) }.isFailure)
        val mixed = sample()
        mixed.getJSONArray("bills").getJSONObject(0).put("school_id","a")
        assertTrue(runCatching { current.update(mixed) }.isFailure)
        assertEquals(2,current.children.size)
    }

    @Test fun onlyHttpsOrigins() {
        assertEquals("https://school.example:8443",server("https://school.example:8443/"))
        for (url in listOf("http://example.org","https://x@y","https://x/path","https://x?y","https://x#y")) {
            assertTrue(runCatching { server(url) }.isFailure)
        }
    }
}
