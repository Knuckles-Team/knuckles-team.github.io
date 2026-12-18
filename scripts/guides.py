"""The designed guides: /use/ (use Arbora) and /build/ (build with and for Arbora).

Each guide answers four questions in order: what a person gets, the shortest working path, one
real example with its real output, and then depth on demand. A conversation or an output appears only
when ``site/data/recordings`` holds a recording of it from a release (``record_guides.py``); without one the
page shows the commands and nothing it has not seen. Standard library only. See SITE-FRONT-R013 to R015.
"""

from __future__ import annotations

import json
import re
from html import escape

import guide_plans as plans

_COPY = '<button class="g-copy" type="button" data-copy aria-label="Copy the command">Copy</button>'


def _e(text: str) -> str:
    return escape(text, quote=True)


def cmd(code: str, *, label: str = "") -> str:
    """A command the reader can copy: one block, one button."""
    cap = f'<span class="g-cap">{_e(label)}</span>' if label else ""
    # a flag or a hyphenated name is never broken across two lines
    body = re.sub(r"(?<!\S)(\S*-\S*)", r'<span class="nb">\1</span>', _e(code))
    return f'<div class="g-cmd">{cap}<pre><code>{body}</code></pre>{_COPY}</div>'


def output(text: str, *, label: str = "Answer") -> str:
    return f'<div class="g-out"><span class="g-cap">{_e(label)}</span><pre><code>{_e(text)}</code></pre></div>'


def step(n: int, title: str, body: str) -> str:
    return (
        f'<li class="g-step"><span class="g-n" aria-hidden="true">{n}</span>'
        f"<div><h3>{_e(title)}</h3>{body}</div></li>"
    )


def details(summary: str, body: str, *, open_: bool = False) -> str:
    return f'<details class="g-more"{" open" if open_ else ""}><summary>{_e(summary)}</summary><div>{body}</div></details>'


def get_cards(items: list[tuple[str, str]]) -> str:
    cards = "".join(f"<li><h3>{_e(t)}</h3><p>{_e(b)}</p></li>" for t, b in items)
    return f'<ul class="g-get">{cards}</ul>'


VERBS = [
    (
        "find",
        "Discover",
        "Ask what Arbora can do, in plain words. It lists matching operations and how to call them.",
    ),
    ("ask", "Read", "Read facts, records and answers. Nothing changes."),
    ("why", "Explain", "See where an answer came from and what it rests on."),
    ("write", "Change data", "Preview first. Nothing happens until you approve."),
    ("act", "Run", "Start an agent or run a task. Preview first, approval next."),
    ("manage", "Configure", "Settings, access and the fleet. Preview first."),
]


def verbs_picture() -> str:
    """Six verbs, one small always-on set, and the rest found on demand."""
    tiles = "".join(
        f'<li class="g-verb g-verb--{"read" if v in ("find", "ask", "why") else "change"}">'
        f"<code>{v}</code><b>{_e(t)}</b><span>{_e(d)}</span></li>"
        for v, t, d in VERBS
    )
    return (
        '<figure class="g-fig"><ul class="g-verbs">' + tiles + "</ul>"
        '<div class="g-demand"><div class="g-demand__on"><b>Always in your assistant</b>'
        "<span>Four small groups of skills, about 780 tokens of names and descriptions: use, build, research, develop.</span></div>"
        '<div class="g-demand__arrow" aria-hidden="true"><svg class="g-wire" viewBox="0 0 120 24" width="120" height="24" data-motion="draw"><path d="M2 12h108M98 3l11 9-11 9" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" pathLength="1"/></svg>finds the rest when it is needed</div>'
        '<div class="g-demand__off"><b>Found on demand</b>'
        "<span>Every operation, every connector tool, about 290 general skills and 53 documentation packs.</span></div></div>"
        "<figcaption>Three verbs read and three change things. Every verb that changes anything shows a preview first.</figcaption></figure>"
    )


