#!/usr/bin/env python3
"""Records static/demo.mp4, the backup video: the tour, run by the real app. Needs playwright and ffmpeg.
  python app.py                          (in another window, with BLINK_REVIEWER_KEY=demo)
  python dev/record_demo.py [address]
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/"
OUT = Path(__file__).resolve().parent.parent / "static" / "demo.mp4"
SIZE = {"width": 1280, "height": 860}
STAY = [7, 8, 9, 9, 9]  # seconds to read each step

with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
    browser = p.chromium.launch()
    context = browser.new_context(viewport=SIZE, record_video_dir=tmp, record_video_size=SIZE)
    page = context.new_page()
    page.goto(URL)
    page.wait_for_selector("#startTour:not([disabled])", timeout=120_000)
    page.wait_for_timeout(6000)
    page.click("#startTour")
    for i, seconds in enumerate(STAY, 1):
        page.wait_for_function("n => document.querySelector('#tourCount').textContent.startsWith('Step ' + n)"
                               " && !document.querySelector('#tourNext').disabled", arg=i, timeout=120_000)
        page.wait_for_timeout(seconds * 1000)
        page.click("#tourNext")
    page.wait_for_timeout(800)
    page.locator("#results").scroll_into_view_if_needed()
    page.wait_for_timeout(8000)
    context.close()
    browser.close()
    video = next(Path(tmp).glob("*.webm"))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "26", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT)], check=True)
print("wrote", OUT)
