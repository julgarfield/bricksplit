"""Run against the server started by launch.sh using two isolated Chrome sessions."""

import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from app.prepare import get, save

ORIGIN = os.getenv("TEST_URL", "http://127.0.0.1:8787")
BOX = Path("data/box.png")
if not BOX.exists():
    save(
        BOX,
        get(
            "https://www.lego.com/cdn/cs/catalog/assets/blt342636e6b6f0823b/1/10356_Box1_v29.png"
        ),
    )


def hit(p, k):
    p.locator('[data-do="' + k + '"]').first.click()


def snap(p, k):
    p.screenshot(path=f"data/{k}.png")


def run():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome", args=["--enable-unsafe-swiftshader"]
        )
        errors = []

        def new():
            p = browser.new_page(
                viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
            )
            p.on("pageerror", lambda e: errors.append(str(e)))
            p.set_default_timeout(15000)
            return p

        a, b = new(), new()
        a.goto(ORIGIN)
        with a.expect_file_chooser() as fc:
            hit(a, "photo")
        fc.value.set_files(BOX)
        expect(a.locator(".confirm")).to_contain_text("Enterprise", timeout=60000)
        hit(a, "resolve")
        a.locator('[data-name="0"]').fill("Alex")
        a.locator('[data-name="1"]').fill("Sam")
        hit(a, "create")
        expect(a.locator(".team")).to_be_visible()
        hit(a, "invite")
        link = a.locator("#link").input_value()
        print("Invitation", link, flush=True)
        snap(a, "invite")
        hit(a, "close")
        b.goto(ORIGIN)
        hit(b, "join")
        b.locator("#roomcode").fill(link.split("/")[-1])
        b.locator("#joinform button").click()
        b.locator(".seat").filter(has_text="Sam").click()
        expect(a.locator(".crew")).to_contain_text("Online")
        snap(a, "dashboard")
        hit(a, "build")
        for p in [a, b]:
            expect(p.locator("canvas")).to_be_visible(timeout=45000)
            expect(p.locator(".loading")).to_be_hidden(timeout=45000)
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        snap(a, "build1")
        snap(b, "build2")
        for p in [a, b]:
            hit(p, "start")
            p.locator("[data-check]").first.check()
            expect(p.locator("[data-check]").first).to_be_checked()
        b.reload()
        expect(b.locator("[data-check]").first).to_be_checked()
        b.context.set_offline(True)
        hit(a, "finish")
        expect(a.locator(".overall")).to_contain_text("1 /")
        b.context.set_offline(False)
        expect(b.locator(".overall")).to_contain_text("1 /")
        hit(b, "finish")
        expect(a.locator(".overall")).to_contain_text("2 /")
        expect(b.locator(".overall")).to_contain_text("2 /")
        hit(a, "team")
        hit(a, "pause")
        expect(b.locator('[data-do="start"]')).to_be_disabled()
        hit(a, "pause")
        expect(b.locator('[data-do="start"]')).to_be_enabled()
        hit(b, "inventory")
        expect(b.locator("main")).to_contain_text("All remaining picks")
        hit(a, "plus")
        a.locator("#newname").fill("Jo")
        hit(a, "addseat")
        expect(a.locator(".crew")).to_contain_text("Jo")
        assert not errors, errors
        print("Enterprise browser flow passed", flush=True)
        browser.close()


def checkpoint_handoff():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome", args=["--enable-unsafe-swiftshader"]
        )
        a, b = browser.new_page(), browser.new_page()
        a.goto(ORIGIN)
        a.locator("#featured button").first.click()
        hit(a, "resolve")
        a.locator("#started").check()
        for k in ["A:26", "A.32:12"]:
            a.locator("#through").select_option(k)
            hit(a, "mark")
        hit(a, "create")
        expect(a.locator(".overall")).to_contain_text("684 /")
        b.goto(ORIGIN + "/#join/" + a.url.split("/")[-1])
        b.locator(".seat").nth(1).click()
        hit(a, "build")
        expect(a.locator(".handoff")).to_contain_text("pass")
        for p in [a, b]:
            expect(p.locator(".loading")).to_be_hidden(timeout=30000)
            hit(p, "start")
            hit(p, "finish")
        expect(b.locator(".overall")).to_contain_text("686 /")
        expect(b.locator(".stephead")).to_contain_text("27 / 28")
        expect(b.locator(".loading")).to_be_hidden(timeout=60000)
        hit(b, "start")
        hit(b, "finish")
        expect(b.locator(".stephead")).to_contain_text("RosterBar")
        expect(b.locator(".handoff").filter(has_text="Builder 1")).to_contain_text(
            "Collect"
        )
        expect(b.locator(".loading")).to_be_hidden(timeout=30000)
        snap(b, "delivery")
        hit(b, "start")
        hit(b, "finish")
        expect(a.locator(".overall")).to_contain_text("688 /")
        print("Enterprise handoff passed")
        browser.close()


if __name__ == "__main__":
    run()
    checkpoint_handoff()