def chat(turn: dict, recorded: dict) -> str:
    """One turn as a conversation: what the person said, what the assistant said back, and the calls underneath."""
    saw = "".join(f"<p>{_e(p)}</p>" for p in recorded["saw"].split("\n\n") if p.strip())
    calls = "".join(
        cmd(f"{c['tool']}({json.dumps(c['input'], ensure_ascii=False)})")
        + output(c["output"], label="What came back")
        for c in recorded.get("calls", [])
    )
    return (
        f'<div class="g-chat"><div class="g-say"><span class="g-who">You</span><p>{_e(recorded["said"])}</p></div>'
        f'<div class="g-reply"><span class="g-who">Your assistant</span>{saw}</div>'
        + (details("What the assistant sent", calls) if calls else "")
        + "</div>"
    )


def recorded_note(rec: dict | None, product: str) -> str:
    """The one line that says which release a recording came from."""
    if not rec:
        return ""
    return f'<p class="g-src g-src--live">Recorded with {_e(product)} {_e(rec["release"][product])} on {_e(rec["recorded"])}.</p>'


def harness_commands() -> str:
    boxes = "".join(
        cmd(f"arbora plugin install --harness {hid}", label=name)
        for name, hid in plans.HARNESSES
    )
    return f'<div class="g-harness">{boxes}</div>'


def seconds_phrase(seconds: int) -> str:
    if seconds < 90:
        return f"about {max(5, round(seconds / 5) * 5)} seconds"
    return f"about {round(seconds / 60)} minutes"


UNRELEASED = (
    '<p class="g-unreleased"><strong>Next release.</strong> {what} ships with the next release. '
    "These steps work once it is out; this page shows no recorded output until then.</p>"
)


_HEAD = re.compile(
    r'(<section class="hub-section guide"[^>]*>)(<h2>.*?</h2>)((?:<p class="g-unreleased">.*?</p>)?)((?:<p class="hub-lede">.*?</p>)?)',
    re.DOTALL,
)
_STAGGERED = (
    '<ul class="g-get">',
    '<ul class="g-routes">',
    '<ol class="g-steps">',
    '<ul class="g-verbs">',
    '<div class="g-harness">',
)


_SECTION = re.compile(
    r'(<section class="hub-section guide"[^>]*>)(.*?)(</section>)', re.DOTALL
)


def layout(html: str) -> str:
    """Give each section a rail (title and lede) and one body column, and mark the groups that arrive in turn.

    The rail and the body are two cells of one row, so the body never leaves a gap beside a tall rail
    (SITE-FRONT-R038, R039).
    """

    def section(m: re.Match) -> str:
        opening, inner, closing = m.groups()
        head = _HEAD.match(opening + inner)
        if head is None:
            return m.group(0)
        rail = f'<div class="g-head">{head.group(2)}{head.group(4)}</div>'
        rest = head.group(3) + (opening + inner)[head.end() :]
        return f'{opening}{rail}<div class="g-body">{rest}</div>{closing}'

    html = _SECTION.sub(section, html)
    for tag in _STAGGERED:
        html = html.replace(tag, tag[:-1] + ' data-motion="stagger">')
    return html


