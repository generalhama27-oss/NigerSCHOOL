package ne.nigerschool.parents

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class FamilyTest {
    @Test fun schoolLinkOnlyAcceptsExactOrigin() {
        val key = "12345678-1234-1234-1234-123456789abc"
        assertEquals("https://school.test" to key, schoolLink("https://school.test/?school=$key"))
        assertNull(schoolLink("http://school.test/?school=$key"))
        assertNull(schoolLink("https://foo@school.test/?school=$key"))
        assertNull(schoolLink("https://school.test/?school=$key&extra=1"))
    }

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

    @Test fun claimAcceptsFamilyArray() {
        val roster=sample().getJSONArray("children").toString().toByteArray()
        assertEquals(2,responseObject("family",roster).rows("children").size)
        assertTrue(runCatching { responseObject("family/snapshot",roster) }.isFailure)
    }

    @Test fun documentsFollowBalancesAndRevocations() {
        val json=sample()
        val bill=json.getJSONArray("bills").getJSONObject(0).put("id","invoice")
        bill.put("receipts",org.json.JSONArray().put(JSONObject().put("id","receipt")))
        val first=Family(json).documents()
        assertEquals(setOf(Document("family/billing/invoice.pdf","22000"),
            Document("family/billing/invoice.pdf?receipt=receipt")),first)
        bill.put("balance",30000).remove("receipts")
        assertTrue(first.intersect(Family(json).documents()).isEmpty())
        assertTrue(files("papers",JSONObject().put("id","pending").put("status","processing")).isEmpty())
    }

    @Test fun onlyHttpsOrigins() {
        assertEquals("https://school.example:8443",server("https://school.example:8443/"))
        for (url in listOf("http://example.org","https://x@y","https://x/path","https://x?y","https://x#y")) {
            assertTrue(runCatching { server(url) }.isFailure)
        }
    }

    @Test fun resumeAfterLostResponse() = kotlinx.coroutines.runBlocking {
        val record=JSONObject()
        val box=Outbox(record)
        Family(sample()).children.forEach { box.add("family/papers/"+it.id,JSONObject().put("description","Test")) }
        val first=record.rows("queue").first().getString("id")
        try {
            box.drain({ fail() }) { throw java.io.IOException() }
            fail()
        } catch(_:java.io.IOException) {}
        val restored=JSONObject(record.toString())
        val sent=mutableListOf<String>()
        val retry=Outbox(restored)
        retry.drain({}) {
            sent.add(it.getString("id"))
            if(sent.size==1) throw ServerError(410)
        }
        assertEquals(first,sent.first())
        assertEquals(2,sent.toSet().size)
        assertEquals(0,retry.size)
        assertEquals(1,restored.getInt("rejected"))
    }
}
