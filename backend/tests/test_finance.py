from uuid import uuid4
import pytest
from tests.conftest import bearer, login


@pytest.mark.parametrize("school,other", [("demo-a","demo-b"), ("demo-b","demo-a")])
def test_cash(client, demo_accounts, school, other):
    def auth(name):
        return bearer(login(client, name, demo_accounts[name]))

    cashier = auth(school+".accountant")
    head = auth(school+".direction")
    foreign = auth(other+".direction")
    base = "/api/v1/finance"
    for headers in (head, foreign):
        url = "/api/v1/configuration"
        config = client.get(url, headers=headers).json()
        config.pop("code")
        if "finance" not in config["modules"]:
            assert client.get(base,headers=headers).status_code == 403
            config["modules"].append("finance")
            assert client.put(url,headers=headers,json=config).status_code == 200
        assert "finance" in client.get("/api/v1/portal",headers=headers).json()["permissions"]

    def post(path, body, status=200, user=cashier):
        res = client.post(base+path, headers=user, json=body)
        assert res.status_code == status, res.text
        return res.json()

    def ledger(user=head):
        return client.get(base, headers=user).json()

    assert client.get(base, headers=auth(school+".teacher")).status_code == 403
    student = next(s["id"] for s in client.get("/api/v1/students",headers=cashier).json() if s["status"]=="active")
    bill = dict(student=student, label="Scolarité", amount=25000, token=str(uuid4()))
    post("/invoices",bill,404,foreign)
    invoice = post("/invoices",bill)["id"]
    post("/invoices",bill,409)
    path = "/invoices/"+invoice+"/cash"
    cash = dict(amount=10000,token=str(uuid4()))
    post(path,cash,404,foreign)
    post(path,dict(cash,amount=0.5),422)
    receipt = post(path,cash)["id"]
    post(path,cash,409)
    assert ledger()[0]["balance"] == 15000
    assert all(i["id"] != invoice for i in ledger(foreign))
    post(path,dict(amount=15001,token=str(uuid4())),409)
    post(path,dict(amount=15000,token=str(uuid4())))
    assert ledger()[0]["balance"] == 0
    reverse = "/receipts/"+receipt+"/reverse"
    body = dict(reason="Erreur de caisse")
    post(reverse,body,403)
    post(reverse,body,404,foreign)
    post(reverse,dict(reason="  "),422,head)
    post(reverse,body,200,head)
    post(reverse,body,409,head)
    row = ledger()[0]
    assert row["balance"] == 10000
    money = client.get("/api/v1/statistics", headers=head).json()["money"]
    assert [int(money[k]) for k in ("billed","paid","balance")] == [25000,15000,10000]
    assert row["receipts"][0]["reason"] == body["reason"]

    parent = auth(school+".parent")
    child = client.get("/api/v1/family",headers=parent).json()[0]["child_id"]
    group = next(s["class_id"] for s in client.get("/api/v1/students",headers=head).json() if s["id"]==child)
    groups = client.get(base+"/rates",headers=head).json()["groups"]
    g = next(x for x in groups if x["id"]==group)
    rate = dict(level=g["level_id"],label="Tranche",amount=30000,due=g["start_date"])
    post("/rates",rate,403)
    post("/rates",rate,404,foreign)
    fee = post("/rates",rate,200,head)["id"]
    post("/rates",rate,409,head)
    spare = post("/rates",dict(rate,due=g["end_date"]),200,head)["id"]
    post("/rates/"+spare+"/withdraw",{},200,head)
    batch = "/batch/"+group+"/"+fee
    post(batch,{},404,foreign)
    assert post(batch,{})["created"] > 1
    assert post(batch,{})["created"] == 0
    post("/rates/"+fee+"/withdraw",{},409,head)
    family = "/api/v1/family/billing"
    bills = client.get(family,headers=parent).json()
    mine = next(b for b in bills if b["child_id"]==child and b["label"]=="Tranche")
    key = mine["id"]
    other_id = next(b["id"] for b in ledger() if b["id"] not in {x["id"] for x in bills})
    assert client.get(family+"/"+other_id+".pdf",headers=parent).status_code==404
    assert client.get(base+"/documents/"+key+".pdf",headers=foreign).status_code==404
    rid = post("/invoices/"+key+"/cash",dict(amount=8000,token=str(uuid4())))["id"]
    mobile = client.get("/api/v1/family/snapshot",headers=parent).json()
    assert next(b for b in mobile["bills"] if b["id"]==key)["receipts"][0]["id"]==rid
    assert next(b for b in client.get(family,headers=parent).json() if b["id"]==key)["balance"]==22000
    from io import BytesIO
    from pypdf import PdfReader
    for suffix,amount in [("", "22 000 XOF"),("?receipt="+rid,"8 000 XOF")]:
        for url,headers in [(family,parent),(base+"/documents",cashier)]:
            doc = client.get(url+"/"+key+".pdf"+suffix,headers=headers)
            assert doc.status_code==200,doc.text[:100]
            page = PdfReader(BytesIO(doc.content)).pages[0]
            brand = client.get("/api/v1/portal", headers=head).json()
            assert amount in page.extract_text() and brand["motto"] in page.extract_text()
            assert len(page.images) == (1 if brand["white_label"] else 2)
    post("/receipts/"+rid+"/reverse",body,200,head)
    assert client.get(family+"/"+key+".pdf?receipt="+rid,headers=parent).status_code==404
    from datetime import datetime
    from zoneinfo import ZoneInfo
    day = datetime.now(ZoneInfo("Africa/Niamey")).date().isoformat()
    url = base+"/cashbook/"+day
    assert client.get(url,headers=head).json()["expected"]==15000
    post("/counts",dict(day=day,counted=14900),422)
    assert post("/counts",dict(day=day,counted=14900,note="À vérifier"))["gap"]==-100
    assert client.get(url,headers=head).json()["history"][0]["data"]["counted"]==14900
