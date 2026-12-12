"""Smoke test a running Overhead server. Requires Playwright and Chromium."""
import os
import sys
from playwright.sync_api import sync_playwright, expect

url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8787/"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    page = browser.new_page(viewport={"width": 1360, "height": 840})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route("**/api/config", lambda route: route.fulfill(json={}))
    page.route("**/api/aircraft?*", lambda route: route.fulfill(json={"ac": [
        dict(hex="abc123", flight="EXM123", t="A20N", lat=37.65, lon=-122.34,
             track=85, alt_geom=9100, gs=300),
        dict(hex="def234", flight="EXM234", t="B738", lat=37.54, lon=-122.31,
             track=180, alt_geom=15000, gs=350)
    ]}))
    page.goto(url)
    expect(page.locator("#statusText")).to_have_text("Live")
    expect(page.locator(".flight")).to_have_count(2)
    page.select_option("#sort", "altFt")
    expect(page.locator(".flight").first).to_contain_text("EXM234")
    page.fill("#search", "A20N")
    expect(page.locator(".flight")).to_have_count(1)
    expect(page.locator(".plane")).to_have_count(1)
    page.click("#pauseBtn")
    expect(page.locator("#statusText")).to_have_text("Paused")
    page.click("#layers")
    page.click("#labels")
    expect(page.locator(".plane span")).to_have_count(0)
    page.click("#layers")
    page.click("#gear")
    page.click("#demo")
    expect(page.locator("#statusText")).to_have_text("Demo")
    expect(page.locator(".flight")).to_have_count(20)
    page.set_viewport_size({"width": 390, "height": 844})
    page.click("#collapse")
    page.locator(".flight").first.click()
    expect(page.locator("#inspect")).to_be_visible()
    page.click("#detailClose")
    expect(page.locator("#detail")).not_to_be_visible()
    assert not errors, errors
    browser.close()
