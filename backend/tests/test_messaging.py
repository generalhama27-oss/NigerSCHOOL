import base64
from io import BytesIO
import pytest
from PIL import Image
from tests.conftest import bearer, login


@pytest.mark.parametrize("school,other", [("demo-a", "demo-b"), ("demo-b", "demo-a")])
def test_communications(client, demo_accounts, school, other, monkeypatch):
    from app.api.v1 import communications
    from datetime import date

    monkeypatch.setattr(communications, "today", lambda: date(2027, 1, 1))

    def auth(name):
        return bearer(login(client, name, demo_accounts[name]))

    def api(user, path, body=None, status=200, method=None):
        r = client.request(
            method or ("GET" if body is None else "POST"),
            "/api/v1/" + path,
            headers=user,
            json=body,
        )
        assert r.status_code == status, (path, r.status_code, r.content[:150])
        return r.json() if "json" in r.headers["content-type"] else r.content

    head, teacher, parent = [
        auth(school + "." + role) for role in ("direction", "teacher", "parent")
    ]
    outsider = auth(other + ".parent")
    cfg = api(head, "configuration")
    cfg.pop("code")
    cfg["modules"] = sorted(
        set(cfg["modules"]) | {"messages", "documents", "assignments"}
    )
    api(head, "configuration", cfg, method="PUT")
    child = api(parent, "family")[0]["child_id"]
    group = next(s["class_id"] for s in api(head, "students") if s["id"] == child)
    board = "communications"
    inbox = "family/" + board
    post = dict(group=group, kind="notice", title="Réunion", body="Samedi")
    api(teacher, board, post, 404)
    api(parent, board, post, 403)
    info = api(head, "teaching")
    tid = next(p["id"] for p in info["people"] if p["username"] == school + ".teacher")
    subject = api(head, "teaching/subjects", dict(name="Lecture", code="LECT"))["id"]
    lesson = api(
        head,
        "teaching/lessons",
        dict(group=group, teacher=tid, subject=subject, coefficient=1, hours=2),
    )["id"]
    data = api(teacher, board)
    due = next(g["end_date"] for g in data["groups"] if g["id"] == group)
    guardian = next(p["guardian"] for p in data["contacts"] if p["child"] == child)
    api(
        teacher,
        board,
        dict(post, kind="homework", due="2026-12-31", lesson=lesson),
        422,
    )
    task = api(teacher, board, dict(post, kind="homework", due=due, lesson=lesson))[
        "id"
    ]
    assert api(head, board, post)["students"] > 1
    direct = dict(post, kind="message", child=child, guardian=guardian)
    api(teacher, board, dict(direct, guardian=child), 404)
    msg = api(teacher, board, direct)["id"]
    buf = BytesIO()
    Image.new("RGB", (10, 10), "blue").save(buf, "PNG")
    file = dict(name="plan.png", data=base64.b64encode(buf.getvalue()).decode())
    api(head, board, dict(post, kind="document", file=dict(file, data="bad")), 422)
    doc = api(head, board, dict(post, kind="document", file=file))["id"]
    rows = api(parent, inbox)
    assert {"notice", "homework", "document", "message"} <= {r["kind"] for r in rows}
    assert not any(r["id"] in (task, msg, doc) for r in api(outsider, inbox))
    for who in (outsider, parent):
        status = 404 if who == outsider else 200
        api(who, f"{inbox}/{task}/{child}", {}, status)
        api(who, f"{inbox}/{msg}/{child}", {"reply": "Merci"}, status)
        body = api(who, f"{inbox}/{doc}/file", status=status)
        if status == 200:
            assert body.startswith(b"\x89PNG")
    api(head, f"{board}/{msg}/reply", {"reply": "test"}, 404)
    api(teacher, f"{board}/{msg}/reply", {"reply": "Bien reçu"})
    assert len(next(x for x in api(parent, inbox) if x["id"] == msg)["replies"]) == 2
    assert (
        sum(
            bool(x["completed_at"])
            for x in api(teacher, board)["rows"]
            if x["id"] == task
        )
        == 1
    )

    sibling_family = auth(school + ".parent2")
    assert all(x["id"] != msg for x in api(sibling_family, inbox))
    api(sibling_family, f"{inbox}/{msg}/{child}", {"reply": "Interdit"}, 404)
    api(sibling_family, f"{inbox}/{task}/{child}", {}, 404)
    cfg = api(head, "configuration")
    cfg.pop("code")
    cfg["modules"].remove("documents")
    api(head, "configuration", cfg, method="PUT")
    api(parent, f"{inbox}/{doc}/file", status=404)
    api(head, board, dict(post, kind="document", file=file), 403)
    assert all(row["id"] != doc for row in api(parent, inbox))

    api(head, "teaching/lessons/" + lesson, method="DELETE")
    assert not api(teacher, board)["rows"]
    api(teacher, f"{board}/{msg}/reply", {"reply": "Accès retiré"}, 404)
