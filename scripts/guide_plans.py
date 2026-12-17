"""What the Use guide shows and what the recording script runs: one list, so they cannot differ.

Each turn is one thing the person types to their assistant. The page shows the turn only when a recording
of it exists (``site/data/recordings/use.json``); the recording script (``record_guides.py``) plays the
same sentences against a release in a clean directory and refuses to write a recording when an
expectation is not met. See SITE-FRONT-R013 and SITE-FRONT-R015.
"""

from __future__ import annotations

# The task: a person tidies their records with the sandbox's sample records office. Each turn carries it on.
USE_TURNS: list[dict] = [
    {
        "id": "look",
        "title": "Ask what is there",
        "intro": "Say what you want in your own words. Your assistant asks Arbora, which finds the capability.",
        "said": "I want to tidy my records. What documents do you have on file for me?",
        "session": "one",
        "expect": {"tools_any": ["find", "ask"], "text_min_chars": 40},
    },
    {
        "id": "narrow",
        "title": "Narrow it down",
        "intro": "Follow up in the same conversation. Nothing changes: this only reads.",
        "said": "Which of those is a bill or an invoice?",
        "session": "one",
        "expect": {"tools_any": ["ask", "find"], "text_min_chars": 20},
    },
    {
        "id": "source",
        "title": "Ask where the answer came from",
        "intro": "You can always ask what an answer rests on.",
        "said": "How do you know that? Where does it come from?",
        "session": "one",
        "expect": {"tools_any": ["why", "ask", "find"], "text_min_chars": 20},
    },
    {
        "id": "preview",
        "title": "Ask for a change and see it first",
        "intro": "A change never runs on the first ask. Arbora shows what would happen and waits.",
        "said": "File that bill under Household. Show me what you would do before you do it.",
        "session": "one",
        "expect": {
            "tools_any": ["write", "act"],
            "preview": True,
            "text_min_chars": 20,
        },
    },
    {
        "id": "approve",
        "title": "Approve it",
        "intro": "You say yes, and only then does it run.",
        "said": "Yes, go ahead.",
        "session": "one",
        "expect": {
            "tools_any": ["write", "act"],
            "executed": True,
            "text_min_chars": 10,
        },
    },
    {
        "id": "later",
        "title": "Pause, and pick it up later",
        "intro": "Leave a note, close the assistant, and ask again in a new session.",
        "said": "I have to stop now. Leave a note so we can carry on tomorrow.",
        "session": "one",
        "expect": {"tools_any": ["write"], "text_min_chars": 10},
    },
    {
        "id": "resume",
        "title": "Carry on in a new session",
        "intro": "A new conversation starts from the note, not from nothing.",
        "said": "Where did we leave off?",
        "session": "two",
        "expect": {"tools_any": ["ask", "find"], "text_min_chars": 20},
    },
]

INSTALL_COMMAND = 'uv tool install "arbora[overstory]"'
CITY_COMMAND = "npm install @knuckles-team/arbora-city"
START_COMMAND = "arbora-sandbox up"
STOP_COMMAND = "arbora-sandbox down"
HARNESSES = [
    ("OpenCode", "opencode"),
    ("Codex", "codex"),
    ("Grok", "grok"),
    ("Claude Code", "claude-code"),
]

# The builder routes the Build guide records: (id, the commands run in a clean directory)
BUILD_PETSTORE_SCHEMA = "https://raw.githubusercontent.com/OAI/learn.openapis.org/main/examples/v3.0/petstore.yaml"
BUILD_CHECKSUM_BRIEF = """name: file-checksum
summary: SHA-256 checksums of local files over MCP.
description: Computes and verifies SHA-256 checksums of files with the sha256sum program.
kind: cli
cli:
  command: sha256sum
  timeout: 30
  vectors:
  - name: hash_file
    arguments:
    - path
    args:
    - '{path}'
    record:
      class: ChecksumRecord
      parent: Document
joins:
- question: Which documents carry which checksums?
  connectors:
  - tunnel-manager
  - adguard-home-agent
  keys: the checksum identifier and the document identifier
  owl: describedBy joins ChecksumRecord onto core:Document
  shacl: every checksum record names the documents it is joined to
  uql: MATCH (a:ChecksumRecord)-[:describedBy]->(b:Document) RETURN a.id, b.id
  properties:
  - name: describedBy
    domain: ChecksumRecord
    range: Document
- question: Which concepts relate to which checksums?
  connectors:
  - adguard-home-agent
  - agfields-mcp
  keys: the checksum identifier and the concept identifier
  owl: relatedTo joins ChecksumRecord onto core:Concept
  shacl: every checksum record names the concepts it is joined to
  uql: MATCH (a:ChecksumRecord)-[:relatedTo]->(b:Concept) RETURN a.id, b.id
  properties:
  - name: relatedTo
    domain: ChecksumRecord
    range: Concept
- question: Which events concern which checksums?
  connectors:
  - agfields-mcp
  - tunnel-manager
  keys: the checksum identifier and the event identifier
  owl: occurredAt joins ChecksumRecord onto core:Event
  shacl: every checksum record names the events it is joined to
  uql: MATCH (a:ChecksumRecord)-[:occurredAt]->(b:Event) RETURN a.id, b.id
  properties:
  - name: occurredAt
    domain: ChecksumRecord
    range: Event
"""