def use_page(rec: dict | None = None) -> str:
    """The Use guide. ``rec`` is the recording of a release; each conversation shows only when it holds the turn."""
    rec = rec or {}
    got = {t["id"]: t for t in rec.get("turns", [])}
    up = rec.get("install")
    start_seen = output(up["output"], label="What you should see") if up else ""
    install = (
        '<section class="hub-section guide" id="install"><h2>Install and start</h2>'
        + ("" if up else UNRELEASED.format(what="The sample copy"))
        + ""
        '<p class="hub-lede">Two commands put a private copy of Arbora on your own machine. It needs no sign-in and no credentials, '
        "and the systems it connects to are sample ones, so nothing real is touched.</p>"
        '<ol class="g-steps">'
        + step(
            1,
            "Install",
            "<p>You need Python 3.12 or newer and <code>uv</code>.</p>"
            + cmd(plans.INSTALL_COMMAND),
        )
        + step(
            2,
            "Start the sample copy",
            cmd(plans.START_COMMAND)
            + "<p>It opens only on your own machine, and prints the address of a city view of what is connected "
            "and the line <code>mode: sandbox</code> when it is ready. "
            f"Stop it, and delete everything it made, with <code>{_e(plans.STOP_COMMAND)}</code>.</p>"
            + start_seen,
        )
        + "</ol></section>"
    )
    connect = (
        '<section class="hub-section guide" id="connect"><h2>Connect your assistant</h2>'
        '<p class="hub-lede">One command for the assistant you use. It adds Arbora to that assistant.</p>'
        + harness_commands()
        + "<p>Claude Code asks you to confirm one more command in your own terminal: "
        "<code>claude plugin install arbora@arbora-local</code>. To check any assistant, run "
        "<code>arbora plugin status --harness &lt;name&gt;</code>; it answers <code>installed</code>.</p>"
        + (
            output(rec["connect"]["output"], label="What you should see")
            if rec.get("connect")
            else ""
        )
        + "</section>"
    )
    turns = [(t, got[t["id"]]) for t in plans.USE_TURNS if t["id"] in got]
    conversation = ""
    if turns:
        items = "".join(
            step(i, t["title"], f"<p>{_e(t['intro'])}</p>" + chat(t, r))
            for i, (t, r) in enumerate(turns, 1)
        )
        conversation = (
            '<section class="hub-section guide" id="example"><h2>A first conversation</h2>'
            '<p class="hub-lede">One task, from the first question to picking it up the next day. '
            "The sentences are what the person typed. The answers are what the assistant said back.</p>"
            f'<ol class="g-steps">{items}</ol>'
            + recorded_note(rec, "arbora")
            + "</section>"
        )
    exact = details(
        "The exact calls, for people who build on this",
        "<p>Every step above is one of six tools. Ask what Arbora can do with "
        '<code>find(intent="list nodes by label")</code>, look at one operation with '
        '<code>find(op="eg.graph.GetNodesByLabel")</code>, and read with '
        '<code>ask(op="eg.graph.GetNodesByLabel", params={"label": "Agent", "limit": 3})</code>.</p>'
        "<p>A change is never run by the first call. Arbora answers with a plan. Show it to the person, and on approval send "
        "<code>resubmit.arguments</code> exactly, with the same <code>idempotency_key</code>. A call without a key is refused.</p>"
        '<p>To leave a note for the next session, send <code>write(op="workstream.checkpoint", ...)</code>; to read it back, '
        '<code>ask(op="workstream.get", ...)</code>.</p>',
    )
    failures = (
        "<table><thead><tr><th>You see</th><th>What it means</th></tr></thead><tbody>"
        '<tr><td data-label="You see"><code>AUTH_REQUIRED</code></td><td data-label="What it means">Sign in: <code>arbora plugin login --harness &lt;name&gt;</code>.</td></tr>'
        '<tr><td data-label="You see"><code>SCOPE_REQUIRED</code> or <code>SUBJECT_ACCESS_DENIED</code></td><td data-label="What it means">You do not have the grant for this operation. Ask whoever runs the server.</td></tr>'
        '<tr><td data-label="You see">A preview came back</td><td data-label="What it means">Nothing ran. Approve it and the assistant sends the plan back to run it.</td></tr>'
        "</tbody></table>"
    )
    depth = (
        exact
        + details(
            "My assistant runs somewhere else",
            "<p>For a hosted or remote assistant, build a bundle that points at your server's address:</p>"
            + cmd("arbora plugin bundle --harness <name> --endpoint <server address>")
            + "<p>The command prints the digest and the path of the bundle.</p>",
        )
        + details(
            "Switch skill groups off or add your own",
            "<p>Edit <code>.arbora/bundle.toml</code>. A <code>[groups]</code> table switches a group off, for example <code>build = false</code>. "
            "Layers only add, and a company layer can require a group so nobody switches it off.</p>",
        )
        + details(
            "What each always-on group holds",
            "<ul><li><b>Use</b>: <code>using-arbora</code>. How to use the one door.</li>"
            "<li><b>Build</b>: <code>connector-builder</code>, <code>skill-builder</code>, <code>agent-builder</code>.</li>"
            "<li><b>Research</b>: <code>research-scanner</code>, <code>graph-research-and-analysis</code>.</li>"
            "<li><b>Develop</b>: <code>arbora-development</code>, which routes to each project's development skill.</li></ul>"
            '<p>The full list, by project, is on <a href="/skills/" target="_self">the skills reference</a>.</p>',
        )
        + details("When something is refused", failures)
    )
    return layout(
        '<div class="hub-page-head"><p class="hub-eyebrow">Use Arbora</p><h1>Ask your assistant. Approve what changes.</h1>'
        '<p class="hub-lede">Arbora connects your AI assistant to the systems you run, and asks you before anything is changed.</p></div>'
        '<section class="hub-section guide"><h2>What you get</h2>'
        + get_cards(
            [
                (
                    "One door",
                    "Your assistant reaches every connected system and every agent through the same six tools.",
                ),
                (
                    "Nothing changes by surprise",
                    "A change shows a preview and waits for your approval.",
                ),
                (
                    "Work that outlasts a session",
                    "Hand a task to an agent, or leave a note and continue in the next session.",
                ),
            ]
        )
        + "</section>"
        + install
        + connect
        + conversation
        + '<section class="hub-section guide" id="how"><h2>How it fits together</h2>'
        + verbs_picture()
        + '</section><section class="hub-section guide" id="more"><h2>More, when you need it</h2>'
        + depth
        + '<p class="g-next">Want to add a system, an agent or a skill? <a class="btn-primary" href="/build/" target="_self">Build with Arbora</a></p></section>'
        + COPY_JS
    )


