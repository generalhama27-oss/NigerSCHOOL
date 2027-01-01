from io import BytesIO

import pytest
from pypdf import PdfReader
from tests.conftest import bearer, login


@pytest.mark.parametrize(
    "school,other,scale", [("demo-a", "demo-b", 20), ("demo-b", "demo-a", 100)]
)
def test_results(client, owner, demo_accounts, school, other, scale):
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
    from sqlalchemy import text as sql_text
    with owner.connect() as db:
        assert db.scalar(sql_text("""SELECT count(*) FROM audit_logs
            WHERE action='results_saved' AND entity_id=:sheet
            AND after_data->>'reason'='Erreur de saisie'"""), {"sheet": sid}) == 1
    assert latest()["version"] == 3
    publish(sid)
    assert latest()["version"] == 4 and float(
        latest()["general_average"]
    ) == pytest.approx(round(scale * 43 / 60, 2))
    summary = next(row for row in call(head, "statistics")["rows"] if row["id"] == group)
    assert summary["cards"] == 1
    assert abs(float(summary["mean_pct"]) - float(latest()["general_average"])*100/scale) < 0.01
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
        for p in board["periods"][1:]:
            publish(
                call(
                    teacher, "results", dict(skill, period=p["id"], day=p["start_date"])
                )["id"]
            )
        mat_url = "classes/" + mat + "/annual"
        row = next(r for r in call(manager, mat_url)["students"] if r["id"] == kid)
        assert row["complete"] and row["rank"] is None
        aid = call(
            head,
            mat_url,
            dict(
                decisions=[
                    dict(
                        student=kid,
                        sources=row["sources"],
                        decision="promote",
                        version=0,
                    )
                ]
            ),
        )["cards"][0]
        text = (
            PdfReader(BytesIO(call(head, "report-cards/" + aid + ".pdf")))
            .pages[0]
            .extract_text()
        )
        assert "Passage" in text and "Rang" not in text and "Moyenne" not in text

    report = "classes/" + group + "/annual"
    call(teacher, report, status=403)
    call(foreign, report, status=404)
    peers = [s["id"] for s in board["students"] if s["id"] != child][:4]
    for p in board["periods"][1:]:
        batch = "classes/" + group + "/publish/" + p["id"]
        marks = [
            dict(student=child, score=8),
            dict(student=peers[0], score=8),
            dict(student=peers[1], score=6),
            dict(student=peers[2], exception="absent"),
            dict(student=peers[3], exception="exempt"),
        ]
        for lesson in [lid, second]:
            result = call(
                teacher,
                "results",
                dict(
                    make(8, 10, 1, "Bilan", lesson),
                    period=p["id"],
                    day=p["start_date"],
                    marks=marks,
                ),
            )
            step(teacher, result["id"], "submit")
            call(head, batch, {}, 409, "POST")
            step(manager, result["id"], "validate")
        call(manager, batch, {}, 403, "POST")
        assert call(head, batch, {}, method="POST") == dict(sheets=2, students=5)
        call(head, batch, {}, 409, "POST")
        cards = {
            r["student_id"]: r
            for r in call(head, "report-cards")
            if r["academic_period_id"] == p["id"] and r["class_id"] == group
        }
        assert [cards[s]["class_rank"] for s in [child, *peers]] == [
            1,
            1,
            3,
            None,
            None,
        ]
        assert cards[peers[2]]["general_average"] is None
        for student, label in zip(peers[2:], ["Absent", "Dispensé"]):
            doc = call(head, "report-cards/" + cards[student]["id"] + ".pdf")
            assert label in PdfReader(BytesIO(doc)).pages[0].extract_text()
    rows = {r["id"]: r for r in call(manager, report)["students"]}
    assert float(rows[child]["total"]) == (15.44 if scale == 20 else 75.84)
    assert not rows[peers[0]]["complete"]
    choice = dict(
        student=child, decision="promote", sources=rows[child]["sources"], version=0
    )
    call(head, report, dict(decisions=[choice, dict(choice, student=peers[0])]), 409)
    assert not any(c["period"] == "Annuel" for c in call(parent, "family/reports"))
    annual = call(head, report, dict(decisions=[choice]))["cards"][0]
    call(head, report, dict(decisions=[choice]), 409)
    doc = call(parent, "family/reports/" + annual + ".pdf")
    assert "Passage" in PdfReader(BytesIO(doc)).pages[0].extract_text()
    call(head, report, dict(decisions=[dict(choice, version=1, decision="repeat")]))
    assert doc == call(parent, "family/reports/" + annual + ".pdf")
    scopes = call(head, "reviewers")
    user = next(
        u for u in scopes["users"] if u["username"] == school + ".cycle_manager"
    )
    access = "reviewers/" + user["id"]
    call(manager, access, dict(cycles=[]), 403, "PUT")
    call(head, access, dict(cycles=[]), method="PUT")
    assert not call(manager, "results")
    assert not call(manager, "students")
    call(manager, report, status=404)
    call(manager, "report-cards/" + annual + ".pdf", status=404)
    call(head, access, dict(cycles=user["cycles"]), method="PUT")
