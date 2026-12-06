"""Full-page screenshots of the OPNsense GUI (Playwright + installed Microsoft Edge).

Usage: set OPN_PASS, then
    .venv\\Scripts\\python.exe scripts\\screenshots.py [shot_name ...]
Without arguments every shot is taken. The password is read from the
OPN_PASS environment variable and never written to disk.
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "https://10.0.20.1"
OUT = Path(__file__).resolve().parent.parent / "screenshots"

# name -> (path, css selector proving the content is loaded)
SHOTS = {
    "01_interfaces_overview": ("/ui/interfaces/overview", "text=DMZ"),
    "02_interfaces_assignments": ("/ui/interfaces/assignment", "text=em2"),
    "03_aliases": ("/ui/firewall/alias", "text=PORTS_WEB"),
    "04_rules_wan": ("/ui/firewall/filter#interface=wan", "text=WAN: bloquer"),
    "05_rules_lan": ("/ui/firewall/filter#interface=lan", "text=LAN: bloquer"),
    "06_rules_dmz": ("/ui/firewall/filter#interface=opt1", "text=DMZ: bloquer"),
    "07_live_log": ("/ui/diagnostics/firewall/log#field=dst&operator=%3D&value=192.168.100.10",
                    "text=192.168.100.10"),
    "08_backups": ("/diag_backup.php", "text=Download"),
}


def main():
    wanted = sys.argv[1:] or list(SHOTS)
    password = os.environ["OPN_PASS"]
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        ctx = browser.new_context(ignore_https_errors=True,
                                  viewport={"width": 1920, "height": 1080})
        page = ctx.new_page()

        # login
        page.goto(BASE + "/", wait_until="domcontentloaded")
        page.fill("#usernamefld", "root")
        page.fill("#passwordfld", password)
        page.click("button[name=login]")
        page.wait_for_load_state("networkidle")
        if page.locator("#passwordfld").count():
            raise SystemExit("login failed")

        for name in wanted:
            path, proof = SHOTS[name]
            # the rules grid scrolls internally: give the LAN page (automatic rules
            # expanded to show the anti-lockout rule) a tall window so everything fits
            page.set_viewport_size({"width": 1920, "height": 2600 if name == "05_rules_lan" else 1080})
            page.goto("about:blank")  # force a real load (hash-only changes don't reload)
            page.goto(BASE + path, wait_until="domcontentloaded")
            try:
                page.wait_for_selector(proof, timeout=20000)
            except Exception:
                print(f"WARNING {name}: '{proof}' not found on page")
            page.wait_for_timeout(2500)  # let grids / widgets finish rendering
            if name == "05_rules_lan":
                # expand the automatic rules group to show the anti-lockout rule
                page.evaluate("""() => {
                    const row = [...document.querySelectorAll('.tabulator-row.bucket-row')]
                        .find(r => r.textContent.includes('Automatically generated rules'));
                    row.querySelector('.tabulator-data-tree-control').click();
                }""")
                page.wait_for_selector("text=anti-lockout", timeout=10000)
                page.wait_for_timeout(1000)
            target = OUT / f"{name}.png"
            page.screenshot(path=str(target), full_page=True)
            print(f"saved {target}")
        browser.close()


if __name__ == "__main__":
    main()
