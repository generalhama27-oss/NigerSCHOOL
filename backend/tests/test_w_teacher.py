from datetime import date
from uuid import uuid4
import pytest
from tests.conftest import bearer, login


@pytest.mark.parametrize("campus,other", [("demo-a","demo-b"),("demo-b","demo-a")])
def test_offline_teacher(client, demo_accounts, monkeypatch, campus, other):
    from app.api.v1 import communications
    monkeypatch.setattr(communications,"today",lambda: date(2027,1,1))

    def headers(name):
        return bearer(login(client,name,demo_accounts[name]))

    head = headers(campus+".direction")
    teacher = headers(campus+".teacher")
    foreign = headers(other+".teacher")

    def api(path, body=None, user=teacher, status=200, method=None):
        r = client.request(method or ("POST" if body else "GET"),"/api/v1/"+path,
                           json=body,headers=user)
        assert r.status_code == status, (path,r.text[:150])
        return r.json()

    api("teacher/snapshot",user=head,status=403)
    config = api("configuration",user=head)
    if "assignments" not in config["modules"]:
        config.pop("code")
        config["modules"].append("assignments")
        api("configuration",config,head,method="PUT")
    data = api("teaching",user=head)
    person = next(p for p in data["people"] if p["username"]==campus+".teacher")
    group = next(c for c in data["classes"] if c["name"]=="4e A")["id"]
    subject = api("teaching/subjects",dict(code="OFF",name="Atelier"),head)["id"]
    lesson = api("teaching/lessons",dict(teacher=person["id"],group=group,subject=subject,
                                        coefficient=1,hours=2),head)["id"]
    slot = api("teaching/slots",dict(lesson=lesson,day=5,start="15:00",finish="16:00",room="OFF"),head)["id"]
    sheet = next(c for c in api("teacher/snapshot")["lessons"] if c["id"]==lesson)
    assert not any(c["id"]==lesson for c in api("teacher/snapshot",user=foreign)["lessons"])
    pupil = sheet["pupils"][0]["id"]
    roll = dict(kind="roll",slot=slot,day="2026-10-02",marks=[dict(id=pupil,status="late",minutes=10)])
    grade = dict(kind="grades",lesson=lesson,period=sheet["periods"][0]["id"],day="2026-10-02",
                 title="Test hors ligne",coefficient=1,maximum=sheet["scale"],marks=[dict(student=pupil,score=12)])
    homework = dict(kind="homework",title="Lecture",body="Lire la page 3",due="2027-01-15")
    for payload in (roll,grade,homework):
        action = dict(id=str(uuid4()),lesson=lesson,payload=payload)
        api("teacher/outbox",action,foreign,404)
        assert api("teacher/outbox",action)["status"]=="saved"
        assert api("teacher/outbox",action)["status"]=="duplicate"
    api("teacher/outbox",dict(action,payload=dict(homework,title="Autre")),status=409)
    api("teacher/outbox",dict(action,id=str(uuid4()),payload=roll),status=409)
    assert len(api("results/"+lesson)["sheets"])==1
    assert any(m["minutes"]==10 for m in api(f"teaching/roll?group={group}&day=2026-10-02&slot={slot}"))
    updated = next(c for c in api("teacher/snapshot")["lessons"] if c["id"]==lesson)
    assert updated["slots"][0]["finish"].startswith("16:00")
    history = {row["kind"]:row for row in updated["history"]}
    assert history["roll"]["late"] == 1
    assert history["grades"]["stage"] == "draft"
    assert history["homework"]["day"] == homework["due"]
