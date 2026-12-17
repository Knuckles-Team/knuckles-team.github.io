"""The designed guides: /use/ (use Arbora) and /build/ (build with and for Arbora).

Each guide answers four questions in order: what a person gets, the shortest working path, one
real example with its real output, and then depth on demand. Every command and answer on these
pages was run by the authors of the owning project. A step recorded in a test process says so on
the page. Standard library only. See SITE-FRONT-R013 and SITE-FRONT-R014.
"""

from __future__ import annotations

from html import escape

_COPY = '<button class="g-copy" type="button" data-copy aria-label="Copy the command">Copy</button>'


def _e(text: str) -> str:
    return escape(text, quote=True)


def cmd(code: str, *, label: str = "") -> str:
    """A command the reader can copy: one block, one button."""
    cap = f'<span class="g-cap">{_e(label)}</span>' if label else ""
    return f'<div class="g-cmd">{cap}<pre><code>{_e(code)}</code></pre>{_COPY}</div>'


def output(text: str, *, label: str = "Answer") -> str:
    return f'<div class="g-out"><span class="g-cap">{_e(label)}</span><pre><code>{_e(text)}</code></pre></div>'


def source(kind: str) -> str:
    """Where a recorded step comes from; a test-process step is marked until it is re-recorded."""
    if kind == "live":
        return '<p class="g-src g-src--live">Recorded from a running server.</p>'
    if kind == "test":
        return (
            '<p class="g-src g-src--test">Recorded in a test process with public sample content. '
            "It is re-recorded against the deployed server after the release.</p>"
        )
    return '<p class="g-src g-src--live">Run from the released package.</p>'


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
        '<div class="g-demand__arrow" aria-hidden="true">finds the rest when it is needed</div>'
        '<div class="g-demand__off"><b>Found on demand</b>'
        "<span>Every operation, every connector tool, about 290 general skills and 53 documentation packs.</span></div></div>"
        "<figcaption>Three verbs read and three change things. Every verb that changes anything shows a preview first.</figcaption></figure>"
    )


