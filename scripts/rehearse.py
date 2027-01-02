"""Parcours Chromium des deux directions sur une instance jetable en boucle locale."""
import csv
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

url, credentials = sys.argv[1:]
origin = urlsplit(url)
if origin.hostname != "127.0.0.1" or origin.scheme != "https":
    raise SystemExit("Instance locale de démonstration requise")
accounts = dict(line.split() for line in Path(credentials).read_text().splitlines() if line.strip())
with sync_playwright() as playwright:
    pin = os.getenv("NS_REHEARSAL_SPKI")
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM"),
        args=["--ignore-certificate-errors-spki-list="+pin] if pin else [])
    contexts = []
    for code, count, classes, teachers, college in [
        ("demo-a", 500, 20, 35, 200), ("demo-b", 80, 4, 8, 80)
    ]:
        context = browser.new_context(locale="fr-FR", viewport={"width":1280,"height":720},
                                      ignore_https_errors=True)
        contexts.append(context)
        page = context.new_page()
        page.set_default_timeout(12000)
        name = code+".direction"
        page.goto(url)
        logo = page.get_by_role("img", name="NigerSCHOOL", exact=True)
        expect(logo).to_have_js_property("complete", True)
        assert logo.evaluate("img => img.naturalWidth > 0")
        page.emulate_media(reduced_motion="reduce")
        expect(page.locator(".signin form")).to_have_css("animation-name", "none")
        page.locator('[name=username]').fill(name)
        page.locator('[name=password]').fill(accounts[name])
        page.get_by_role("button", name="Se connecter").click()
        expect(page.locator(".stats b")).to_have_text(list(map(str, [count, classes, teachers])))
        expect(page.locator(".ring b")).to_have_text(str(count))
        for language, heading, offline in [
            ("en","Dashboard","Offline"), ("ha","Allon bayanai","Babu intanet"),
            ("fr","Tableau de bord","Hors connexion")
        ]:
            page.locator("header select").select_option(language)
            expect(page.locator("html")).to_have_attribute("lang",language)
            expect(page.locator("#workspace-title")).to_have_text(heading)
            expect(page.locator('nav [aria-current="page"]')).to_have_text(heading)
            context.set_offline(True)
            expect(page.locator(".offline strong")).to_have_text(offline)
            context.set_offline(False)
            expect(page.locator(".offline")).to_have_count(0)
        page.locator(".skip").focus()
        page.keyboard.press("Enter")
        expect(page.locator("#workspace-title")).to_be_focused()
        page.set_viewport_size({"width":390,"height":720})
        expect(page.locator(".ring")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({"width":1280,"height":720})
        expect(logo).to_have_count(1 if code=="demo-a" else 0)
        expect(page.locator("header .motto")).to_have_text(
            "Apprendre et grandir ensemble" if code=="demo-a" else "Ouvrir de nouveaux horizons")
        logo = page.locator("header img")
        expect(logo).to_be_visible()
        expect(logo).to_have_js_property("complete", True)
        assert logo.evaluate("img => img.naturalWidth > 0")
        expect(page.locator(".bar").filter(has_text="Collège").locator("strong").last).to_have_text(str(college))
        print(code, count, classes, teachers, "navigation",page.locator("nav").evaluate(
            "n=>[n.clientHeight,n.scrollHeight,getComputedStyle(n).overflowY]"))
        page.locator("nav").get_by_text("Configuration", exact=True).click()
        expect(page.locator(".preview img")).to_be_visible()
        page.get_by_label("Devise sur le portail et les PDF").fill("Aperçu " + code)
        expect(page.locator(".preview .masthead span")).to_have_text("Aperçu " + code)
        with page.expect_download() as report:
            page.get_by_role("button", name="Télécharger le bulletin fictif (PDF)").click()
        assert report.value.path().read_bytes().startswith(b"%PDF")
        # Connexion publique et lecture depuis un deuxième navigateur sans session.
        from PIL import Image
        from io import BytesIO
        from pypdf import PdfReader
        import zxingcpp
        mobile = browser.new_page(viewport={"width":390,"height":800},ignore_https_errors=True,
                                  locale="fr-FR",extra_http_headers={"X-Access":"local"})
        mobile.goto(page.locator(".demo-guide a").evaluate("a=>a.href"))
        expect(mobile.locator(".masthead strong")).to_have_text(
            "Complexe Scolaire NigerSCHOOL Démo" if code=="demo-a" else "Collège Horizon Démo")
        assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
        logo_bytes = BytesIO()
        from PIL import ImageDraw
        swatch = Image.new("RGB",(160,160),"#234567")
        ImageDraw.Draw(swatch).rectangle((100,0,159,159),fill="#efab33")
        swatch.save(logo_bytes,format="PNG")
        page.locator(".logo input[type=file]").set_input_files(
            {"name":"test.png","mimeType":"image/png","buffer":logo_bytes.getvalue()})
        expect(page.locator(".logo input[type=color]")).to_have_value("#234567")
        expect(page.locator(".identity-options input[type=color]")).to_have_value("#efab33")
        page.locator(".share-qr").click()
        qr = page.locator(".share-panel svg").screenshot()
        link = zxingcpp.read_barcode(Image.open(BytesIO(qr))).text
        assert link == page.locator(".share-panel a").get_attribute("href")
        with mobile.expect_response("**/configuration/specimen") as pdf:
            mobile.goto(link)
        expect(mobile.locator(".phone-report a")).to_be_visible()
        assert pdf.value.status == 200
        content = mobile.locator(".phone-report a").evaluate(
            "async a => Array.from(new Uint8Array(await (await fetch(a.href)).arrayBuffer()))")
        assert "Aperçu "+code in PdfReader(BytesIO(bytes(content))).pages[0].extract_text()
        page.locator(".share-panel button").click()
        expect(page.locator(".share-panel")).to_have_count(0)
        mobile.goto("about:blank")
        mobile.goto(link)
        expect(mobile.locator("[role=alert]")).to_have_text("Lien expiré")
        mobile.close()
        page.locator(".layout header button").click()
        expect(page.locator("header .motto")).not_to_have_text("Aperçu " + code)
        page.locator("nav").get_by_text("Statistiques", exact=True).click()
        page.get_by_label("Cycle affiché").select_option(label="Collège")
        expect(page.locator("tbody tr")).to_have_count(college//(25 if code=="demo-a" else 20))
        assert sum(int(c) for c in page.locator("tbody td:nth-child(2)").all_inner_texts()) == college
        with page.expect_download() as download:
            page.get_by_role("button", name="CSV",exact=True).click()
        with download.value.path().open(encoding="utf-8-sig") as f:
            rows=list(csv.reader(f,delimiter=";"))[1:classes+1]
        assert len(rows)==classes and sum(int(r[4]) for r in rows)==count
        print(code, "collège",college,"export annuel",count)
    for context in contexts:
        page=context.pages[0]
        page.set_viewport_size({"width":390,"height":560})
        page.get_by_role("button",name="Menu",exact=True).click()
        nav=page.locator("nav")
        expect(nav.locator('[aria-current="page"]')).to_be_focused()
        page.keyboard.press("Escape")
        expect(page.locator("button.mobile")).to_be_focused()
        page.keyboard.press("Enter")
        expect(nav).to_be_visible()
        print("mobile",nav.evaluate("n=>[n.clientHeight,n.scrollHeight,getComputedStyle(n).overflowY]"))
        assert nav.evaluate("n=>n.scrollHeight<=n.clientHeight || getComputedStyle(n).overflowY==='auto'")
        nav.get_by_text("Déconnexion",exact=True).click(timeout=4000)
        expect(page.locator('[name=username]')).to_be_visible()
        context.close()
    from teacher_rehearsal import exercise
    exercise(browser,url,accounts)
    browser.close()
