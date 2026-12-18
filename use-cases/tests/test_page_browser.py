"""The page renders in a real browser: order, wires and layout (ORG-CATALOGUE-R007, R008)."""

import glob
import html as html_mod
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fixture import build_sources, doc_with, write_doc

USE_CASES = HERE.parent


def _chrome():
    for name in (
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
    ):
        found = shutil.which(name)
        if found:
            return found
    for pattern in (
        "/opt/pw-browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell",
        str(
            Path.home()
            / ".cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"
        ),
    ):
        found = sorted(glob.glob(pattern))
        if found:
            return found[-1]
    return None


CHROME = _chrome()


@pytest.fixture
def headless_chrome() -> str:
    """The browser these tests drive. A run without one fails; it never skips, so the tests always count."""
    assert CHROME, (
        "no headless Chrome: install one with `python -m playwright install chromium`"
    )
    return CHROME


PROBE = """<script>
addEventListener('load',function(){setTimeout(function(){
  var out={errors:[]};
  try{
    var q=function(s){return Array.prototype.slice.call(document.querySelectorAll(s))};
    out.scrollWidth=document.documentElement.scrollWidth;
    out.innerWidth=innerWidth;
    out.headings=q('#uc-app h2').map(function(e){return e.textContent});
    out.wires=q('.uc-wire').map(function(e){return e.getAttribute('data-from')+'>'+e.getAttribute('data-to')});
    out.stand=q('.uc-stand-run').map(function(e){return e.textContent});
    out.cardStand=q('.uc-card-stand').map(function(e){return e.textContent});
    out.narrow=!!document.querySelector('.uc-narrow');
    var a=document.getElementById('step-a'),b=document.getElementById('step-b');
    if(a&&b){out.sideBySide=Math.abs(a.getBoundingClientRect().left-b.getBoundingClientRect().left)<4}
    out.example=!!document.querySelector('.uc-example-flag, .uc-example');
  }catch(e){out.errors.push(String(e))}
  var pre=document.createElement('pre');pre.id='probe';pre.textContent=JSON.stringify(out);document.body.appendChild(pre);
},3200)});
</script>"""


def _page(tmp_path, standing=None):
    sources = build_sources(tmp_path / "src")
    data = write_doc(
        tmp_path / "data.json",
        doc_with(**({"standing": standing} if standing else {})),
    )
    out = tmp_path / "out"
    subprocess.run(
        [
            sys.executable,
            str(USE_CASES / "tools/build.py"),
            "--sources",
            str(sources),
            "--out",
            str(out),
            "--data",
            str(data),
        ],
        check=True,
        capture_output=True,
    )
    page = out / "index.html"
    text = page.read_text(encoding="utf-8")
    probed = out / "probe.html"
    probed.write_text(text.replace("</body>", PROBE + "</body>"), encoding="utf-8")
    return probed


def _probe(page: Path, width: int, height: int, hash_: str) -> dict:
    cmd = [
        CHROME,
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--allow-file-access-from-files",
        f"--window-size={width},{height}",
        "--virtual-time-budget=9000",
        "--hide-scrollbars",
        "--dump-dom",
        page.as_uri() + hash_,
    ]
    out = subprocess.run(
        cmd, capture_output=True, text=True, timeout=120, check=True
    ).stdout
    start = out.index('<pre id="probe">') + len('<pre id="probe">')
    payload = json.loads(html_mod.unescape(out[start : out.index("</pre>", start)]))
    assert not payload["errors"], payload["errors"]
    return payload


# spec: ORG-CATALOGUE-R007
@pytest.mark.usefixtures("headless_chrome")
def test_detail_sections_come_in_order(tmp_path):
    result = _probe(_page(tmp_path), 1440, 900, "#demo")
    headings = result["headings"]
    order = [
        "The question",
        "What comes back",
        "How it is answered",
        "Who takes part",
        "What needs approval",
        "Does it work today?",
    ]
    positions = [headings.index(h) for h in order]
    assert positions == sorted(positions), headings


# spec: ORG-CATALOGUE-R008
@pytest.mark.usefixtures("headless_chrome")
def test_wires_match_dependencies_and_layout_holds(tmp_path):
    page = _page(tmp_path)
    for width, height in ((360, 780), (768, 1000), (1440, 900), (2560, 1300)):
        result = _probe(page, width, height, "#demo")
        assert result["scrollWidth"] <= result["innerWidth"], (width, result)
        if width >= 1440:
            assert not result["narrow"]
            assert sorted(result["wires"]) == ["a>c", "b>c", "c>d"], result["wires"]
            assert result["sideBySide"], "independent steps start side by side"
        if width == 360:
            assert result["narrow"], "a phone gets grouped stages"
    old = _probe(page, 1440, 900, "#uc-q99")
    assert "The question" in old["headings"], "an old anchor opens its use case"


@pytest.mark.usefixtures("headless_chrome")
# spec: ORG-CATALOGUE-R010
def test_standing_jobs_are_listed_beside_questions(tmp_path):
    standing = {
        "when": "weekly audit",
        "agent": "demo-agent/prompts/demo-steward",
        "operations": ["schedules.create", "schedules.runs"],
    }
    page = _page(tmp_path, standing)
    data = json.loads(
        re.search(
            r'<script type="application/json" id="uc-data">(.*?)</script>',
            page.read_text(encoding="utf-8"),
            re.DOTALL,
        ).group(1)
    )
    case = next(c for c in data["cases"] if c["id"] == "demo")
    assert case["standing"] == {
        "when": "weekly audit",
        "agent": "demo-agent/prompts/demo-steward",
    }
    detail = _probe(page, 1440, 900, "#demo")
    assert any("weekly audit" in t for t in detail["stand"])
    index = _probe(page, 1440, 900, "")
    assert any("weekly audit" in t for t in index["cardStand"])
