from base64 import b64encode
import pytest
from tests.conftest import login, bearer


@pytest.mark.parametrize("school,other", [("demo-a", "demo-b"), ("demo-b", "demo-a")])
def test_followup(client, demo_accounts, school, other):
    def session(user):
        return bearer(login(client, user, demo_accounts[user]))

    head, monitor, parent, teacher = [
        session(school + "." + r)
        for r in ("direction", "supervisor", "parent", "teacher")
    ]
    foreign = session(other + ".direction")

    def call(user, path, body=None, status=200, method=None):
        r = client.request(
            method or ("POST" if body is not None else "GET"),
            "/api/v1/" + path,
            headers=user,
            json=body,
        )
        assert r.status_code == status, (path, r.status_code, r.text[:100])
        return r.json() if "json" in r.headers["content-type"] else r.content

    info = call(head, "teaching")
    staff = next(p for p in info["people"] if p["username"] == school + ".supervisor")
    path = "teaching/people/" + staff["id"] + "/status"
    for state in ("inactive", "archived", "active"):
        call(head, path, dict(kind="staff", status=state), method="PUT")
        if state != "active":
            call(monitor, "teaching", status=401)
    monitor = session(school + ".supervisor")
    child = call(parent, "family")[0]["child_id"]
    group = next(
        s["class_id"]
        for s in call(head, "students")
        if s["id"] == child and s["year"] == "2026-2027"
    )
    pdf = call(head, "students/" + child + "/sheet.pdf")
    file = dict(name="preuve.pdf", data=b64encode(pdf).decode())
    me = next(p for p in info["people"] if p["username"] == school + ".direction")
    call(
        head,
        "teaching/people/" + me["id"] + "/status",
        dict(kind="staff", status="inactive"),
        409,
        "PUT",
    )
    docs = "teaching/documents/staff/" + staff["id"]
    call(monitor, docs, status=403)
    call(head, docs, dict(file, data="YWJj"), 422)
    doc = docs + "/" + call(head, docs, file)["id"]
    assert call(head, doc) == pdf
    call(foreign, doc, status=404)
    call(head, doc, method="DELETE")
    call(head, doc, status=404)
    day = "2026-10-02"
    body = dict(day=day, group=group, marks=[dict(id=child, status="late", minutes=12)])
    call(monitor, "teaching/roll", body)
    rid = next(
        r["record_id"]
        for r in call(monitor, f"teaching/roll?group={group}&day={day}")
        if r["id"] == child
    )
    docs = "teaching/documents/attendance/" + rid
    doc = docs + "/" + call(monitor, docs, file)["id"]
    assert call(head, doc) == pdf
    call(teacher, doc, status=403)
    call(foreign, doc, status=404)
    call(parent, doc, status=403)

    def alert():
        return next(
            a
            for a in call(parent, "family/alerts")
            if a["day"] == day and a["child_id"] == child
        )

    n = alert()
    assert n["minutes"] == 12 and not n["read_at"]
    read = "family/alerts/" + n["id"] + "/read"
    call(session(other + ".parent"), read, {}, 404)
    call(parent, read, {})
    call(monitor, "teaching/roll", body)
    assert alert()["read_at"]
    body["marks"] = [dict(id=child, status="excused", reason="Justifié")]
    call(monitor, "teaching/roll", body)
    assert alert()["state"] == "excused" and not alert()["read_at"]
    if len(info["years"]) == 1:
        call(head, "school-years", dict(start="2027-10-01", end="2028-06-30"), 201)
        info = call(head, "teaching")
    term = next(y["id"] for y in info["years"] if not y["is_current"])
    param = "?term=" + term
    future = call(head, "teaching" + param)
    call(foreign, "teaching" + param, status=404)
    call(teacher, "teaching" + param, status=403)
    call(monitor, "teaching" + param, status=404)
    one = next(p["id"] for p in info["people"] if p["username"] == school + ".teacher")
    subject = call(head, "teaching/subjects", dict(code="NEXT", name="Atelier"))["id"]
    lesson = call(
        head,
        "teaching/lessons" + param,
        dict(
            teacher=one,
            group=future["classes"][0]["id"],
            subject=subject,
            coefficient=1,
            hours=1,
        ),
    )
    slot = dict(lesson=lesson["id"], room="01", day=2, start="10:00", finish="11:00")
    call(head, "teaching/slots", slot, 404)
    saved = call(head, "teaching/slots" + param, slot)
    call(head, "teaching/slots" + param, slot, 409)
    assert saved["id"] in {r["id"] for r in call(head, "teaching" + param)["slots"]}
    assert saved["id"] not in {r["id"] for r in call(head, "teaching")["slots"]}
    call(
        head,
        "teaching/people/" + one + "/status",
        dict(kind="teacher", status="inactive"),
        409,
        "PUT",
    )
