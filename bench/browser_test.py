"""Exercise a real Chromium browser and capture the local sample. Install Playwright first."""

import json
import os
import shutil
import sys
import threading
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from splicairn import Engine
from splicairn.browser import ASSETS, create
from splicairn.sample import seed

DOC = Path(__file__).resolve().parents[1] / "docs"


def run(folder):
    root = folder / "Dispatch"
    seed(root)
    e = Engine(root, "review", models=None if os.getenv("LEXICAL_CAPTURE") else "auto")
    demo = DOC / "demo"
    demo.mkdir(exist_ok=True)
    for item in ASSETS.iterdir():
        if item.is_file():
            shutil.copyfile(item, demo / item.name)
    index = demo / "index.html"
    index.write_text(
        index.read_text(encoding="utf8").replace("<body>", "<body data-demo>"),
        encoding="utf8",
    )
    (demo / "sample.json").write_text(
        json.dumps({"status": e.status(), "rows": e.history(), "graph": e.network()})
    )
    srv, url = create(e, 0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            ctx = browser.new_context(
                viewport={"width": 1440, "height": 960},
                record_video_dir=str(folder),
                record_video_size={"width": 1440, "height": 960},
                locale="en-US",
                timezone_id="UTC",
            )
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.set_default_timeout(90000)
            page.goto(url)
            page.wait_for_selector(".record")
            page.get_by_role("searchbox").fill("retry policy")
            page.keyboard.press("Enter")
            page.wait_for_selector("#citations button")
            assert "immediately" not in page.inner_text("#text")
            assert "Never log" in page.inner_text("#text")
            page.locator("#kind").select_option("decision")
            page.locator(".record").first.click()
            page.wait_for_timeout(800)
            page.screenshot(path=str(DOC / "explorer.png"), full_page=True)
            page.locator("#budget").focus()
            page.keyboard.press("ArrowLeft")
            page.wait_for_selector("#citations button")
            assert "480" in page.inner_text("#measure")
            assert page.locator("#usage").evaluate(
                "m => m.value > 0 && m.value <= m.max"
            )
            assert page.locator("#kind").input_value() == "decision"
            page.wait_for_timeout(1400)
            page.locator("#routing").select_option("adaptive")
            page.wait_for_selector("#citations button")
            page.locator("#compact").check()
            page.locator("#measure").filter(has_text="compact limit").wait_for()
            page.locator("#compact").uncheck()
            page.wait_for_selector("#citations button")
            page.locator("#strict").check()
            page.get_by_role("searchbox").fill("retry policy price")
            page.keyboard.press("Enter")
            page.locator("#support").filter(has_text="price").wait_for()
            assert "30 second" not in page.inner_text("#text")
            page.wait_for_timeout(1200)
            page.screenshot(path=str(DOC / "review.png"), full_page=True)
            page.locator("#strict").uncheck()
            page.get_by_role("searchbox").fill("retry policy")
            page.keyboard.press("Enter")
            page.wait_for_selector("#citations button")
            page.get_by_text("Graph", exact=True).click()
            page.wait_for_selector("svg g")
            page.screenshot(path=str(DOC / "graph.png"), full_page=True)
            page.get_by_label("Center graph on a record").select_option(index=1)
            page.wait_for_timeout(1700)
            page.locator("svg g").first.focus()
            page.keyboard.press("Enter")
            page.wait_for_selector("#detail")
            page.get_by_text("Handoffs", exact=True).click()
            assert "dispatch-01" in page.inner_text("#other")
            page.wait_for_timeout(1500)
            page.get_by_text("Timeline", exact=True).click()
            page.get_by_label("Session history").select_option("dispatch-01")
            page.wait_for_selector(".timeline .record")
            page.screenshot(path=str(DOC / "timeline.png"), full_page=True)
            page.wait_for_timeout(1500)
            page.get_by_text("Workspace", exact=True).click()
            assert "SQLite check ok" in page.inner_text("#other")
            page.wait_for_timeout(1200)
            page.get_by_text("Evaluation", exact=True).click()
            if (ASSETS / "results.json").is_file():
                page.wait_for_selector("table")
            page.wait_for_timeout(1300)
            page.get_by_text("Privacy", exact=True).click()
            page.get_by_role("checkbox").check()
            page.get_by_role("checkbox").uncheck()
            page.wait_for_timeout(1000)
            page.get_by_text("Explorer", exact=True).click()
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.screenshot(path=str(DOC / "mobile.png"), full_page=True)
            page.set_viewport_size({"width": 320, "height": 640})
            page.emulate_media(reduced_motion="reduce")
            for section in ("Explorer", "Graph", "Timeline", "Workspace", "Evaluation"):
                page.get_by_text(section, exact=True).click()
                assert page.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth"
                ), section
            assert not errors, errors
            video = page.video
            ctx.close()
            video.save_as(str(Path(sys.argv[1]) / "walkthrough.webm"))
            print("Chrome", browser.version, "desktop + mobile OK")
            browser.close()
    finally:
        srv.shutdown()
        srv.server_close()


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        run(Path(temp))
