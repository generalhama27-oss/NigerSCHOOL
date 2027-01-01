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
    assert row["receipts"][0]["reason"] == body["reason"]
