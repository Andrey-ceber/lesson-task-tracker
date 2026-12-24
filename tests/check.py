"""Проверка локального файла в отдельном временном профиле Chromium."""
import base64
import struct
import json
import os
import sys
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
url = (root / "index.html").as_uri()
demo = json.loads((root / "demo_tasks.json").read_text(encoding="utf-8"))
titles = [t["title"] for t in demo]
options = {}
if os.getenv("CHROMIUM_PATH"):
    options["executable_path"] = os.environ["CHROMIUM_PATH"]
if not __debug__:
    sys.exit("Запустите Python без флага -O")


def capture(name):
    if "--screenshots" in sys.argv:
        png = page.screenshot(full_page=True)
        w, h = struct.unpack(">II", png[16:24])
        data = base64.b64encode(png).decode("ascii")
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
            f'  <image width="{w}" height="{h}" xlink:href="data:image/png;base64,{data}"/>\n'
            '</svg>\n'
        )
        (root / "images" / (name + ".svg")).write_text(svg, encoding="utf-8")


def add(title):
    page.fill("#title", title)
    page.press("#title", "Enter")


def visible():
    return page.locator("li span").all_text_contents()


def select(mode):
    page.click('[data-filter="' + mode + '"]')


def check_demo():
    assert visible() == titles
    assert [c.is_checked() for c in page.locator("li input").all()] == [t["done"] for t in demo]
    assert page.locator("#progress").inner_text() == "Готово 1 из 3"
    assert page.locator("#filters span").all_text_contents() == ["3", "2", "1"]


def keyboard(key, expected):
    page.keyboard.press(key)
    assert page.locator(expected + ":focus-visible").count() == 1, expected
    assert page.locator(expected).evaluate("e => getComputedStyle(e).outlineStyle") == "solid"


def fits():
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate("""[...document.querySelectorAll('button, input, li span')].every(e =>
        e.getBoundingClientRect().right <= innerWidth && e.getBoundingClientRect().left >= 0)""")


def open_page(context):
    context.set_offline(True)
    p = context.new_page()
    p.set_default_timeout(4000)
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.on("request", lambda r: requests.append(r.url.split(":")[0]))
    p.goto(url)
    return p


errors, requests = [], []
with sync_playwright() as pw, tempfile.TemporaryDirectory() as profile:
    def start():
        return pw.chromium.launch_persistent_context(
            profile, viewport={"width": 1080, "height": 800}, **options)

    ctx = start()
    page = open_page(ctx)
    print("Chromium", ctx.browser.version)
    assert not visible()
    keyboard("Tab", "#title")
    for title in titles:
        add(title)
    assert visible() == titles
    assert page.locator("li input:checked").count() == 0
    keyboard("Tab", "button[type=submit]")
    for mode in ("all", "active", "done"):
        keyboard("Tab", '[data-filter="' + mode + '"]')
    page.keyboard.press("Enter")
    assert not visible() and page.locator("#empty").is_visible()
    select("all")
    page.locator("li input").last.press("Space")
    check_demo()
    print("PASS 01-02: add, keyboard, change status")
    select("active")
    assert visible() == titles[:2]
    capture("active")
    select("done")
    assert visible() == titles[2:]
    capture("done")
    select("all")
    check_demo()
    print("PASS 03: filters")
    page.reload()
    check_demo()
    capture("all")
    ctx.close()
    ctx = start()
    page = open_page(ctx)
    check_demo()
    print("PASS 04: reload and browser restart")
    for value, msg in [("", "Введите"), ("    ", "Введите"), ("я"*201, "Сократите")]:
        add(value)
        assert page.locator("#error").inner_text().startswith(msg)
        assert page.locator("#title").input_value() == value
        check_demo()
        if not value:
            capture("empty")
    page.reload()
    check_demo()
    print("PASS 05-06: invalid inputs preserve data")
    page.set_viewport_size({"width": 320, "height": 760})
    fits()
    capture("phone")
    for mode in ("active", "done", "all"):
        select(mode)
        fits()
    page.set_viewport_size({"width": 1080, "height": 800})
    select("done")
    add("Распечатать задания")
    assert visible() == titles + ["Распечатать задания"]
    assert page.locator('[aria-pressed=true]').get_attribute("data-filter") == "all"
    capture("after")
    print("PASS 07: adding while filtered")
    page.set_viewport_size({"width": 320, "height": 760})
    add("  Я  ")
    add("ю"*200)
    assert visible()[-2:] == ["Я", "ю"*200]
    fits()
    page.reload()
    assert visible()[-2:] == ["Я", "ю"*200]
    page.locator("li input").nth(2).uncheck()
    page.reload()
    assert page.locator("li input:checked").count() == 0
    print("PASS 08-09: boundaries, narrow screen, undo")
    add("<b>Проверка</b>")
    assert visible()[-1] == "<b>Проверка</b>" and not page.locator("li b").count()
    print("PASS 10: literal text")
    ctx.close()
    browser = pw.chromium.launch(**options)
    for setup in [
        "Storage.prototype.setItem = () => { throw new Error() }",
        "localStorage.setItem('lesson-task-tracker.v1','{')",
        "Object.defineProperty(window,'localStorage',{get(){throw new Error()}})",
    ]:
        ctx = browser.new_context()
        ctx.add_init_script(setup)
        page = open_page(ctx)
        page.fill("#title", "План")
        page.click("button[type=submit]")
        assert visible() == ["План"]
        assert page.locator("#warning").is_visible()
        assert page.locator("#storage").inner_text() == "Без сохранения"
        if setup.startswith("localStorage"):
            assert page.evaluate("localStorage.getItem('lesson-task-tracker.v1')") == "{"
        ctx.close()
    browser.close()
    print("PASS 11: unavailable storage and corrupt data")
    assert not errors, errors
    assert not set(requests).intersection({"http","https"}), requests
    print("PASS 12: offline, no HTTP(S) requests or uncaught errors")
