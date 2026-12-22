"""FastMCP adapter — the same federation core, exposed over MCP (read-only).

The tools/resource return the SAME federated data the CLI prints, off the same
``federate()`` core. stdio transport, zero-infra. Version of the MCP SDK is pinned
in pyproject (``fastmcp>=2,<3``) against API churn.
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict

from fastmcp import FastMCP

import iris.sources  # noqa: F401  (registers the built-in sources)
from iris._present import assemble_context, inbound_context, normalize_context_args
from iris.config import Config, active_config
from iris.core.compose import compose_referenced_nodes, is_gate_marked
from iris.core.federation import federate
from iris.core.source import KIND_CHAIN, KIND_HITS, KIND_NODES, Query
from iris.sources._repos import parse_key
from iris.telemetry import log_request

mcp = FastMCP("iris")


def _source_names(config: Config) -> list[str]:
    return [spec.name for spec in config.sources]


@mcp.tool()
def ground(query: str) -> list[dict]:
    """Ground a query across federated sources (read-only)."""
    config = active_config()
    result = federate(config, Query(text=query, kinds=frozenset({KIND_HITS})))
    log_request("ground", query, hits=len(result.hits), nodes=0, sources=_source_names(config))
    return [asdict(hit) for hit in result.hits]


@mcp.tool()
def repos(tag: str | None = None) -> list[dict]:
    """List repos with tags/roles, optionally filtered by tag (read-only).

    A repo's tags include the system (cluster) its descriptor declares and the tag words of its registry
    entry, so ``tag`` takes a cluster name or any registry tag word.
    """
    config = active_config()
    result = federate(config, Query(tag=tag, kinds=frozenset({KIND_NODES})))
    nodes = [n for n in result.nodes if n.kind == "repo"]
    if tag:
        nodes = [n for n in nodes if tag in n.tags]
    log_request("repos", tag or "", hits=0, nodes=len(nodes), sources=_source_names(config))
    return [asdict(node) for node in nodes]


@mcp.tool()
def context(task: str | None = None, repos: list[str] | None = None) -> dict:
    """Assemble scoped repos ⋈ their open issues AND the tasks that reference them, plus grounding,
    off the SAME composer the CLI uses (read-only). Pass ``repos`` to restrict the composed repo set
    explicitly (overrides ``<repo>#<n>`` refs in ``task``); omitting both ``repos`` and ``<repo>#<n>``
    returns grounding only. At least one of ``task`` or ``repos`` is required."""
    try:
        clean_task, explicit = normalize_context_args(task, repos)
    except ValueError as exc:
        return {"error": str(exc)}
    config = active_config()
    scoped = assemble_context(config, clean_task, explicit, federate)
    log_request(
        "context",
        clean_task,
        hits=len(scoped.hits),
        nodes=len(scoped.repos),
        sources=_source_names(config),
        extra=scoped.telemetry_extra or None,
    )
    return {
        "repos": [
            {
                "repo": asdict(rw.repo),
                "issues": [asdict(i) for i in rw.issues],
                "tasks": [asdict(t) for t in rw.tasks],
            }
            for rw in scoped.repos
        ],
        "unmatched": [asdict(i) for i in scoped.unmatched],
        "unmatched_tasks": [asdict(t) for t in scoped.unmatched_tasks],
        "grounding": [asdict(hit) for hit in scoped.hits],
        "notes": scoped.notes,
    }


@mcp.tool()
def chain(item: str) -> dict:
    """Resolve a work item's cross-repo dependency chain in one shot, off the SAME composer the CLI
    uses (read-only). Parses the item's `<repo>#<n>` / `^<anchor>` refs, fetches each referenced node's
    LIVE state across repos, and marks the OPEN ones as data-derived candidate blockers; the consumer
    judges the actual blocker. Unresolved refs are returned as UNKNOWN, never as clear."""
    config = active_config()
    result = federate(config, Query(text=item, kinds=frozenset({KIND_CHAIN})))
    composed = compose_referenced_nodes(item, result)
    skip_ids = {id(n) for n in composed.blocker_candidates} | {id(n) for n in composed.state_unknown}
    log_request(
        "chain",
        item,
        hits=0,
        nodes=len(composed.resolved),
        sources=_source_names(config),
        extra={
            "blocker_candidates": len(composed.blocker_candidates),
            "unresolved": len(composed.unresolved),
            "state_unknown": len(composed.state_unknown),
        },
    )
    return {
        "item": composed.item,
        "blocker_candidates": [
            {**asdict(n), "gate_marked": is_gate_marked(n)} for n in composed.blocker_candidates
        ],
        "resolved_non_blocking": [
            asdict(n) for n in composed.resolved if id(n) not in skip_ids
        ],
        # TWO distinct UNKNOWN faces — a consumer must never read an empty blocker list as 'clear'
        # while EITHER is non-empty (the failure-mode guard, in parity with the CLI): refs that could
        # not be resolved at all, and refs resolved but whose state was undetermined.
        "unknown_unresolved": list(composed.unresolved),
        "unknown_state": [asdict(n) for n in composed.state_unknown],
        "notes": composed.notes,
    }


@mcp.tool()
def inbound(key: str) -> dict:
    """Show what cites one item (`<repo>#<n>` or `^<anchor>`), joined to its live state, off the SAME
    composer the CLI uses (read-only). `unknown` names every source that could not be read — a consumer
    must never read empty `tasks`/`citations` as 'nothing cites it' while `unknown` is non-empty, and an
    absence covers only the `searched` sources — never what `not_covered` lists. The `item` carries `state`
    (`open`, `closed`, `done`, or `unknown` when it has no state in its kind's vocabulary), and so does each
    task: `open`, `done`, or `unknown` (no task list resolved it, or its state is outside `open|done`)."""
    if parse_key(key) is None:
        return {"error": f"invalid key {key!r}: expected exactly one `<repo>#<n>` or `^<anchor>`"}
    config = active_config()
    composed = inbound_context(config, key, federate)
    log_request(
        "inbound",
        key,
        hits=0,
        nodes=len(composed.tasks) + len(composed.citations),
        sources=_source_names(config),
        extra={"unknown": len(composed.unknown)},
    )
    return {
        "key": composed.key,
        "item": {**asdict(composed.item), "state": composed.item_state} if composed.item is not None else None,
        "tasks": [{**asdict(n), "state": composed.task_states.get(n.id, "unknown")} for n in composed.tasks],
        "citations": [asdict(n) for n in composed.citations],
        "unknown": list(composed.unknown),
        "notes": composed.notes,
        "searched": list(composed.searched),
        "not_covered": list(composed.not_covered),
    }


@mcp.resource("iris://nodes")
def nodes() -> list[dict]:
    """All federated nodes (read-only enumerable)."""
    result = federate(active_config(), Query(kinds=frozenset({KIND_NODES})))
    return [asdict(node) for node in result.nodes]


def tool_names() -> list[str]:
    """Registered tool names — used by the read-only guard (SP-T6)."""
    return list(asyncio.run(mcp.get_tools()).keys())


def main() -> None:
    """Run the MCP server over stdio."""
    mcp.run()
