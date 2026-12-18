from pathlib import Path

import cv2
from playwright.sync_api import expect, sync_playwright

path = Path("data/sample.y4m").resolve()
frame = cv2.imread("data/box.png")
with path.open("wb") as f:
    f.write(b"YUV4MPEG2 W1824 H1800 F5:1 Ip A1:1 C420jpeg\n")
    for _ in range(2):
        f.write(b"FRAME\n")
        f.write(cv2.cvtColor(frame, cv2.COLOR_BGR2YUV_I420).tobytes())
with sync_playwright() as pw:
    b = pw.chromium.launch(
        channel="chrome",
        args=[
            "--use-fake-device-for-media-stream",
            "--use-fake-ui-for-media-stream",
            "--use-file-for-fake-video-capture=" + str(path),
        ],
    )
    p = b.new_page()
    p.goto("http://localhost:8787")
    p.locator("[data-do=camera]").click()
    p.wait_for_function("document.getElementById('video')?.videoWidth>0", timeout=8000)
    print(p.locator("video").evaluate("v=>[v.videoWidth,v.videoHeight]"))
    p.locator("[data-do=snap]").click()
    expect(p.locator(".confirm")).to_contain_text("Enterprise", timeout=20000)
    print("Camera fixture recognized")
    b.close()
path.unlink()