def use_page() -> str:
    connect = (
        cmd("arbora plugin install --harness opencode", label="OpenCode")
        + cmd("arbora plugin install --harness codex", label="Codex")
        + cmd("arbora plugin install --harness grok", label="Grok")
        + cmd("arbora plugin install --harness claude-code", label="Claude Code")
        + "<p>Claude Code registers a local marketplace and then asks you to confirm one command in your own terminal: "
        "<code>claude plugin install arbora@arbora-local</code>. Check any harness with "
        "<code>arbora plugin status --harness &lt;id&gt;</code>, which answers <code>installed</code>.</p>"
    )
    session = "".join(
        [
            step(
                1,
                "Connect",
                "<p>Your assistant now lists six tools: <code>find</code>, <code>ask</code>, <code>why</code>, "
                '<code>write</code>, <code>act</code> and <code>manage</code>. Each takes <code>op="&lt;operation id&gt;"</code> '
                'with <code>params={...}</code>, or plain words in <code>intent="..."</code>. '
                "<code>write</code>, <code>act</code> and <code>manage</code> preview first.</p>"
                + source("live"),
            ),
            step(
                2,
                "Ask your first question",
                "<p>Say what you want in your own words. Arbora lists the operations that fit.</p>"
                + cmd('find(intent="list nodes by label")')
                + output(
                    '{"ok": true, "result": {"items": [{"op": "graph.nodes.list", "verb": "ask", "effect": "read",\n'
                    '  "confirm": "none", "scopes": [...], "params_schema": {...},\n'
                    '  "example": {"tool": "ask", "arguments": {"op": "graph.nodes.list", "params": {"label": "example"}}}}, ...]}}',
                    label="Answer, shortened",
                )
                + "<p>Look at one operation, then call it.</p>"
                + cmd('find(op="eg.graph.GetNodesByLabel")')
                + cmd(
                    'ask(op="eg.graph.GetNodesByLabel", params={"label": "Agent", "limit": 3})'
                )
                + output(
                    '{"ok": true, "result": []}', label="Answer (an empty sample graph)"
                )
                + source("live"),
            ),
            step(
                3,
                "Arbora finds the capability by itself",
                "<p>You do not need to know an operation name. Describe the job.</p>"
                + cmd('find(intent="save an assistant profile")')
                + "<p>The first item is <code>assistant.profile.put</code>, a <code>write</code> that changes data, "
                "with an example call and a second example that shows how to approve it.</p>"
                + source("live"),
            ),
            step(
                4,
                "Preview a change, then approve it",
                "<p>A change never runs on the first call. Arbora answers with a plan and runs nothing.</p>"
                + cmd(
                    'write(op="fleet.city.edit_layer.put",\n'
                    '      params={"edits": [{"pin": "building:one", "cell": "2:2"}], "base_version": 3},\n'
                    '      idempotency_key="move-1")'
                )
                + output(
                    '{"ok": true, "result": null, "meta": {"plan": {"op": "fleet.city.edit_layer.put", "effect": "write",\n'
                    '  "plan_ref": "arbora_plan:e08c...", "expires_at_ms": ...,\n'
                    '  "resubmit": {"tool": "write", "arguments": {"op": "...", "params": {...},\n'
                    '                "plan_ref": "arbora_plan:e08c...", "execute": true}}}}}',
                    label="Answer: the preview",
                )
                + "<p>Show the preview to the person. On approval, send <code>resubmit.arguments</code> exactly, "
                "with the same <code>idempotency_key</code>.</p>"
                + output(
                    '{"ok": true, "result": {"value": {"actor": "person:one", "version": 4}}}',
                    label="Answer: after approval",
                )
                + source("test"),
            ),
            step(
                5,
                "Hand a task to an agent",
                "<p>Save a profile, then run it.</p>"
                + cmd(
                    'write(op="assistant.profile.put",\n'
                    '      params={"profile_id": "release-notes", "name": "Release notes",\n'
                    '              "instructions": "Summarise the merged changes since the last tag, one line each."},\n'
                    '      idempotency_key="profile-1")'
                )
                + cmd(
                    'act(op="agents.run",\n'
                    '    params={"message": {"role": "user", "messageId": "m1",\n'
                    '                        "parts": [{"kind": "text", "text": "Summarise v1.2"}]},\n'
                    '            "assistant_profile_ref": "release-notes"},\n'
                    '    idempotency_key="run-1")'
                )
                + "<p>A call without an <code>idempotency_key</code> is refused with <code>INVALID_ARGUMENT</code>. "
                "A server where nobody is signed in refuses both calls with <code>ANONYMOUS_EFFECT_NOT_ADMITTED</code>; "
                "sign in first.</p>"
                + output(
                    '{"ok": false, "error": {"code": "INTERNAL",\n'
                    '  "details": {"unmapped_code": "ANONYMOUS_EFFECT_NOT_ADMITTED"}, "message": "Request refused"}}',
                    label="Answer without a sign-in",
                )
                + source("test"),
            ),
            step(
                6,
                "Pause and pick up later",
                "<p>Leave a note for the next session, then read it back.</p>"
                + cmd(
                    'write(op="workstream.checkpoint",\n'
                    '      params={"harness_session_id": "s1", "workspace_root": "/path/to/project",\n'
                    '              "summary": "what was done and what is left", "run_ids": [], "trigger": "manual"},\n'
                    '      idempotency_key="handoff-1")'
                )
                + cmd(
                    'ask(op="workstream.get", params={"workspace_root": "/path/to/project"})'
                )
                + "<p>A workstream that does not exist answers <code>WORKSTREAM_NOT_FOUND</code>.</p>"
                + source("test"),
            ),
        ]
    )
    failures = (
        "<table><thead><tr><th>You see</th><th>What it means</th></tr></thead><tbody>"
        '<tr><td data-label="You see"><code>AUTH_REQUIRED</code></td><td data-label="What it means">Sign in: <code>arbora plugin login --harness &lt;id&gt;</code>.</td></tr>'
        '<tr><td data-label="You see"><code>SCOPE_REQUIRED</code> or <code>SUBJECT_ACCESS_DENIED</code></td><td data-label="What it means">You do not have the grant for this operation. Ask whoever runs the server.</td></tr>'
        '<tr><td data-label="You see">A preview came back</td><td data-label="What it means">Nothing ran. Resubmit with the <code>plan_ref</code> and <code>execute=true</code> after approval.</td></tr>'
        '<tr><td data-label="You see"><code>ANONYMOUS_EFFECT_NOT_ADMITTED</code></td><td data-label="What it means">Nobody is signed in, so changes are refused. Sign in.</td></tr>'
        "</tbody></table>"
    )
    depth = (
        details(
            "My harness runs somewhere else",
            "<p>For a hosted or remote harness, build a bundle that points at your server's address: "
            + "</p>"
            + cmd("arbora plugin bundle --harness <id> --endpoint <door url>")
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
    return (
        '<div class="hub-page-head"><p class="hub-eyebrow">Use Arbora</p><h1>Ask in plain words. Approve what changes.</h1>'
        '<p class="hub-lede">Connect your assistant once. Arbora finds the right capability, shows every change before it happens, '
        "and lets you hand work to an agent and pick it up later.</p></div>"
        '<section class="hub-section guide"><h2>What you get</h2>'
        + get_cards(
            [
                (
                    "One door",
                    "Your assistant reaches every connected system and every agent through the same six tools.",
                ),
                (
                    "Nothing changes by surprise",
                    "A change shows a preview and waits for your approval. You send the same call again to confirm.",
                ),
                (
                    "Work that outlasts a session",
                    "Hand a task to an agent, or leave a note and continue in the next session.",
                ),
            ]
        )
        + '</section><section class="hub-section guide" id="connect"><h2>The shortest path: connect once</h2>'
        '<p class="hub-lede">One command per assistant. Then ask your first question.</p>'
        + connect
        + '</section><section class="hub-section guide" id="how"><h2>How it fits together</h2>'
        + verbs_picture()
        + '</section><section class="hub-section guide" id="example"><h2>One session, start to finish</h2>'
        '<p class="hub-lede">The same session continues through six steps. Every answer is real, shortened where marked.</p>'
        f'<ol class="g-steps">{session}</ol></section>'
        '<section class="hub-section guide" id="more"><h2>More, when you need it</h2>'
        + depth
        + '<p class="g-next">Want to add a system, an agent or a skill? <a class="btn-primary" href="/build/" target="_self">Build with Arbora</a></p></section>'
        + COPY_JS
    )


def build_page() -> str:
    routes = (
        '<ul class="g-routes">'
        '<li><span class="g-n" aria-hidden="true">A</span><h3>Connect a new system</h3>'
        "<p>Give an agent the tools of one outside system. Generated, tested and running in minutes.</p>"
        '<a class="btn-primary" href="#connector" target="_self">Build a connector</a></li>'
        '<li><span class="g-n" aria-hidden="true">B</span><h3>Create an agent or a skill</h3>'
        "<p>Save a profile, try it, and publish it to the library. Or write one small skill.</p>"
        '<a class="btn-quiet" href="#agent" target="_self">Create an agent</a></li>'
        '<li><span class="g-n" aria-hidden="true">C</span><h3>Change the platform itself</h3>'
        "<p>Make a reviewed change in a project, with its specification, test and gates.</p>"
        '<a class="btn-quiet" href="#platform" target="_self">Change a project</a></li></ul>'
    )
    connector = (
        '<section class="hub-section guide" id="connector"><h2>Build a connector for anything</h2>'
        '<p class="hub-lede">A connector gives an AI agent the tools of one outside system. Three routes, one builder. '
        "The builder ships inside the SDK, so a connector is always generated for exactly the SDK release that runs the command.</p>"
        '<ol class="g-steps">'
        + step(
            1,
            "Tell your coding agent one sentence",
            "<p>Say: <q>Connect to the Swagger Petstore API: &lt;schema address&gt;.</q></p>"
            "<p>The builder ships a skill, <code>connector-builder</code>. Your agent finds it, finds the schema, checks that no existing "
            "connector covers the system, drafts the brief, generates, runs the generated tests and starts the server. Then it stops and shows "
            "you what needs your approval: the connector name, the record classes and joins, every tool that writes or deletes, and the "
            "environment variables that hold credentials. It does not push, publish or create credentials.</p>"
            "<p>Your cost is one sentence and a review of that list. About 5 s to generate, about 25 s for the generated tests, "
            "about 13 s until the server answered with its tool list.</p>"
            + source("released"),
        )
        + step(
            2,
            "Or run one command with an API schema",
            cmd(
                'uvx --from "scion-sdk[builder]" scion-connector brief --openapi https://raw.githubusercontent.com/OAI/learn.openapis.org/main/examples/v3.0/petstore.yaml -o brief.yml\n'
                'uvx --from "scion-sdk[builder]" scion-connector new brief.yml'
            )
            + output(
                "brief: wrote brief.yml\npetstore-connector: wrote 41 files under .",
                label="Real output",
            )
            + "<p>The brief step took 75 s on a cold cache, because it installs the builder once, and under a second warm. "
            "Generation took 4.3 s. The drafted brief names three operations read from the schema: <code>list_pets</code>, "
            "<code>create_pets</code> and <code>show_pet_by_id</code>. Read the brief before you generate: the draft guesses the partner "
            "connectors for the data joins by word overlap and the record class from the title, and both are yours to correct.</p>"
            + cmd(
                "uv run --all-extras pytest\nuv run petstore-connector --transport stdio"
            )
            + output(
                "27 passed",
                label="Real output of the tests (25 s after a 45 s first install)",
            )
            + "<p>An MCP client listed three tools: <code>petstore_create_pets</code>, <code>petstore_list_pets</code> and "
            "<code>petstore_show_pet_by_id</code>, 12.7 s from launch to the answer.</p>"
            + details(
                "Limits of the draft",
                "<p>The draft reads OpenAPI 3 documents only. A schema with a path parameter and a body field of the same name is refused with "
                "the code <code>SURFACE_PARAM_COLLISION</code>: rename in the brief, or write the brief by hand.</p>",
            )
            + source("released"),
        )
        + step(
            3,
            "Or write the brief by hand",
            "<p>A brief is one YAML file: a name, a one-sentence description, a kind (<code>rest</code> or <code>cli</code>), what to call, "
            "and at least three joins that tie the connector's records to the shared core classes. This is also how you wrap a command-line tool. "
            "Example for the standard checksum program:</p>"
            + cmd(
                "name: file-checksum\n"
                "summary: SHA-256 checksums of local files over MCP.\n"
                "description: Computes and verifies SHA-256 checksums of files with the sha256sum program.\n"
                "kind: cli\n"
                "cli:\n"
                "  command: sha256sum\n"
                "  timeout: 30\n"
                "  vectors:\n"
                "    - name: hash_file\n"
                "      arguments: [path]\n"
                '      args: ["{path}"]\n'
                "      record: {class: ChecksumRecord, parent: Document}\n"
                "joins: # three entries, each naming a question, two existing connectors, the join property and the core class it points at",
                label="brief.yml",
            )
            + cmd('uvx --from "scion-sdk[builder]" scion-connector new brief.yml')
            + output(
                "file-checksum-connector: wrote 41 files", label="Real output (4.4 s)"
            )
            + "<p>The generated tests passed (20 passed, about 50 s). The server listed one tool, <code>file_checksum_hash_file</code>, "
            "13.2 s from launch. Called on a file holding the line <q>hello connector</q>, it returned the same digest <code>sha256sum</code> prints:</p>"
            + output(
                '{"exit_code":0,"stdout":"14df690fb30bc0554b51adc2e4623f34fa6a25b9b38200ed96d53adc27bca91f  sample.txt"}',
                label="Real output",
            )
            + source("released"),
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
            "Save a profile",
            cmd(
                'write(op="assistant.profile.put",\n'
                '      params={"profile_id": "release-notes", "name": "Release notes",\n'
                '              "instructions": "Summarise the merged changes since the last tag, one line each."},\n'
                '      idempotency_key="profile-1")'
            ),
        )
        + step(
            2,
            "Try it",
            cmd(
                'act(op="agents.run",\n'
                '    params={"message": {"role": "user", "messageId": "m1",\n'
                '                        "parts": [{"kind": "text", "text": "Summarise v1.2"}]},\n'
                '            "assistant_profile_ref": "release-notes"},\n'
                '    idempotency_key="run-1")'
            )
            + '<p>Both calls preview first. See <a href="/use/#example" target="_self">one session, start to finish</a> for what the preview looks like.</p>',
        )
        + step(
            3,
            "Publish it to the library",
            '<p>Publish the profile as a library entry with <code>act(op="agents.library.create"</code>. The item is a digest-bound record: fill '
            'the schema that <code>find(op="agents.library.create")</code> returns and never invent a digest. Read it back with the library get operation.</p>'
            '<p class="g-src g-src--test">The call shapes were checked against the real operation registry. A real run needs a signed-in server and is re-recorded after the release.</p>',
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
        '<p class="hub-lede">Every change starts as a requirement in the project that owns it, and ends as a small reviewed commit.</p>'
        '<ol class="g-steps">'
        + step(
            1,
            "Get the project and a branch",
            cmd(
                "git clone <repo url> && cd <repo>\ngit worktree add ../<repo>-change -b feat/<topic> origin/main"
            )
            + "<p>Read <code>AGENTS.md</code> first.</p>",
        )
        + step(
            2,
            "Bootstrap",
            cmd("scripts/bootstrap.sh")
            + "<p>It ends with <code>bootstrap: done</code> and installs the locked dependencies and the git hooks. About four minutes on a busy machine.</p>",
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
            cmd("uvx pre-commit run --files <changed paths>\ngit add -- <path>")
            + "<p>Stage explicit paths only. End the commit message with a <code>Spec: &lt;ROW&gt;</code> line directly above the <code>Co-Authored-By:</code> line. Never skip the hooks.</p>",
        )
        + "</ol>"
        + details(
            "The full path from idea to release",
            '<p>The <a href="/contribute/" target="_self">contribution guide</a> walks each step, from the constitution to the release bundle.</p>',
        )
        + "</section>"
    )
    return (
        '<div class="hub-page-head"><p class="hub-eyebrow">Build with Arbora</p><h1>Connect a system. Create an agent. Change the platform.</h1>'
        '<p class="hub-lede">Pick the route that matches what you want to make. Each one has a shortest working path, a real example '
        "with its real output, and more detail when you need it.</p></div>"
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
