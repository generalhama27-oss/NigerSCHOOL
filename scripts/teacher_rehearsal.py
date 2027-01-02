"""Jeu et parcours réservés aux deux profils de la recette jetable."""
from urllib.parse import urlsplit
from playwright.sync_api import expect


def exercise(browser,url,accounts):
    assert urlsplit(url).hostname == "127.0.0.1"
    for school in ("demo-a","demo-b"):
        context=browser.new_context(ignore_https_errors=True,viewport={"width":390,"height":800},
                                    extra_http_headers={"X-Access":"local"})
        def auth(role):
            user=school+"."+role
            res=context.request.post(url+"/api/v1/auth/login",data={"username":user,"password":accounts[user]})
            assert res.ok, res.status
            return {"Authorization":"Bearer "+res.json()["access_token"]}

        head=auth("direction")
        def call(path,data=None,method=None,h=head):
            r=context.request.fetch(url+"/api/v1/"+path,headers=h,method=method or ("POST" if data else "GET"),data=data)
            assert r.ok,(path,r.status,r.text()[:100])
            return r.json()

        config=call("configuration")
        assert config.pop("code")==school.upper()
        assert "assignments" in config["modules"]
        board=call("teaching")
        lesson=next(c for c in board["lessons"] if c["class_name"]=="4e A")
        lid=lesson["id"]
        group=lesson["class_id"]
        slot=next(c["id"] for c in board["slots"] if c["lesson"]==lid)
        page=context.new_page()
        page.set_default_timeout(15000)
        page.goto(url+"/teacher/index.html")
        secret="Local test 103 !"
        def login(local=False):
            user=school+".teacher"
            page.locator("[name=username]").fill(user)
            page.locator("[name=secret]").fill(secret)
            if not local:
                page.locator("[name=password]").fill(accounts[user])
            page.get_by_text("Ouvrir la copie locale" if local else "Se connecter et synchroniser",exact=True).click()
            expect(page.locator("nav")).to_be_visible()
            expect(page.locator("fieldset")).to_be_enabled()

        login()
        page.wait_for_function("!!navigator.serviceWorker.controller")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        for lang,title in [("en","Today's lessons"),("ha","Darussan yau"),("fr","Cours du jour")]:
            page.locator(".lang").select_option(lang)
            expect(page.locator(".agenda h2")).to_have_text(title)
        page.locator(".agenda input").fill("2026-10-02")
        page.locator(".agenda button").first.click()
        context.set_offline(True)
        page.locator("[name=day]").fill("2026-10-02")
        page.locator(".pupil select").first.select_option("absent")
        page.locator(".commit").click()
        expect(page.get_by_text("1 en attente",exact=True)).to_be_visible()
        page.get_by_text("Notes",exact=True).click()
        page.locator("[name=title]").fill("Calcul")
        page.locator("[name=day]").fill("2026-10-02")
        for field in page.locator(".pupil input[type=number]").all():
            field.fill("16" if school=="demo-a" else "80")
        page.locator(".commit").click()
        expect(page.get_by_text("2 en attente",exact=True)).to_be_visible()
        page.get_by_text("Devoir",exact=True).click()
        page.locator("[name=title]").fill("Fractions")
        page.locator("textarea").fill("Exercices 1 et 2")
        page.locator("[name=due]").fill("2027-06-30")
        page.locator(".commit").click()
        expect(page.get_by_text("3 en attente",exact=True)).to_be_visible()
        assert page.evaluate("!JSON.stringify(localStorage).includes('Fractions')")
        page.close()
        page=context.new_page()
        page.goto(url+"/teacher/index.html")
        login(True)
        expect(page.get_by_text("3 en attente",exact=True)).to_be_visible()
        page.get_by_text("Modifier",exact=True).last.click()
        expect(page.locator("[name=title]")).to_have_value("Fractions")
        page.locator("[name=title]").fill("Fractions corrigées")
        page.locator(".commit").click()
        expect(page.get_by_text("3 en attente",exact=True)).to_be_visible()
        context.set_offline(False)
        page.get_by_text("Se reconnecter",exact=True).click()
        login()
        expect(page.get_by_text("0 en attente",exact=True)).to_be_visible()
        page.locator(".history summary").click()
        expect(page.locator(".history")).to_contain_text("Fractions corrigées")
        expect(page.locator(".history")).to_contain_text("Calcul")
        teacher_header=auth("teacher")
        assert len(call("results/"+lid,h=teacher_header)["sheets"])==1
        assert call(f"teaching/roll?day=2026-10-02&group={group}&slot={slot}",h=teacher_header)[0]["status"]=="absent"
        assert "Fractions corrigées" in str(call("communications",h=teacher_header))
        print(school,"offline teacher OK")
        context.close()
