from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent


def check_dashboard(html_path: Path, shot_path: Path) -> list[str]:
    problems: list[str] = []
    external: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        def block(route):
            url = route.request.url
            if not url.startswith("file://"):
                external.append(url)
                return route.abort()
            return route.continue_()

        page.route("**/*", block)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(html_path.resolve().as_uri())
        page.wait_for_load_state("load")
        page.screenshot(path=str(shot_path), full_page=True)
        if page.locator("#documentation").count() != 1:
            problems.append("Documentation section missing from rendered page.")
        for heading in ("All DAX Formulas", "All Connections / Relationships",
                        "All Applied Business & Analytical Logics"):
            if heading not in page.content():
                problems.append(f"Missing mandated heading: {heading}")
        if errors:
            problems.append(f"Page errors: {errors}")
        browser.close()
    if external:
        problems.append(f"External requests attempted: {external}")
    return problems


if __name__ == "__main__":
    html = Path(sys.argv[1])
    shot = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "build_verify_output" / "dashboard.png"
    shot.parent.mkdir(parents=True, exist_ok=True)
    issues = check_dashboard(html, shot)
    print("PASS" if not issues else "FAIL: " + "; ".join(issues))
    print(f"Screenshot: {shot}")
    sys.exit(1 if issues else 0)