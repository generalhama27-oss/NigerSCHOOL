import pytest
from sqlalchemy import text
from tests.conftest import bearer, login

BASE = "/api/v1/"


@pytest.mark.parametrize("school,other,prefix", [("demo-a","demo-b","NSD-2027-"),("demo-b","demo-a","HOR/27/")])
def test_school(client, owner, demo_accounts, school, other, prefix):
    def token(username):
        return bearer(login(client, username, demo_accounts[username]))

    office = token(school+".secretariat")
    director = token(school+".direction")
    outside = token(other+".secretariat")
    assert client.get(BASE+"parents", headers=token(school+".teacher")).status_code == 403
    assert client.get(BASE+"students", headers=token(school+".parent")).status_code == 403
    dates = dict(start="2027-10-01", end="2028-06-30")
    assert client.post(BASE+"school-years", headers=office, json=dates).status_code == 403
    assert client.post(BASE+"school-years", headers=director, json=dates).status_code == 201
    assert client.post(BASE+"school-years", headers=director, json=dates).status_code == 409
    classes = client.get(BASE+"school-classes", headers=office).json()
    future = next(c["id"] for c in classes if not c["is_current"])
    existing = client.get(BASE+"students", headers=office).json()[0]
    parents = BASE+"parents"
    url = BASE+"enrollments"
    foreign = client.get(parents, headers=outside).json()[0]["id"]
    before = len(client.get(parents, headers=office).json())
    child = dict(first_name="Test", last_name="Démo")
    guardian = dict(parent=dict(**child, phone="FICTIF"), relationship="tuteur", primary=True, legal=True)
    record = dict(student=child, guardians=[guardian])
    body = dict(student=record, class_id=future)
    assert client.post(url, headers=director, json=body).status_code == 403
    assert client.post(url, headers=outside, json=body).status_code == 404
    record["guardians"].append(dict(guardian, parent=foreign, primary=False))
    assert client.post(url, headers=office, json=body).status_code == 404
    assert len(client.get(parents, headers=office).json()) == before
    record["guardians"].pop()
    guardian["primary"] = False
    assert client.post(url, headers=office, json=body).status_code == 422
    guardian["primary"] = True
    result = client.post(url, headers=office, json=body)
    assert result.status_code == 201, result.text
    new = result.json()
    assert new["matricule"] == prefix+"0001"
    path = BASE+"students/"+new["id"]
    assert client.get(path, headers=outside).status_code == 404
    guardian["parent"] = new["guardians"][0]["parent"]
    child["first_name"] = "Changement"
    assert client.put(path, headers=office, json=record).json()["first_name"] == "Changement"
    assert client.post(url, headers=office, json=body).status_code == 201
    assert len(client.get(parents, headers=office).json()) == before+1
    parent_url = parents+"/"+guardian["parent"]
    assert client.put(parent_url, headers=outside, json=dict(**child, phone="FICTIF")).status_code == 404
    assert client.put(parent_url, headers=office, json=dict(**child, phone="FICTIF")).status_code == 200
    body["student"] = existing["id"]
    renewed = client.post(url, headers=office, json=body).json()
    assert renewed["matricule"] == existing["matricule"] and len(renewed["history"]) == 2
    assert client.post(url, headers=office, json=body).status_code == 409
    with owner.begin() as db:
        db.execute(text("UPDATE school_classes SET capacity=3 WHERE id=:c"), {"c":future})
    def totals():
        with owner.connect() as db:
            return tuple(db.scalar(text(f"SELECT count(*) FROM {table}"))
                         for table in ("students", "parents", "enrollments"))
    before_refusal = totals()
    assert client.post(url, headers=office, json=dict(student=record,class_id=future)).json()["detail"] == "class_full"
    assert totals() == before_refusal
    # Deux demandes distinctes se présentent pour la dernière place.
    from concurrent.futures import ThreadPoolExecutor
    with owner.begin() as db:
        db.execute(text("UPDATE school_classes SET capacity=4 WHERE id=:c"), {"c":future})
    def reserve(i):
        form = dict(student=dict(record, student=dict(child, first_name=f"Concurrent {i}")), class_id=future)
        return client.post(url, headers=office, json=form).status_code
    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(reserve,[1,2])) == [201,409]
    assert next(c for c in client.get(BASE+"school-classes",headers=office).json() if c["id"]==future)["occupied"] == 4