def build_page(rec: dict | None = None) -> str:
    """The Build guide. ``rec`` is the recording of a builder release; outputs show only when it holds them."""
    rec = rec or {}
    routes_rec = rec.get("routes", {})
    openapi, brief_route = routes_rec.get("openapi"), routes_rec.get("brief")
    routes = (
        '<ul class="g-routes">'
        '<li><span class="g-n" aria-hidden="true">A</span><h3>Connect a new system</h3>'
        "<p>Give an agent the tools of one outside system. Generated, tested and running in minutes.</p>"
        '<a class="btn-primary" href="#connector" target="_self">Build a connector</a></li>'
        '<li><span class="g-n" aria-hidden="true">B</span><h3>Create an agent or a skill</h3>'
        "<p>Describe the job, try it, and publish it to the library. Or write one small skill.</p>"
        '<a class="btn-quiet" href="#agent" target="_self">Create an agent</a></li>'
        '<li><span class="g-n" aria-hidden="true">C</span><h3>Change the platform itself</h3>'
        "<p>Make a reviewed change in a project, with its specification, test and gates.</p>"
        '<a class="btn-quiet" href="#platform" target="_self">Change a project</a></li></ul>'
    )
    api_out = ""
    if openapi:
        api_out = (
            output(openapi["new"], label="What you should see")
            + output(openapi["tests"], label="The generated tests")
            + "<p>An MCP client then listed the tools "
            + ", ".join(f"<code>{_e(t)}</code>" for t in openapi["tools"])
            + f". From the first command to that list took {seconds_phrase(openapi['seconds'])} with the builder already installed.</p>"
        )
    brief_out = ""
    if brief_route:
        brief_out = (
            output(brief_route["new"], label="What you should see")
            + output(brief_route["tests"], label="The generated tests")
            + f"<p>The server lists <code>{_e(brief_route['tools'][0])}</code>. Called on a file that holds the line "
            "<q>hello connector</q>, it returns the digest <code>sha256sum</code> prints for the same file.</p>"
            + output(brief_route["call"], label="What the tool returned")
        )
    connector = (
        '<section class="hub-section guide" id="connector"><h2>Build a connector for anything</h2>'
        + (
            ""
            if routes_rec or rec.get("connector")
            else UNRELEASED.format(what="The connector builder")
        )
        + ""
        '<p class="hub-lede">A connector gives an AI agent the tools of one outside system. There are three ways in, and one builder behind all of them. '
        "The builder ships inside the SDK, so a connector is always generated for the SDK release that runs the command.</p>"
        '<ol class="g-steps">'
        + step(
            1,
            "Tell your coding agent one sentence",
            "<p>Say: <q>Connect to the Swagger Petstore API: &lt;schema address&gt;.</q></p>"
            "<p>The builder ships a skill, <code>connector-builder</code>. Your agent finds it, finds the schema, checks that no existing "
            "connector covers the system, drafts the brief, generates, runs the generated tests and starts the server. Then it stops and shows "
            "you what needs your approval: the connector name, the record classes and joins, every tool that writes or deletes, and the "
            "environment variables that hold credentials. It does not push, publish or create credentials.</p>"
            "<p>Your part is one sentence, and a review of that list.</p>",
        )
        + step(
            2,
            "Or run one command with an API schema",
            cmd(
                f'uvx --from "scion-sdk[builder]" scion-connector brief --openapi {plans.BUILD_PETSTORE_SCHEMA} -o brief.yml\n'
                'uvx --from "scion-sdk[builder]" scion-connector new brief.yml'
            )
            + "<p>The first command drafts a brief from the schema. Read it before you generate: the draft guesses the partner "
            "connectors for the data joins by word overlap and the record class from the title, and both are yours to correct. "
            "The second command writes the connector.</p>"
            + cmd(
                "cd petstore-connector\nuv run --all-extras pytest\nuv run petstore-connector --transport stdio"
            )
            + api_out
            + details(
                "Limits of the draft",
                "<p>The draft reads OpenAPI 3 documents only. A schema with a path parameter and a body field of the same name is refused with "
                "the code <code>SURFACE_PARAM_COLLISION</code>: rename in the brief, or write the brief by hand.</p>",
            )
            + recorded_note(rec, "scion-sdk"),
        )
        + step(
            3,
            "Or write the brief by hand",
            "<p>A brief is one YAML file: a name, a one-sentence description, a kind (<code>rest</code> or <code>cli</code>), what to call, "
            "and at least three joins that tie the connector's records to the shared core classes. This is also how you wrap a command-line tool. "
            "The example wraps the standard checksum program.</p>"
            + details("brief.yml", cmd(plans.BUILD_CHECKSUM_BRIEF, label="brief.yml"))
            + cmd('uvx --from "scion-sdk[builder]" scion-connector new brief.yml')
            + brief_out
            + (recorded_note(rec, "scion-sdk") if brief_route else ""),
        )
        + "</ol>"
        + details(
            "What you get, and the honest limits",
            "<p>A repository with the connector code, tests, documentation and requirement specs, a lock file and a copy of the brief. "
            "Change the brief and run <code>scion-connector regenerate</code> to update it. Nothing is published for you. "
            "Drafting from a schema covers OpenAPI 3 only: GraphQL and command-line help have no drafter yet, so use the hand-written brief. "
            "The overlap search needs network access to the public fleet list and refuses, rather than skipping, when it cannot read it.</p>",
        )
        + "</section>"
    )
    agent = (
        '<section class="hub-section guide" id="agent"><h2>Create an agent or a skill</h2>'
        '<p class="hub-lede">An agent is a saved profile you can run. A skill is one small, focused instruction set.</p>'
        '<ol class="g-steps">'
        + step(
            1,
            "Describe the agent to your assistant",
            "<p>Say: <q>Save an agent called release-notes. Its job is to summarise the merged changes since the last tag, one line each.</q></p>"
            "<p>Your assistant saves the profile through Arbora and shows you the change first. You approve it.</p>"
            + details(
                "What the assistant sends",
                cmd(
                    'write(op="assistant.profile.put",\n'
                    '      params={"profile_id": "release-notes", "name": "Release notes",\n'
                    '              "instructions": "Summarise the merged changes since the last tag, one line each."},\n'
                    '      idempotency_key="profile-1")'
                ),
            ),
        )
        + step(
            2,
            "Try it",
            "<p>Say: <q>Run release-notes on version 1.2.</q> Arbora shows what it would start and waits for your approval.</p>"
            + details(
                "What the assistant sends",
                cmd(
                    'act(op="agents.run",\n'
                    '    params={"message": {"role": "user", "messageId": "m1",\n'
                    '                        "parts": [{"kind": "text", "text": "Summarise v1.2"}]},\n'
                    '            "assistant_profile_ref": "release-notes"},\n'
                    '    idempotency_key="run-1")'
                ),
            )
            + '<p>For what a preview and an approval look like in a conversation, see <a href="/use/" target="_self">the Use guide</a>.</p>',
        )
        + step(
            3,
            "Publish it to the library",
            "<p>Say: <q>Publish release-notes to the library.</q> The library entry is a record bound to a digest, so your assistant fills it from "
            "the schema Arbora returns and never invents a digest.</p>"
            + details(
                "What the assistant sends",
                '<p>It calls <code>act(op="agents.library.create", ...)</code>; <code>find(op="agents.library.create")</code> returns the schema.</p>',
            ),
        )
        + "</ol>"
        + details(
            "A new skill",
            "<p>A skill is a folder with a <code>SKILL.md</code>. From a clone of the skills library:</p>"
            + cmd(
                'python universal_skills/skills/skill-builder/scripts/init_skill.py <name> --path universal_skills/skills --description "<what. Use when ... Not for ...>" --resources references\n'
                "python universal_skills/skills/skill-builder/scripts/package_skill.py universal_skills/skills/<name> dist"
            )
            + "<p>The first command creates the folder; the second produces <code>dist/&lt;name&gt;.skill</code>. "
            'Browse existing skills on <a href="/skills/" target="_self">the skills reference</a>.</p>',
        )
        + "</section>"
    )
    platform = (
        '<section class="hub-section guide" id="platform"><h2>Change the platform itself</h2>'
        '<p class="hub-lede">Every change starts as a requirement in the project that owns it, and ends as a small reviewed pull request. '
        '<a href="/contribute/#owner" target="_self">The ownership table</a> names that project, and the <a href="https://github.com/Knuckles-Team/pipelines/blob/main/reference/ecosystem-boundaries.md">ecosystem boundaries</a> hold the full rule.</p>'
        '<ol class="g-steps">'
        + step(
            1,
            "Fork the project and make a branch",
            cmd(
                "gh repo fork Knuckles-Team/<repo> --clone && cd <repo>\ngit switch -c feat/<topic>"
            )
            + "<p>Read <code>AGENTS.md</code> first. It names the project's own rules.</p>",
        )
        + step(
            2,
            "Bootstrap",
            cmd("scripts/bootstrap.sh")
            + "<p>It installs the locked dependencies and the git hooks, and ends with <code>bootstrap: done</code>.</p>",
        )
        + step(
            3,
            "Find the owning requirement",
            cmd('git grep -n "<term>" -- specs')
            + "<p>Extend a row in <code>specs/&lt;family&gt;/requirements.md</code>, <code>test-spec.md</code> and <code>tasks.md</code> before any code.</p>",
        )
        + step(
            4,
            "Write the test, then the change",
            cmd("uv run --frozen python -m pytest -q <file>")
            + '<p>Bind the test to the row with <code>@pytest.mark.spec("&lt;ROW&gt;")</code>, and check that it fails without the change.</p>',
        )
        + step(
            5,
            "Run the gates and commit",
            cmd(
                "uvx pre-commit run --files <changed paths>\n"
                "git add -- <changed paths>\n"
                'git commit -m "feat(<area>): <what changes for the reader>" -m "Spec: <ROW>"'
            )
            + "<p>Stage explicit paths only. The message ends with a <code>Spec:</code> line that names the row. Never skip the hooks.</p>",
        )
        + step(
            6,
            "Open the pull request",
            cmd("git push -u origin feat/<topic>\ngh pr create --fill --base main")
            + "<p>The pull request runs the same gates in the project's pipeline. A maintainer reviews it and merges it when it is green.</p>",
        )
        + "</ol>"
        + details(
            "The full path from idea to release",
            '<p>The <a href="/contribute/" target="_self">contribution guide</a> walks each step, from the constitution to the release bundle.</p>',
        )
        + "</section>"
    )
    return layout(
        '<div class="hub-page-head"><p class="hub-eyebrow">Build with Arbora</p><h1>Connect a system. Create an agent. Change the platform.</h1>'
        '<p class="hub-lede">Pick what you want to make. Each route has the shortest way to a working result, '
        "and more detail when you need it.</p></div>"
        '<section class="hub-section guide"><h2>What do you want to build?</h2>'
        + routes
        + "</section>"
        + connector
        + agent
        + platform
        + COPY_JS
    )


COPY_JS = """<script>
document.addEventListener('click',function(e){var b=e.target.closest('[data-copy]');if(!b)return;
var c=b.parentNode.querySelector('code');if(!c)return;var t=c.textContent;
function done(){b.textContent='Copied';setTimeout(function(){b.textContent='Copy';},1500);}
if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(t).then(done,function(){});}
else{var r=document.createRange();r.selectNodeContents(c);var s=getSelection();s.removeAllRanges();s.addRange(r);try{document.execCommand('copy');done();}catch(x){}s.removeAllRanges();}});
</script>"""
