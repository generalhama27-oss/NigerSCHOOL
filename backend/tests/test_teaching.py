import pytest
from tests.conftest import login, bearer


@pytest.mark.parametrize("school,other", [("demo-a", "demo-b"), ("demo-b", "demo-a")])
def test_teaching(client, demo_accounts, school, other):
    def session(name):
        return bearer(login(client, name, demo_accounts[name]))

    head, teacher, monitor, parent = [
        session(school + "." + r)
        for r in ("direction", "teacher", "supervisor", "parent")
    ]
    foreign = session(other + ".direction")

    def call(user, path="", data=None, status=200, method=None):
        r = client.request(
            method or ("POST" if data else "GET"),
            "/api/v1/teaching" + path,
            headers=user,
            json=data,
        )
        assert r.status_code == status, (path, r.text[:150])
        return r.json()

    call(parent, status=403)
    info = call(head)
    assert "people" not in call(teacher)
    a, b = [g["id"] for g in info["classes"][:2]]
    one = next(p["id"] for p in info["people"] if p["username"] == school + ".teacher")
    person = dict(kind="teacher", number="TEST-4", name="Aïcha Test", title="Sciences")
    call(teacher, "/people", person, 403)
    two = call(head, "/people", person)["id"]
    call(head, "/people", dict(person, id=two, title="Chimie"))
    call(head, "/people", dict(person, kind="staff", number="ADM-4"))
    subject = call(head, "/subjects", dict(code="T4", name="Sciences"))["id"]

    def lesson(t, c):
        return dict(teacher=t, group=c, subject=subject, coefficient=2, hours=4)

    call(foreign, "/lessons", lesson(one, a), 404)
    x, y, z, w = [
        call(head, "/lessons", lesson(t, c))["id"]
        for t, c in [(one, a), (one, b), (two, a), (two, b)]
    ]

    def slot(l, r):
        return dict(lesson=l, day=4, start="08:00", finish="09:00", room=r)

    sid = call(head, "/slots", slot(x, "A"))["id"]
    for l, r in [(y, "B"), (z, "B"), (w, "a")]:
        assert call(head, "/slots", slot(l, r), 409)["detail"] == "overlap"
    other_slot = call(head, "/slots", slot(w, "B"))["id"]
    assert len(call(teacher)["slots"]) == 1
    call(head, "/lessons/" + x, status=409, method="DELETE")
    call(head, "/slots/" + other_slot, method="DELETE")
    call(head, "/lessons/" + y, method="DELETE")
    assert len(call(teacher)["classes"]) == 1
    date = "2026-10-01"
    url = f"/roll?day={date}&group={a}"
    call(teacher, url, status=403)
    url += "&slot=" + sid
    call(foreign, url, status=404)
    roster = call(teacher, url)
    marks = [
        dict(id=r["id"], status=s)
        for r, s in zip(roster, ["present", "absent", "late"])
    ]
    body = dict(group=a, day=date, slot=sid, marks=marks)
    call(teacher, "/roll", body, 422)
    assert not any(r["status"] for r in call(head, url))
    marks[2]["minutes"] = 15
    call(teacher, "/roll", body)
    assert call(monitor, url)[2]["minutes"] == 15
    snapshot = client.get("/api/v1/statistics", headers=head).json()
    summary = next(row for row in snapshot["rows"] if row["id"] == a)
    assert (summary["calls"], summary["late"], summary["absent"]) == (3, 1, 1)
    assert float(summary["attendance"]) == 66.67
    marks[1].update(status="excused", reason="Maladie")
    call(teacher, "/roll", body, 403)
    call(monitor, "/roll", body)
    assert call(teacher, url)[1]["decision"] == "accepted"
    call(monitor, "/roll", dict(body, slot=None))
    call(head, "/slots/" + sid, method="DELETE")
    call(teacher, url, status=404)
    call(head, "/slots", slot(x, "A"))
    history = "/history?group=" + a
    call(teacher, history, status=403)
    call(foreign, history, status=404)
    stats = call(monitor, history)
    assert len(stats) == 6 and sum(r["minutes"] for r in stats) == 30
