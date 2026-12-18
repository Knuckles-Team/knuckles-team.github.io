"""Check that every declared text and graphic colour pair of the design tokens meets WCAG AA.

Reads ``site/assets/tokens-v2.css`` (SITE-FRONT-R032), resolves ``var()`` aliases in the light block and
in the dark block, and measures each pair of ``PAIRS``: text pairs need 4.5:1, graphic pairs 3:1.
Standard library only. See SITE-FRONT-R033.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

TOKENS = Path(__file__).resolve().parents[1] / "site/assets/tokens-v2.css"
CATEGORIES = (
    "business",
    "data",
    "finance",
    "home",
    "infrastructure",
    "knowledge",
    "media",
    "security",
    "world",
)
HUES = ("glacier", "lagoon", "jungle", "mango", "dragon", "passion", "berry")
SURFACES = ("surf-0", "surf-1", "surf-2", "surf-3")

TEXT, GRAPHIC = 4.5, 3.0


def pairs() -> list[tuple[str, str, float, str]]:
    """(foreground, background, minimum ratio, why)."""
    out: list[tuple[str, str, float, str]] = []
    for s in SURFACES:
        for ink in ("ink-1", "ink-2", "ink-3"):
            out.append((ink, s, TEXT, "body text"))
    out.append(("line-strong", "surf-1", GRAPHIC, "input border"))
    out.append(("line-strong", "surf-0", GRAPHIC, "input border"))
    for h in HUES:
        out.append((f"{h}-on", f"{h}-solid", TEXT, f"{h} filled control"))
        out.append((f"{h}-soft-ink", f"{h}-soft", TEXT, f"{h} chip"))
        for s in ("surf-0", "surf-1", "surf-2"):
            out.append((f"{h}-ink", s, TEXT, f"{h} text link"))
        if (
            h != "mango"
        ):  # the mango fill carries dark text; its graphic form is series-4
            out.append((f"{h}-solid", "surf-1", GRAPHIC, f"{h} graphic"))
            out.append((f"{h}-solid", "surf-0", GRAPHIC, f"{h} graphic"))
    for c in CATEGORIES:  # the connector categories the Connectors and Agents tabs and the connector bar use
        out.append(
            (f"cat-{c}-on", f"cat-{c}-solid", TEXT, f"{c} category filled badge")
        )
        out.append((f"cat-{c}-soft-ink", f"cat-{c}-soft", TEXT, f"{c} category chip"))
        for s in SURFACES:
            out.append((f"cat-{c}-ink", s, TEXT, f"{c} category heading and link"))
        if (
            c != "finance"
        ):  # the mango fill is decoration only, as for the hue itself; the title names the category
            out.append((f"cat-{c}-solid", "surf-1", GRAPHIC, f"{c} category graphic"))
            out.append((f"cat-{c}-solid", "surf-0", GRAPHIC, f"{c} category graphic"))
    for i in range(1, 8):
        out.append((f"series-{i}", "surf-1", GRAPHIC, "data series"))
    out.append(("glacier-on", "lagoon-solid", TEXT, "ocean gradient end"))
    out.append(("jungle-on", "lagoon-solid", TEXT, "canopy gradient end"))
    out.append(("foreground", "background", TEXT, "page"))
    out.append(("primary-foreground", "primary", TEXT, "primary button"))
    out.append(
        ("primary-foreground", "button-primary-hover", TEXT, "primary button hover")
    )
    out.append(("accent-foreground", "accent", TEXT, "hover chip"))
    out.append(("sx-quiet", "background", TEXT, "quiet text"))
    out.append(("sx-quiet", "card", TEXT, "quiet text on card"))
    out.append(("sx-link", "background", TEXT, "link"))
    for role in ("status-info", "status-success", "status-warning", "status-danger"):
        out.append((role, "background", TEXT, role))
        out.append((role, "card", TEXT, role))
        out.append((role, f"{role}-surface", TEXT, f"{role} on its surface"))
    return out


def _blocks(css: str) -> dict[str, dict[str, str]]:
    """The light block and the explicit dark block, as name -> raw value."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    found: dict[str, dict[str, str]] = {}
    for sel, body in re.findall(r"([^{}@]+)\{([^{}]*)\}", css):
        sel = sel.strip()
        if sel == ":root":
            key = "light" if "light" not in found else None
        elif sel.startswith(':root[data-theme="dark"]'):
            key = "dark"
        else:
            continue
        if key and key not in found:
            found[key] = dict(re.findall(r"--([\w-]+):([^;]+);", body))
    return found


def resolve(theme: dict[str, str], name: str, depth: int = 0) -> str:
    value = theme[name].strip()
    m = re.fullmatch(r"var\(--([\w-]+)\)", value)
    if m and depth < 8:
        return resolve(theme, m.group(1), depth + 1)
    return value


def _lum(hex_: str) -> float:
    hex_ = hex_.lstrip("#")
    r, g, b = (int(hex_[i : i + 2], 16) / 255 for i in (0, 2, 4))

    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def ratio(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def check(css: str | None = None) -> list[str]:
    """The failing pairs, each named with its theme and ratio; empty when every pair passes."""
    themes = _blocks(css if css is not None else TOKENS.read_text(encoding="utf-8"))
    problems: list[str] = []
    for theme_name in ("light", "dark"):
        theme = themes.get(theme_name)
        if theme is None:
            problems.append(f"CONTRAST_UNSOUND: no {theme_name} block")
            continue
        for fg, bg, minimum, why in pairs():
            try:
                a, b = resolve(theme, fg), resolve(theme, bg)
            except KeyError as error:
                problems.append(
                    f"CONTRAST_UNSOUND: {theme_name} lacks --{error.args[0]}"
                )
                continue
            if not (a.startswith("#") and b.startswith("#")):
                problems.append(
                    f"CONTRAST_UNSOUND: {theme_name} {fg}/{bg} is not a plain colour ({a}, {b})"
                )
                continue
            got = ratio(a, b)
            if got < minimum:
                problems.append(
                    f"CONTRAST_UNSOUND: {theme_name} {why}: {fg} {a} on {bg} {b} is {got:.2f}:1, needs {minimum}:1"
                )
    return problems


def main() -> int:
    problems = check()
    for line in problems:
        print(line, file=sys.stderr)
    print(f"contrast: {len(pairs())} pairs x 2 themes, {len(problems)} failing")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
