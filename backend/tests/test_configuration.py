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
    first.update(language="ha", modules=["finance"], color="#003366")
    first["cycles"][1].update(periods=2, scale=50)
    assert client.put(URL, headers=headers("demo-a.parent"), json=first).status_code == 403
    for invalid in [dict(pattern="bad"), dict(modules=["unknown"]), dict(establishment_id="B")]:
        assert client.put(URL, headers=a, json=first | invalid).status_code == 422
    response = client.put(URL, headers=a, json=first)
    assert response.status_code == 200, response.text
    assert client.get(URL, headers=a).json() == dict(first, code="DEMO-A", revision=1)
    assert client.get(URL, headers=b).json() == other
    assert client.get(URL + "/modules/finance", headers=a).status_code == 200
    assert client.get(URL + "/modules/finance", headers=b).status_code == 403
    other.pop("code")
    other.update(language="en", modules=["messages"])
    assert client.put(URL, headers=b, json=other).status_code == 200
    assert client.get(URL, headers=b).json()["language"] == "en"
