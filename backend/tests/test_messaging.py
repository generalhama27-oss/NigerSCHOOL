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
    mobile=api(parent,"family/snapshot")
    assert next(r for r in mobile["posts"] if r["id"]==doc)["filename"]=="plan.png"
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
    exam = api(teacher, board, dict(post, kind="test", lesson=lesson, due=due))["id"]
    event = next(r for r in api(parent, inbox) if r["id"] == exam)
    assert (
        event["kind"] == "test"
        and event["subject"] == "Lecture"
        and not event["read_at"]
    )
    api(parent, f"{inbox}/{exam}/{child}", {}, 404)
    read = f"{inbox}/{exam}/{child}/read"
    api(outsider, read, {}, 404)
    api(sibling_family, read, {}, 404)
    api(parent, read, {})
    assert next(
        r
        for r in api(teacher, board)["rows"]
        if r["id"] == exam and r["child_id"] == child
    )["family_read"]
    api(teacher, board + "/" + msg + "/read", {})
    assert next(r for r in api(parent, inbox) if r["id"] == msg)["staff_read"]
    api(teacher, board, dict(post, audience="cycle"), 403)
    cycle = api(head, board, dict(post, audience="cycle", title="Cycle"))
    whole = api(head, board, dict(post, audience="school", title="École"))
    assert whole["classes"] == len(api(head, board)["groups"])
    assert 0 < cycle["classes"] <= whole["classes"]
    if school == "demo-a":
        assert cycle["classes"] < whole["classes"]
    assert any(r["title"] == "École" for r in api(parent, inbox))
    assert all(
        r["title"] != "École" or r["school_id"] != event["school_id"]
        for r in api(outsider, inbox)
    )
    office = auth(school + ".secretariat")
    req = "family/papers"
    ask = dict(description="Certificat de scolarité")
    api(outsider, req + "/" + child, ask, 404)
    from app.push import dispatch
    from uuid import uuid4, UUID
    token = str(uuid4())
    api(parent, "family/device", dict(token=token))
    school_id = UUID(api(parent, "family")[0]["school_id"])
    sent = []
    def send(value):
        sent.append(value)
        return True
    assert dispatch(school_id, send) == 0 and not sent
    action = dict(id=str(uuid4()), path=req + "/" + child, body=ask)
    api(outsider, "family/outbox", action, 410)
    api(parent, "family/outbox", action)
    api(parent, "family/outbox", action)
    api(parent, "family/outbox", dict(action, body=dict(description="Autre")), 409)
    matching = [x for x in api(parent, req)["rows"] if x["description"] == ask["description"]]
    assert len(matching) == 1
    rid = matching[0]["id"]
    assert dispatch(school_id, send) == 0
    assert dispatch(school_id, send) == 0 and sent == [token]
    api(teacher, "papers", status=403)
    foreign = auth(other + ".direction")
    foreign_cfg = api(foreign, "configuration")
    if "documents" not in foreign_cfg["modules"]:
        foreign_cfg.pop("code")
        foreign_cfg["modules"].append("documents")
        api(foreign, "configuration", foreign_cfg, method="PUT")
    api(foreign, "papers/" + rid, dict(status="processing"), 404)
    assert any(r["id"] == rid for r in api(office, "papers"))
    api(office, "papers/" + rid, dict(status="processing"))
    api(office, "papers/" + rid, dict(status="ready"), 422)
    api(head, "papers/" + rid, dict(status="ready", file=file))
    assert any(r["id"]==rid and r["status"]=="ready" for r in api(parent,"family/snapshot")["papers"])
    assert not any(r["id"]==rid for r in api(sibling_family,"family/snapshot")["papers"])
    api(office, "papers/" + rid, dict(status="refused", note="test"), 409)
    for who in (outsider, sibling_family):
        api(who, req + "/" + rid + "/file", status=404)
    assert api(parent, req + "/" + rid + "/file").startswith(b"\x89PNG")
    api(parent, req + "/" + rid + "/read", {})
    assert next(r for r in api(parent, req)["rows"] if r["id"] == rid)["seen"]
    second = api(parent, req + "/" + child, ask)["id"]
    api(office, "papers/" + second, dict(status="refused"), 422)
    api(
        office, "papers/" + second, dict(status="refused", note="Justificatif manquant")
    )
    assert all(x["id"] != msg for x in api(sibling_family, inbox))
    api(sibling_family, f"{inbox}/{msg}/{child}", {"reply": "Interdit"}, 404)
    api(sibling_family, f"{inbox}/{task}/{child}", {}, 404)
    cfg = api(head, "configuration")
    cfg.pop("code")
    cfg["modules"].remove("documents")
    api(head, "configuration", cfg, method="PUT")
    api(parent, f"{inbox}/{doc}/file", status=404)
    api(parent, req + "/" + rid + "/file", status=404)
    api(head, board, dict(post, kind="document", file=file), 403)
    assert all(row["id"] != doc for row in api(parent, inbox))

    api(head, "teaching/lessons/" + lesson, method="DELETE")
    assert not api(teacher, board)["rows"]
    api(teacher, f"{board}/{msg}/reply", {"reply": "Accès retiré"}, 404)
