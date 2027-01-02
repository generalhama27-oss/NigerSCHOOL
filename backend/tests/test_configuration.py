from app.cli import create_establishment, create_user
from tests.conftest import login, bearer, PWD

URL = "/api/v1/configuration"


def test_initial_configuration(client, owner):
    create_establishment(owner, "NEW", "Nouvelle école")
    create_user(owner, "NEW", "direction-new", "direction", PWD)
    h = bearer(login(client, "direction-new"))
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers=bearer(login(client, "teacher"))).status_code == 403
    data = client.get(URL, headers=h).json()
    assert data.pop("code") == "NEW"
    data.update(start="2026-10-01", end="2027-06-30", cycles=[
        dict(code="MAT", name="Maternelle", levels=["PS"], periods=3, scale=None),
        dict(code="COL", name="Collège", levels=["6e"], periods=2, scale=100)])
    response = client.put(URL, headers=h, json=data)
    assert response.status_code == 200, response.text
    assert response.json()["cycles"] == data["cycles"]
    assert client.put(URL, headers=h, json=data).status_code == 409


def test_two_schools(client, demo_accounts):
    credentials = demo_accounts
    def headers(name):
        return bearer(login(client, name, credentials[name]))

    a, b = headers("demo-a.direction"), headers("demo-b.direction")
    first = client.get(URL, headers=a).json()
    other = client.get(URL, headers=b).json()
    assert first.pop("code") == "DEMO-A" and other["code"] == "DEMO-B"
    assert first["cycles"][0]["scale"] is None
    assert other["cycles"][0]["scale"] == 100
    assert other["white_label"] and not first["white_label"]
    assert first["logo"] != other["logo"]
    first.update(motto="Excellence A", accent="#eeddaa", white_label=True)
    first.update(language="ha", modules=["finance"], color="#003366")
    first["cycles"][1].update(periods=2, scale=50)
    assert client.put(URL, headers=headers("demo-a.parent"), json=first).status_code == 403
    for invalid in [dict(logo="data:image/png;base64,iVBORw0KGgo="), dict(accent="red"),
                    dict(motto="A"*61), dict(white_label="false"), dict(pattern="bad"), dict(modules=["unknown"]), dict(establishment_id="B")]:
        assert client.put(URL, headers=a, json=first | invalid).status_code == 422
    response = client.put(URL, headers=a, json=first)
    assert response.status_code == 200, response.text
    assert client.get(URL, headers=a).json() == dict(first, code="DEMO-A", revision=1)
    assert client.get(URL, headers=b).json() == other
    for user, expected in ((a,first),(b,other)):
        portal = client.get("/api/v1/portal",headers=user).json()
        for key in ["logo","color","accent","motto","white_label"]:
            assert portal[key] == expected[key]
    assert client.get(URL + "/modules/finance", headers=a).status_code == 200
    assert client.get(URL + "/modules/finance", headers=b).status_code == 403
    other.pop("code")
    other.update(language="en", modules=["messages"])
    assert client.put(URL, headers=b, json=other).status_code == 200
    assert client.get(URL, headers=b).json()["language"] == "en"


def test_specimen(client, demo_accounts):
    from io import BytesIO
    from pypdf import PdfReader
    for school in ("demo-a","demo-b"):
        user = school + ".direction"
        h = bearer(login(client,user,demo_accounts[user]))
        saved = client.get(URL,headers=h).json()
        body = {k:saved[k] for k in ("name","color","accent","white_label","logo")}
        body.update(motto="Essai "+school, hundred=school=="demo-b")
        path = URL + "/preview.pdf"
        result = client.post(path,headers=h,json=body)
        assert result.status_code == 200
        page = PdfReader(BytesIO(result.content)).pages[0]
        text = page.extract_text()
        assert "SPÉCIMEN" in text and body["motto"] in text and body["name"] in text
        assert ("69.17 / 100" if body["hundred"] else "14.33 / 20") in text
        assert len(page.images) == (1 if body["white_label"] else 2)
        assert client.get(URL,headers=h).json() == saved
        parent = school + ".parent"
        hp = bearer(login(client,parent,demo_accounts[parent]))
        assert client.post(path,headers=hp,json=body).status_code == 403
        assert all(c["brand"]["logo"] == saved["logo"] for c in client.get("/api/v1/family",headers=hp).json())


def test_three_minutes(client, demo_accounts, owner):
    from sqlalchemy import text
    from pypdf import PdfReader
    from io import BytesIO
    shares = []
    def read(ticket):
        return client.post(URL+"/specimen",json=ticket)
    for school in ("demo-a","demo-b"):
        user = school+".direction"
        h = bearer(login(client,user,demo_accounts[user]))
        profile = client.get("/api/v1/portal",headers=h).json()
        public = client.get(URL+"/login/"+profile["school"]["login_key"]).json()
        assert set(public) == {"name","logo","motto","color","accent","white_label"}
        assert public["logo"] == profile["logo"]
        parent = school+".parent"
        hp = bearer(login(client,parent,demo_accounts[parent]))
        brand = client.get("/api/v1/family/snapshot",headers=hp).json()["brands"]
        assert list(brand.values())[0]["color"] == public["color"]
        assert client.post(URL+"/share",headers=hp,json=public).status_code == 403
        public["motto"] = "Essai "+school
        for i in range(2):
            result = client.post(URL+"/share",headers=h,json=public).json()
            assert result["seconds"] == 180
            if i:
                assert read(ticket).status_code == 410
            ticket = {"token": result["token"]}
        pdf = read(ticket)
        assert "no-store" in pdf.headers["cache-control"]
        assert public["motto"] in PdfReader(BytesIO(pdf.content)).pages[0].extract_text()
        shares.append((h,ticket))
    (a,first),(b,second) = shares
    client.post(URL+"/revoke",headers=b,json=first)
    assert read(first).status_code == 200
    client.post(URL+"/revoke",headers=a,json=first)
    assert read(first).status_code == 410 and read(second).status_code == 200
    with owner.begin() as db:
        db.execute(text("UPDATE demo_previews SET expires=now()-interval '1 second'"))
    assert read(second).status_code == 410
