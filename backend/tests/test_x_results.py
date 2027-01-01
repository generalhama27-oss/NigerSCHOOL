from io import BytesIO

import pytest
from pypdf import PdfReader
from tests.conftest import bearer, login


@pytest.mark.parametrize(
    "school,other,scale", [("demo-a", "demo-b", 20), ("demo-b", "demo-a", 100)]
)
def test_results(client, demo_accounts, school, other, scale):
    def auth(name):
        return bearer(login(client, name, demo_accounts[name]))

    head, teacher, manager, parent = [
        auth(school + "." + role)
        for role in ("direction", "teacher", "cycle_manager", "parent")
    ]
    foreign = auth(other + ".direction")

    def call(h, path, data=None, status=200, method=None):
        res = client.request(
            method or ("POST" if data else "GET"),
            "/api/v1/" + path,
            headers=h,
            json=data,
        )
        assert res.status_code == status, (path, res.status_code, res.content[:130])
        return res.json() if "json" in res.headers["content-type"] else res.content

    info = call(head, "teaching")
    tid = next(p["id"] for p in info["people"] if p["username"] == school + ".teacher")
    child = call(parent, "family")[0]["child_id"]
    group = next(r["class_id"] for r in call(head, "students") if r["id"] == child)

    def assign(group, code, weight):
        subject = call(head, "teaching/subjects", dict(name=code, code=code))["id"]
        return call(
            head,
            "teaching/lessons",
            dict(
                teacher=tid, subject=subject, group=group, coefficient=weight, hours=3
            ),
        )["id"]

    lid = assign(group, "Mathématiques", 2)
    board = call(teacher, "results/" + lid)
    period = board["periods"][0]

    def make(score, maximum, weight, title, lesson=lid):
        return dict(
            lesson=lesson,
            period=period["id"],
            day=period["start_date"],
            title=title,
            maximum=maximum,
            coefficient=weight,
            marks=[dict(student=child, score=score, note="Bon travail")],
        )

    def step(h, sid, action, status=200):
        return call(
            h,
            "results/" + sid + "/step",
            dict(action=action, feedback="Vérifier" if action == "return" else None),
            status,
        )

    def publish(sid):
        step(teacher, sid, "submit")
        step(manager, sid, "validate")
        step(head, sid, "publish")

    call(parent, "results", status=403)
    call(foreign, "results/" + lid, status=404)
    invalid = make(8, 10, 1, "Erreur")
    invalid["marks"].append(
        dict(
            student=next(s["id"] for s in board["students"] if s["id"] != child),
            score=11,
        )
    )
    call(teacher, "results", invalid, 422)
    assert not call(teacher, "results/" + lid)["sheets"]
    sid = call(teacher, "results", make(8, 10, 1, "Contrôle 1"))["id"]
    subject = next(
        r["id"]
        for r in call(head, "teaching")["subjects"]
        if r["name"] == "Mathématiques"
    )
    call(
        head,
        "teaching/lessons",
        dict(teacher=tid, group=group, subject=subject, coefficient=9, hours=2),
        409,
    )
    step(head, sid, "publish", 409)
    step(teacher, sid, "submit")
    step(teacher, sid, "validate", 403)
    step(manager, sid, "return")
    step(teacher, sid, "submit")
    step(manager, sid, "validate")
    assert not call(parent, "family/reports")
    step(head, sid, "publish")
    first = call(parent, "family/reports")[0]
    url = "family/reports/" + first["id"] + ".pdf"
    original = call(parent, url)
    call(auth(school + ".parent2"), url, status=404)
    call(foreign, "report-cards/" + first["id"] + ".pdf", status=404)
    publish(call(teacher, "results", make(12, 20, 3, "Contrôle 2"))["id"])
    second = assign(group, "Sciences", 1)
    publish(call(teacher, "results", make(10, 10, 1, "Observation", second))["id"])

    def latest():
        return max(
            (r for r in call(head, "report-cards") if r["student_id"] == child),
            key=lambda r: r["version"],
        )

    assert float(latest()["general_average"]) == round(scale * 23 / 30, 2)
    correction = dict(marks=[dict(student=child, score=5)])
    call(teacher, "results/" + sid, correction, 422, "PUT")
    call(
        teacher,
        "results/" + sid,
        dict(correction, reason="Erreur de saisie"),
        method="PUT",
    )
    assert latest()["version"] == 3
    publish(sid)
    assert latest()["version"] == 4 and float(
        latest()["general_average"]
    ) == pytest.approx(round(scale * 43 / 60, 2))
    assert call(parent, url) == original
    assert "Moyenne générale" in PdfReader(BytesIO(original)).pages[0].extract_text()
    if school == "demo-a":
        mat = next(c["id"] for c in info["classes"] if c["name"].startswith("PS "))
        ml = assign(mat, "Langage", 1)
        kid = call(teacher, "results/" + ml)["students"][0]["id"]
        call(teacher, "results", make(5, 10, 1, "Test", ml), 422)
        skill = dict(
            lesson=ml,
            title="Décrire une image",
            domain="Expression orale",
            day=period["start_date"],
            period=period["id"],
            marks=[dict(student=kid, level="in_progress", note="Continue ainsi")],
        )
        publish(call(teacher, "results", skill)["id"])
        card = next(r for r in call(head, "report-cards") if r["student_id"] == kid)
        assert card["general_average"] is None
        text = (
            PdfReader(BytesIO(call(head, "report-cards/" + card["id"] + ".pdf")))
            .pages[0]
            .extract_text()
        )
        assert "En cours" in text and "Continue ainsi" in text and "Moyenne" not in text
