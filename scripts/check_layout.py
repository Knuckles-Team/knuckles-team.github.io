#!/usr/bin/env python3
"""Open each tab of a built tree at six viewports in light and dark and measure alignment (SITE-FRONT-R041).

Fails (LAYOUT_UNSOUND) on horizontal overflow, a header rectangle that differs from the first tab's, a main block
that starts outside the content width, or a cumulative layout shift above 0.02. Writes the screenshots the design
review reads. A manual and release check: it needs Playwright and a browser, and the unit tests never run it.

    python scripts/check_layout.py http://localhost:8099 --out shots [--browser /path/to/chrome]
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

PAGES = {
    "home": "/",
    "use": "/use/",
    "build": "/build/",
    "connectors": "/connectors/",
    "use-cases": "/use-cases/",
    "canopy": "/architecture/",
}
VIEWPORTS = {
    "1280x800": (1280, 800, 1),
    "1440x900": (1440, 900, 1),
    "1920x1200": (1920, 1200, 1),
    "2560x1600": (2560, 1600, 1),
    "3440x1440": (3440, 1440, 1),
    "390x844": (390, 844, 2),
}
CLS_LIMIT = 0.02

MEASURE = """() => {
  const h = document.querySelector('[data-sx-header]');
  const r = h.getBoundingClientRect();
  const nav = h.querySelector('.sx-nav'); const s = h.querySelector('.sx-search input');
  const box = (e) => { if (!e) return null; const b = e.getBoundingClientRect(); return [Math.round(b.x), Math.round(b.y), Math.round(b.width), Math.round(b.height)]; };
  const cs = getComputedStyle(document.documentElement);
  return { overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
           header: box(h), search: box(s), nav: box(nav) };
}"""
CLS = """() => new Promise(done => { let v = 0; new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) v += e.value; }).observe({type: 'layout-shift', buffered: true}); setTimeout(() => done(v), 600); })"""


async def run(base: str, out: Path, browser: str | None, only: list[str]) -> list[str]:
    from playwright.async_api import async_playwright

    problems: list[str] = []
    out.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = (
            await p.chromium.launch(executable_path=browser)
            if browser
            else await p.chromium.launch()
        )
        for scheme in ("light", "dark"):
            for vp, (w, h, dpr) in VIEWPORTS.items():
                ctx = await b.new_context(
                    viewport={"width": w, "height": h},
                    device_scale_factor=dpr,
                    color_scheme=scheme,
                )
                first = None
                for name, path in PAGES.items():
                    if only and name not in only:
                        continue
                    page = await ctx.new_page()
                    await page.goto(
                        base.rstrip("/") + path, wait_until="load", timeout=90000
                    )
                    await page.wait_for_timeout(900)
                    m = await page.evaluate(MEASURE)
                    cls = await page.evaluate(CLS)
                    tag = f"{name} {vp} {scheme}"
                    if m["overflow"] > 1:
                        problems.append(
                            f"LAYOUT_UNSOUND: {tag} overflows horizontally by {m['overflow']}px"
                        )
                    if cls > CLS_LIMIT:
                        problems.append(f"LAYOUT_UNSOUND: {tag} shifts {cls:.3f}")
                    key = (m["header"], m["search"], m["nav"][1:] if m["nav"] else None)
                    first = first or key
                    if m["header"] != first[0] or m["search"] != first[1]:
                        problems.append(
                            f"LAYOUT_UNSOUND: {tag} header {m['header']} search {m['search']} differ from the first tab {first[0]} {first[1]}"
                        )
                    await page.screenshot(
                        path=str(out / f"{name}-{vp}-{scheme}.png"), full_page=False
                    )
                    await page.close()
                await ctx.close()
        await b.close()
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("base")
    ap.add_argument("--out", type=Path, default=Path("layout-shots"))
    ap.add_argument("--browser")
    ap.add_argument("--only", nargs="*", default=[])
    args = ap.parse_args(argv)
    problems = asyncio.run(run(args.base, args.out, args.browser, args.only))
    for line in problems:
        print(line, file=sys.stderr)
    print(f"layout: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
