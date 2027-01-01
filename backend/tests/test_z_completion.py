from base64 import b64encode
from io import BytesIO

from openpyxl import load_workbook
from PIL import Image

from tests.conftest import bearer, login


def test_records(client, demo_accounts):
    def token(n):
        return bearer(login(client, n, demo_accounts[n]))

    def call(user, path, body=None, status=None, method=None):
        r = client.request(
            method or ("POST" if body is not None else "GET"),
            "/api/v1/" + path,
            headers=user,
            json=body,
        )
        assert r.status_code == status if status else r.is_success, (
            path,
            r.status_code,
            r.text[:150],
        )
        if not status:
            return r.json() if "json" in r.headers["content-type"] else r.content

    def upload(book):
        data = BytesIO()
        book.save(data)
        return {"data": b64encode(data.getvalue()).decode()}

    parent = token("demo-a.parent")
    snap = "family/snapshot"
    original = call(parent, snap)
    assert original["synced"] and original["schema"] == 1
    assert original["account"] != call(token("demo-b.parent"), snap)["account"]
    call(token("demo-a.direction"), snap, status=403)
    assert len({r["school_id"] for r in call(parent, "family")}) == 1
    schools = []
    for school in ("demo-a", "demo-b"):
        office = token(school + ".secretariat")
        head = token(school + ".direction")
        classes = call(office, "school-classes")
        if all(c["is_current"] for c in classes):
            call(head, "school-years", dict(start="2027-10-01", end="2028-06-30"))
            classes = call(office, "school-classes")
        future = next(
            c
            for c in classes
            if not c["is_current"]
            and (not c["capacity"] or c["occupied"] < c["capacity"])
        )
        a, b = [
            c["id"]
            for c in classes
            if c["is_current"] and (not c["capacity"] or c["occupied"] < c["capacity"])
        ][:2]
        url = "school-classes/" + a + "/"
        book = load_workbook(BytesIO(call(office, url + "template.xlsx")))
        book.active.append(
            ["", "Aïssa", "Essai", "2014-10-10", "Ali", "Essai", "00011122", "Père"]
        )
        book.active.append(["", "Invalide"])
        before = len(call(office, "students"))
        call(office, url + "import", upload(book), 422)
        assert len(call(office, "students")) == before
        book.active.delete_rows(3)
        book.active["B2"] = "=1+1"
        call(office, url + "import", upload(book), 422)
        book.active["B2"] = "Aïssa"
        data = upload(book)
        assert call(office, url + "import", data)["count"] == 1
        call(office, url + "import", data, 409)
        child = next(
            r
            for r in call(office, "students")
            if r["first_name"] == "Aïssa" and r["last_name"] == "Essai"
        )
        exported = load_workbook(BytesIO(call(head, url + "export.xlsx")))
        assert any(
            r[0] == child["matricule"] and r[6] == "00011122"
            for r in exported.active.values
        )
        assert call(head, url + "list.pdf").startswith(b"%PDF")
        path = "students/" + child["id"]
        pid = call(office, path)["guardians"][0]["parent"]
        access = "parents/" + pid + "/"
        if school == "demo-a":
            assert call(office, access + "account", {"username": "essai.parent"})[
                "temporary_password"
            ]
        else:
            code = call(office, access + "invite", {})
            assert len({r["school_id"] for r in call(parent, "family", code)}) == 2
            call(parent, "family", code, 409)
            linked = call(parent, snap)
            assert len({r["school_id"] for r in linked["children"]}) == 2
            assert linked["account"] == original["account"]
            call(
                head,
                "teaching/roll",
                dict(
                    group=a,
                    day="2026-10-05",
                    marks=[dict(id=child["id"], status="absent")],
                ),
            )
            assert any(
                n["child_id"] == child["id"] for n in call(parent, "family/alerts")
            )
            assert any(r["child_id"] == child["id"] for r in call(parent,snap)["alerts"])
            call(office, access + "invite", method="DELETE")
            revoked = call(parent,snap)
            for section in ("children","alerts","reports","bills","posts","papers"):
                assert all(r["child_id"] != child["id"] for r in revoked[section])
            assert not any(
                n["child_id"] == child["id"] for n in call(parent, "family/alerts")
            )
            assert len({r["school_id"] for r in call(parent, "family")}) == 1
            call(schools[0][0], path + "/photo", status=404)
        call(office, path + "/photo", data, 422)
        image = BytesIO()
        Image.new("RGB", (620, 700), "red").save(image, "PNG")
        call(office, path + "/photo", {"data": b64encode(image.getvalue()).decode()})
        assert Image.open(BytesIO(call(head, path + "/photo"))).format == "JPEG"
        assert call(head, path + "/sheet.pdf").startswith(b"%PDF")
        call(parent, path + "/sheet.pdf", status=403)
        call(office, path + "/photo", method="DELETE")
        call(head, path + "/photo", status=404)
        source = call(office, path)["history"][0]["enrollment_id"]
        moved = call(
            office,
            path + "/transfer",
            dict(enrollment_id=source, reason="Changement", class_id=b),
        )
        active = next(h for h in moved["history"] if h["status"] == "active")
        assert active["class_id"] == b
        schools.append((office, head, path, active["enrollment_id"], future))
    office, head, path, eid, _ = schools[0]
    dest, _, target, _, _ = schools[1]
    code = call(
        office,
        path + "/transfer",
        dict(enrollment_id=eid, reason="Départ", destination="DEMO-B"),
    )
    call(dest, target + "/receive", code)
    call(dest, target + "/receive", code, 409)
    assert all(h["status"] == "transferred" for h in call(office, path)["history"])
    for office, head, path, eid, future in schools:
        pupil = next(
            r
            for r in call(office, "students")
            if r["year"] != future["year"]
            and len(call(office, "students/" + r["id"])["history"]) == 1
        )
        call(office, "enrollments", dict(student=pupil["id"], class_id=future["id"]))
        call(office, "school-years/advance", dict(year=future["year"]), 403)
        old = call(head, "teaching")
        future_id = next(y["id"] for y in old["years"] if y["label"] == future["year"])
        planned = call(head, "teaching?term=" + future_id)["slots"]
        call(
            head,
            "teaching/roll",
            dict(
                group=pupil["class_id"],
                day="2026-10-07",
                marks=[dict(id=pupil["id"], status="present")],
            ),
        )
        call(head, "school-years/advance", dict(year=future["year"]))
        assert call(head, "teaching")["slots"] == planned
        archived = call(head, "teaching?term=" + old["year"])
        assert archived["archived"]
        assert any(
            r["id"] == pupil["id"] and r["present"]
            for r in call(head, "teaching/history?group=" + pupil["class_id"])
        )
        assert all(
            c["is_current"] or c["archived"] for c in call(office, "school-classes")
        )
