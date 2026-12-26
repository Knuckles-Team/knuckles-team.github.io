"""Name the agent that does each step of a use case (ORG-CATALOGUE-R047).

A person who writes a case names the agents that matter to them. Every other step that calls a tool of
a connector gets the agent of that connector that lists the tool, so that a case always says who does the
work, the agent's page lists the case, and a run can be checked against it. A name written by hand wins.
"""

from __future__ import annotations

import json

from sources import Sources


def _agents(sources: Sources, repo: str) -> dict[str, tuple[set[str], bool]]:
    """Each agent of a connector with the tools it lists, and whether it is released."""
    source = sources.repo(repo)
    if not source.exists:
        return {}
    released = source.release.prompts() if source.release.exists() else {}
    found = {}
    for stem, prompt in source.main.prompts().items():
        if prompt["is_agent"]:
            text = (source.main.root / prompt["path"]).read_text(encoding="utf-8")
            listed = (json.loads(text).get("agent") or {}).get("tools") or []
            tools = {t for t in listed if isinstance(t, str)}
            found[f"{repo}/prompts/{stem}"] = (tools, stem in released)
    return found


def assign(doc: dict, sources: Sources) -> None:
    """Fill the agent of each tool step that names none; a second call changes nothing."""
    known: dict[str, dict[str, tuple[set[str], bool]]] = {}
    for case in doc["use_cases"]:
        named = case.setdefault("agents", [])
        open_steps: dict[str, list[dict]] = {}
        for step in case["steps"]:
            if step.get("connector") and step.get("tool") and not step.get("agent"):
                open_steps.setdefault(step["connector"], []).append(step)
        for repo, steps in open_steps.items():
            agents = known.setdefault(repo, _agents(sources, repo))
            while steps:
                best = max(
                    agents,
                    key=lambda ref: (
                        sum(s["tool"] in agents[ref][0] for s in steps),
                        ref in named,
                        agents[ref][1],
                        -len(agents[ref][0]),
                        ref,
                    ),
                    default=None,
                )
                done = [s for s in steps if best and s["tool"] in agents[best][0]]
                if not done:
                    break  # no agent of the connector lists the tool
                for step in done:
                    step["agent"] = best
                if best not in named:
                    named.append(best)
                steps = [s for s in steps if s not in done]
