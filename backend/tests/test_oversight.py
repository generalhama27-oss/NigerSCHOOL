import csv
from io import BytesIO, StringIO

import pytest
from openpyxl import load_workbook
from tests.conftest import bearer, login


@pytest.mark.parametrize("school,other,classes,pupils", [
    ("demo-a", "demo-b", 20, 500), ("demo-b", "demo-a", 4, 80)])
def test_oversight(client, demo_accounts, school, other, classes, pupils):
    def auth(name):
        return bearer(login(client, name, demo_accounts[name]))

    head, officer, teacher, parent, office = [auth(school+"."+role) for role in
        ("direction", "supervisor", "teacher", "parent", "secretariat")]
    foreign = auth(other+".direction")

    def api(who, route, body=None, code=200, method=None):
        res = client.request(method or ("GET" if body is None else "POST"), "/api/v1/"+route,
                             headers=who, json=body)
        assert res.status_code == code, (route, res.status_code, res.content[:120])
        return res.json() if "json" in res.headers["content-type"] else res.content

    def configure(who, enabled):
        data = api(who, "configuration")
        data.pop("code")
        modules = set(data["modules"]) | {"finance", "discipline"}
        if not enabled:
            modules.remove("discipline")
        api(who, "configuration", dict(data, modules=sorted(modules)), method="PUT")

    configure(head, False)
    api(head, "discipline", code=403)
    configure(head, True)
    configure(foreign, True)
    for who in [teacher, parent, office]:
        api(who, "discipline", code=403)
    student = api(officer, "discipline")["students"][0]["id"]
    body = dict(student=student, category="Conflit", description="Note confidentielle", day="2026-10-05")
    api(foreign, "discipline", body, 404)
    api(officer, "discipline", dict(body, day="2099-01-01"), 422)
    key = api(officer, "discipline", body, 201)["id"]
    close = "discipline/"+key+"/close"
    action = dict(action="Médiation réalisée")
    api(foreign, close, action, 404)
    api(head, close, action)
    api(officer, close, action, 409)
    assert api(head, "discipline")["rows"][0]["action_taken"] == action["action"]
    assert all(row["id"] != key for row in api(foreign, "discipline")["rows"])
    api(parent, "statistics?export=xlsx", code=403)
    assert api(office, "statistics")["money"] is None
    summary = api(head, "statistics")
    assert len(summary["rows"]) == classes and summary["money"] is not None
    assert sum(row["pupils"] for row in summary["rows"]) >= pupils
    api(foreign, "statistics?year="+summary["year"], code=404)
    data = api(head, "statistics?export=csv").decode("utf-8-sig")
    assert "confidentielle" not in data
    values = list(csv.reader(StringIO(data), delimiter=";"))
    book = load_workbook(BytesIO(api(head, "statistics?export=xlsx")))
    assert book.active.max_row == classes+4
    assert list(next(book.active.values)) == values[0]
    assert sum(book.active.cell(i, 5).value for i in range(2, classes+2)) == sum(
        int(row[4]) for row in values[1:classes+1])
