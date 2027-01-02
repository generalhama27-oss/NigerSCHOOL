"""Recette locale de la vitrine. Aucune demande ne quitte le navigateur."""
import hashlib
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1] / "vitrine"
assets = root / "assets"
checksum, apk = (assets / "SHA256SUMS").read_text().split()
assert hashlib.sha256((assets / apk).read_bytes()).hexdigest() == checksum


def check(browser, width, url):
    page = browser.new_page(viewport={"width":width, "height":850}, is_mobile=width <= 768, has_touch=width <= 768)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    response = page.goto(url)
    assert response.ok, response.status
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate("Array.from(document.images).every(i=>i.naturalWidth>0)")
    assert page.evaluate("""Array.from(document.querySelectorAll('a[href^="#"]'))
        .every(a=>document.querySelector(a.hash))""")
    if width <= 940:
        page.click("#menu")
        page.click('nav a[href="#apercu"]')
        assert not page.is_visible("#nav")
    for school in ("a","b"):
        for screen in ("college","accueil"):
            page.select_option("#school", school)
            page.select_option("#screen", screen)
            file = f"demo-{school}-{screen}.png"
            page.locator("#capture").evaluate("img=>img.decode()")
            assert page.locator("#zoom").get_attribute("href").endswith(file)
            assert page.locator("#capture").get_attribute("src").endswith(file)
    for n, expected in [("","Indiquez"),("0","Indiquez"),("1.5","Indiquez"),
                        ("80","430 000"),("100","430 000"),("101","550 000"),
                        ("500","550 000"),("501","Sur devis")]:
        page.fill("#count",n)
        assert page.inner_text("#total").startswith(expected)
    for link in page.locator("a[download]").all():
        filename = Path(link.get_attribute("href")).name
        with page.expect_download() as event:
            link.click()
        assert event.value.path().read_bytes() == (assets / filename).read_bytes()
    page.select_option("#cycle",label="Collège")
    page.select_option("#topic",label="La caisse")
    page.fill("#schoolName", "École A & B")
    page.fill("#slot", "Lundi à 9 h")
    target = urlsplit(page.get_attribute("#draft", "href"))
    assert target.scheme == "mailto" and target.path == "tahiroumahamadoudaouda@gmail.com"
    assert page.get_attribute("#email", "href") == "mailto:" + target.path
    assert page.get_attribute('a[href^="tel:"]', "href") == "tel:+212774260805"
    message = parse_qs(target.query)
    assert "démonstration" in message["subject"][0]
    body = message["body"][0]
    assert "École A & B" in body and "Lundi à 9 h" in body
    page.click("summary")
    assert page.input_value("textarea").splitlines() == body.splitlines()
    assert "Collège" in body and "La caisse" in body
    assert not errors, errors
    page.close()
    print(width,"OK")


with ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=root)) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM"))
            for viewport in (320,390,768,1024,1440):
                check(browser,viewport,os.getenv("PUBLIC_URL") or f"http://127.0.0.1:{server.server_port}/")
            browser.close()
    finally:
        server.shutdown()
