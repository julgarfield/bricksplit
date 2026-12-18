"""Optional integration test after evaluate.py --viewer. Uses installed Chrome."""

from pathlib import Path

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(
        channel="chrome", headless=True, args=["--enable-unsafe-swiftshader"]
    )
    page = browser.new_page(viewport={"width": 900, "height": 650})
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    root = Path("plans/pair").resolve().as_uri()
    page.goto(root + "/index.html")
    first = page.get_by_role("checkbox").first
    first.check()
    page.locator("#filters button").nth(2).click()
    expect(page.locator("#next")).to_contain_text("A.5.1:1")
    with page.expect_download() as d:
        page.get_by_text("Save progress").click()
    page.reload()
    page.locator("#restore").set_input_files(d.value.path())
    expect(first).to_be_checked()
    page.on("dialog", lambda dialog: dialog.accept())
    page.get_by_text("Already started?", exact=False).click()
    page.locator("#upto").select_option("A.1:14")
    page.get_by_text("Mark through step").click()
    expect(page.locator("#progress")).to_contain_text("33 / 689")
    for step in ["A.5:1", "A.5:38", "A.32.7:1", "A.8:3", "A:4", "A:28"]:
        page.goto(root + "/viewer.html#" + step)
        expect(page.locator("#title")).to_contain_text(
            step.split(":")[0] + " · step " + step.split(":")[1], timeout=60000
        )
        expect(page.locator("#message")).to_contain_text("Drag to orbit", timeout=60000)
        print("Loaded", step, flush=True)
    browser.close()
    assert not errors, errors
