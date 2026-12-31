import pytest
from tests.conftest import login, bearer

URL = "/api/v1/portal"


def test_school_portals(client, demo_accounts):
    def session(name):
        return bearer(login(client, name, demo_accounts[name]))

    a, b = [session(f"demo-{s}.direction") for s in "ab"]
    ta, tb = [session(f"demo-{s}.teacher") for s in "ab"]
    assert client.get(URL, headers=session("demo-a.parent")).status_code == 403
    for h, counts in [(a, (500, 20, 35)), (b, (80, 4, 8))]:
        data = client.get(URL, headers=h).json()
        assert (sum(c["students"] for c in data["cycles"]),
                sum(c["classes"] for c in data["cycles"]), data["teachers"]) == counts
    assert "cycles" not in client.get(URL, headers=ta).json()
    path = URL + "/roles/teacher"
    grants = {"permissions": ["statistics", "directory"]}
    assert client.put(path, headers=ta, json=grants).status_code == 403
    assert client.put(path, headers=a, json={"permissions": ["manage"]}).status_code == 422
    assert client.put(path, headers=a, json=grants).status_code == 200
    assert client.get(URL + "/users", headers=tb).status_code == 403
    assert all(u["username"].startswith("demo-a.") for u in client.get(URL + "/users", headers=ta).json())
    assert client.put(path, headers=a, json={"permissions": []}).status_code == 200
    assert client.get(URL + "/users", headers=ta).status_code == 403
    assert client.put(URL + "/language/ha", headers=ta).status_code == 200
    assert client.get(URL, headers=ta).json()["language"] == "ha"


@pytest.mark.parametrize("primary,other", [("demo-a","demo-b"),("demo-b","demo-a")])
def test_manage(client, demo_accounts, primary, other):
    users = URL + "/users"
    # Le compte de direction ne doit pas être récupérable via la réinitialisation.
    a, b = [bearer(login(client, n, demo_accounts[n])) for n in (primary+".direction", other+".direction")]
    target_id = client.get(URL, headers=a).json()["id"]
    assert client.post(f"/api/v1/users/{target_id}/reset-password", headers=a).status_code == 400
    assert client.put(users + "/" + target_id, headers=a, json={"role":"teacher","active":False}).status_code == 403
    body = {"username": primary+".gestion.test", "role": "accountant"}
    assert client.post(users, headers=bearer(login(client, "direction")), json=body).status_code == 403
    assert client.post(users, headers=a, json=body | {"role": "super_admin"}).status_code == 422
    result = client.post(users, headers=a, json=body).json()
    assert client.post(users, headers=a, json=body).status_code == 409
    target = users + "/" + result["id"]
    edit = {"role": "supervisor", "active": True}
    assert client.put(target, headers=b, json=edit).status_code == 404
    assert client.put(target, headers=a, json=edit).status_code == 200
    pw = result["temporary_password"]
    session = bearer(login(client, body["username"], pw))
    assert client.get(URL, headers=session).status_code == 403
    session = bearer(client.post("/api/v1/auth/change-password", headers=session,
        json={"current_password": pw, "new_password": "Exemple!Change2027"}))
    assert client.get(URL, headers=session).json()["roles"] == ["supervisor"]
    assert client.put(target, headers=a, json=edit | {"active": False}).status_code == 200
    assert client.get(URL, headers=session).status_code == 401

    assert client.put(target, headers=a, json=edit).status_code == 200
    assert login(client, body["username"], "Exemple!Change2027").status_code == 200
    reset = "/api/v1/users/" + result["id"] + "/reset-password"
    assert client.post(reset, headers=b).status_code == 404
    fresh = client.post(reset, headers=a).json()["temporary_password"]
    assert login(client, body["username"], fresh).json()["must_change_password"]
