import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"

VIEWPORTS = [
    ("desktop", 1440, 900),
    ("laptop", 1280, 800),
    ("tablet", 768, 1024),
    ("android", 360, 800),
    ("iphone", 390, 844),
]


def _wait_ready(url: str, timeout: int = 30) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status < 500:
                    return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError(f"Server at {url} did not start within {timeout}s")


@pytest.fixture(scope="module")
def live_servers():
    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(BACKEND_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    frontend_proc = subprocess.Popen(
        ["npm", "run", "dev", "--", "--port", "5173", "--host", "127.0.0.1"],
        cwd=str(FRONTEND_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    try:
        _wait_ready("http://127.0.0.1:8000/health")
        _wait_ready("http://127.0.0.1:5173")
        yield "http://127.0.0.1:5173"
    finally:
        frontend_proc.terminate()
        backend_proc.terminate()
        frontend_proc.wait(timeout=5)
        backend_proc.wait(timeout=5)


def _assert_no_overflow(page, route_name: str, vp_name: str):
    dims = page.evaluate("() => ({ scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth })")
    assert dims["scrollW"] <= dims["innerW"] + 2, (
        f"Horizontal overflow detected on {route_name} at {vp_name}: "
        f"scrollWidth={dims['scrollW']} > innerWidth={dims['innerW']}"
    )


def _launch_browser(p):
    chrome_mac = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_mac):
        return p.chromium.launch(executable_path=chrome_mac, headless=True)
    return p.chromium.launch(headless=True)


def test_responsive_and_browser_e2e(live_servers):
    base_url = live_servers

    with sync_playwright() as p:
        browser = _launch_browser(p)
        try:
            # 1. Public Landing + Marketplace + Responsive Check across all 5 viewports
            for vp_name, w, h in VIEWPORTS:
                ctx = browser.new_context(viewport={"width": w, "height": h})
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda err: errors.append(str(err)))

                page.goto(base_url, wait_until="networkidle")
                assert "CropCart" in page.title()
                assert page.get_by_text("Fresh from Farms.").first.is_visible()
                _assert_no_overflow(page, "/", vp_name)

                # Verify no broken product images on landing page
                broken_imgs = page.evaluate(
                    "() => Array.from(document.querySelectorAll('img')).filter(i => i.complete && i.naturalWidth === 0).length"
                )
                assert broken_imgs == 0, f"Broken images found on landing page at {vp_name}"

                page.goto(f"{base_url}/marketplace", wait_until="networkidle")
                assert page.get_by_text("CropCart Marketplace").is_visible()
                _assert_no_overflow(page, "/marketplace", vp_name)
                assert not errors, f"Console/Page errors on {vp_name}: {errors}"
                ctx.close()

            # 2. Consumer Login -> Marketplace Search -> Add to Cart -> Checkout -> Demo Payment
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            page.goto(f"{base_url}/login", wait_until="networkidle")
            page.get_by_text("Consumer (Ananya)").click()
            page.get_by_role("button", name="Sign In").click()
            page.wait_for_url("**/buyer/dashboard")
            assert page.get_by_text("Ananya Sharma").first.is_visible()

            page.goto(f"{base_url}/marketplace?q=Tomatoes", wait_until="networkidle")
            page.get_by_role("button", name="Add").first.click()
            page.wait_for_timeout(500)

            page.goto(f"{base_url}/cart", wait_until="networkidle")
            _assert_no_overflow(page, "/cart", "laptop")
            qty_input = page.locator("input[type='number']").first
            qty_input.fill("4")
            qty_input.blur()
            page.wait_for_timeout(600)
            page.get_by_role("button", name="Proceed to Multi-Farmer Checkout").click()
            page.wait_for_url("**/checkout")
            page.wait_for_timeout(400)
            page.get_by_role("button", name="Confirm Checkout & Reserve Stock").click()
            page.wait_for_url("**/payment-result**")
            page.get_by_text("NO REAL MONEY TRANSFERRED").wait_for(state="visible")
            page.get_by_role("button", name="Simulate Successful Demo Payment").click()
            page.get_by_text("Simulated demo payment completed!").wait_for(state="visible")
            ctx.close()

            # 3. Farmer Portal Check (Desktop & iPhone)
            for vp_name, w, h in [("desktop", 1440, 900), ("iphone", 390, 844)]:
                ctx = browser.new_context(viewport={"width": w, "height": h})
                page = ctx.new_page()
                page.goto(f"{base_url}/login", wait_until="networkidle")
                page.get_by_text("Farmer (Ramesh)").click()
                page.get_by_role("button", name="Sign In").click()
                page.wait_for_url("**/farmer/dashboard")
                for route in ["/farmer/dashboard", "/farmer/products", "/farmer/orders", "/farmer/earnings", "/farmer/ai-insights"]:
                    page.goto(f"{base_url}{route}", wait_until="networkidle")
                    _assert_no_overflow(page, route, vp_name)
                ctx.close()

            # 4. Admin Portal Check (Desktop & Android)
            admin_ident = os.getenv("CROPCART_TEST_ADMIN_ID", "admin@cropcart.demo")
            admin_pw = os.getenv("CROPCART_TEST_ADMIN_PASSWORD", "CropCart@2026")
            for vp_name, w, h in [("desktop", 1440, 900), ("android", 360, 800)]:
                ctx = browser.new_context(viewport={"width": w, "height": h})
                page = ctx.new_page()
                page.goto(f"{base_url}/login", wait_until="networkidle")
                page.fill("#login-id", admin_ident)
                page.fill("#login-pw", admin_pw)
                page.get_by_role("button", name="Sign In").click()
                page.wait_for_url("**/admin/dashboard")
                for route in ["/admin/dashboard", "/admin/verifications", "/admin/moderation", "/admin/finance"]:
                    page.goto(f"{base_url}{route}", wait_until="networkidle")
                    _assert_no_overflow(page, route, vp_name)
                ctx.close()
        finally:
            browser.close()
