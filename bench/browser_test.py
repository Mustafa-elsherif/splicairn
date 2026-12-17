"""Run the bilingual visual regression matrix with local Chrome and a disposable store."""

import json
import os
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

from splicairn import Engine
from splicairn.browser import create
from splicairn.sample import seed
from splicairn.workspace import Workspace

out = Path(sys.argv[1]).resolve()
out.mkdir(exist_ok=True, parents=True)
with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
    os.environ["SPLICAIRN_HOME"] = str(Path(td) / "state")
    root = Path(td) / "Dispatch"
    seed(root)
    engine = Engine(root, "review", None)
    engine.index(active=True)
    other = Path(td) / "Atlas"
    other.mkdir()
    (other / "AGENTS.md").write_text("Decision[delivery]: Keep a retry log.")
    (other / "main.py").write_text("def deliver(): return 3")
    (other / "tests").mkdir()
    (other / "tests/test_delivery.py").write_text("def test_delivery(): pass")
    (other / "requirements.txt").write_text("flask==2")
    srv, url = create(
        None,
        0,
        manage=True,
        workspace=Workspace([Engine(other, models=None), engine], root),
    )
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        b = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=[
                "--disable-background-networking",
                "--disable-component-update",
                "--disable-sync",
                "--no-first-run",
                "--disable-default-apps",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                "--proxy-server=http://127.0.0.1:1",
            ],
        )
        ctx = b.new_context(
            viewport={"width": 1440, "height": 900},
            service_workers="block",
            color_scheme="dark",
        )
        ctx.route(
            "**/*",
            lambda route: (
                route.continue_()
                if route.request.url.startswith(url.split("#")[0])
                else route.abort()
            ),
        )
        page = ctx.new_page()
        page.set_default_timeout(12000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "console",
            lambda e: (
                errors.append(e.text[:200])
                if e.type == "error" and "400" not in e.text
                else None
            ),
        )

        def click(name):
            (
                page.locator("dialog") if page.locator("dialog[open]").count() else page
            ).get_by_role("button", name=name, exact=True).first.click()

        def wait(text):
            page.get_by_text(text, exact=False).first.wait_for()

        def shot(name):
            page.wait_for_timeout(175)
            page.screenshot(path=out / (name + ".png"))

        def fill(key, value):
            page.locator('[name="' + key + '"]:visible').last.fill(value)

        def nav(key):
            if page.viewport_size["width"] <= 900:
                page.locator("#bar button").first.click()
            page.locator('[data-nav="' + key + '"]').click()

        page.goto(url)
        wait("Welcome")
        import itertools

        page.emulate_media(reduced_motion="reduce")
        sizes = [
            (1920, 1080),
            (1440, 900),
            (1366, 768),
            (1024, 768),
            (390, 844),
            (360, 800),
        ]
        log = []

        def fit(name):
            dims = page.evaluate(
                """()=>[innerWidth,document.documentElement.scrollWidth,...[...document.querySelectorAll('button,select,input,textarea,pre,section,header,main')].filter(e=>e.offsetWidth&&e.getBoundingClientRect().right>innerWidth+1).map(e=>e.outerHTML.slice(0,55))]"""
            )
            if dims[0] != dims[1] or len(dims) > 2:
                errors.append([name, dims])

        def contrast():
            return page.evaluate("""()=>{const s=getComputedStyle(document.documentElement),get=k=>s.getPropertyValue('--'+k).trim();
   const L=x=>x.slice(1).match(/../g).map(n=>parseInt(n,16)/255).map(v=>v<.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
   const ratio=(x,y)=>(Math.max(x,y)+.05)/(Math.min(x,y)+.05);
   return [...['ink','muted','link','warn','ok','bad'].map(k=>Math.min(...['bg','panel','up','rail'].map(a=>ratio(L(get(k)),L(get(a)))))),ratio(L(get('action')),1),ratio(L(get('link')),L(get('tint')))]}""")

        for language, theme in itertools.product(["en", "ar"], ["dark", "light"]):
            page.evaluate(
                "([l,t])=>{localStorage.setItem('splicairn.language',l);localStorage.setItem('splicairn.theme',t)}",
                [language, theme],
            )
            page.goto("about:blank")
            page.goto(url)
            page.wait_for_selector(".welcome")
            assert page.locator("html").get_attribute("lang") == language
            assert page.locator("html").get_attribute("dir") == (
                "rtl" if language == "ar" else "ltr"
            )
            assert page.locator("html").get_attribute("data-theme") == theme
            print(language, theme, "contrast", contrast(), flush=True)
            assert min(contrast()) >= 4.5
            page.set_viewport_size({"width": 1440, "height": 900})
            shot(f"welcome-{language}-{theme}")
            page.locator(".welcome .hero button").last.click()
            page.wait_for_selector("[data-nav=home]", state="attached")
            for width, height in sizes:
                page.set_viewport_size({"width": width, "height": height})
                tag = f"{language}-{theme}-{width}"
                fit(tag)
                shot("home-" + tag)
                if width in (1440, 360):
                    page.locator("#page .head .primary").click()
                    page.wait_for_selector("#output pre")
                    shot("studio-" + tag)
                    fit("studio-" + tag)
                    nav("home")
                log.append(tag)
            for dest in [
                "projects",
                "memory",
                "graph",
                "agents",
                "studio",
                "sessions",
                "activity",
                "analytics",
                "settings",
            ]:
                nav(dest)
                if dest == "agents":
                    page.wait_for_selector("pre")
                fit(dest + tag)
                if dest in ["agents", "graph", "settings"]:
                    shot(dest + "-" + tag)
            page.set_viewport_size({"width": 1366, "height": 768})
            for dest in ["graph", "memory", "agents", "activity", "settings"]:
                nav(dest)
                if dest == "agents":
                    page.wait_for_selector("pre")
                fit(dest + language + theme)
                if dest in ["graph", "agents"]:
                    shot(dest + "-" + language + "-" + theme + "-1366")
            page.keyboard.press("Control+k")
            page.locator("[name=palette]").fill("retry")
            page.keyboard.press("ArrowDown")
            page.keyboard.press("Escape")
            assert not page.locator("dialog").is_visible()
            page.locator("#bar button").first.click()
            assert "mini" in page.locator("#shell").get_attribute("class")
            page.locator("#bar button").first.click()
            nav("studio")
            fill("query", "")
            page.locator("#brief button").click()
            page.wait_for_selector("#toast")
            shot("validation-" + language + "-" + theme)
        page.set_viewport_size({"width": 320, "height": 640})
        nav("home")
        fit("320")
        print("matrix", len(log), log, flush=True)
        (out / "matrix.json").write_text(
            json.dumps({"conditions": log, "errors": errors}, ensure_ascii=False),
            encoding="utf8",
        )
        assert not errors, errors
        print("PASS", b.version)
    finally:
        print("errors", errors[:5])
        b.close()
        srv.shutdown()
        srv.server_close()
