"""Presentation-layer scoping and orchestration shared by the CLI and the MCP adapter.

Keeping context and inbound orchestration here guarantees parity by construction (no drift between CLI
text and MCP dicts).

For ``context`` (iris#38, iris#88): the composer (``compose_repo_issues``) keeps the FULL repo roster and
full unmatched sets (used by ``earn-datum`` and F6 telemetry); deciding which repos and identity misses to
display for a query is a presentation concern:

- **explicit ``--repo`` / ``repos`` takes precedence** over ``<repo>#<n>`` references parsed from ``task``.
- **empty scope ⇒ grounding only (BR07)** — when neither explicit repos nor ``<repo>#<n>`` refs are given,
  ``KIND_NODES`` is skipped completely (no constellation/tasks/tracker reads and no unscoped repo dump).
- **blank ``task`` ⇒ nodes only (BR07)** — when ``--repo`` is given with no task text, ``KIND_HITS`` is
  skipped so grounding sources are never invoked with an empty ``{query}``.
- **scoped repos stay visible even with 0 satellites** — a known repo in scope always renders (carrying
  its tags/roles), while an explicit ``--repo`` absent from a healthy constellation emits a loud note
  (suppressed when the name is already reported ambiguous or when no healthy constellation was read).
- **unmatched issues/tasks are scoped for display** — off-scope misses do not leak into a scoped read,
  while full F6 unmatched counts stay in telemetry whenever ``KIND_NODES`` runs.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Callable

from iris.core.compose import (
    ComposedRepo,
    Composition,
    InboundContext,
    compose_inbound,
    compose_repo_issues,
)
from iris.core.federation import FederationResult
from iris.core.model import GroundHit, Node
from iris.core.registry import DEFAULT, Registry
from iris.core.source import KIND_CHAIN, KIND_HITS, KIND_INBOUND, KIND_NODES, Query
from iris.sources._repos import repo_refs

_HAS_OPEN_ISSUE = "has-open-issue"
_HAS_TASK = "has-task"


@dataclass(frozen=True)
class ScopedContext:
    """The ``iris context`` read, scoped for display — shared by the CLI and the MCP adapter."""

    repos: list[ComposedRepo] = field(default_factory=list)
    unmatched: list[Node] = field(default_factory=list)
    unmatched_tasks: list[Node] = field(default_factory=list)
    hits: list[GroundHit] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    telemetry_extra: dict[str, object] = field(default_factory=dict)


def _validate_repos_sequence(repos: Sequence[str]) -> list[str]:
    """Validate that ``repos`` is a non-string sequence of ``str`` items."""
    if isinstance(repos, (str, bytes, bytearray)):
        raise TypeError("repos must be a sequence of repo names, not a single string")
    items: list[str] = []
    for raw in repos:
        if not isinstance(raw, str):
            raise TypeError(f"repo name must be str, got {type(raw).__name__}")
        items.append(raw)
    return items


def normalize_context_args(
    task: str | None = "", repos: Sequence[str] | None = None
) -> tuple[str, tuple[str, ...]]:
    """Validate and normalise ``context`` inputs. Raises ``ValueError`` on invalid arguments.

    Strips whitespace on repo names, rejects any blank entry, deduplicates preserving first-seen order,
    and requires at least a non-blank ``task`` or one repo. Rejects a bare ``str``/``bytes``/``bytearray``
    or non-``str`` element passed as ``repos`` with ``TypeError``.
    """
    cleaned_repos: list[str] = []
    if repos is not None:
        for raw in _validate_repos_sequence(repos):
            name = raw.strip()
            if not name:
                raise ValueError("repo name cannot be blank")
            cleaned_repos.append(name)
    explicit = tuple(dict.fromkeys(cleaned_repos))
    raw_task = task or ""
    if not raw_task.strip() and not explicit:
        raise ValueError("expected a task query, at least one repo, or both")
    return raw_task if raw_task.strip() else "", explicit


def relevant_repos(
    composition: Composition, task: str, repos: Sequence[str] = ()
) -> list[ComposedRepo]:
    """The composed repos worth displaying for ``task`` / ``repos`` — restricted to the active scope."""
    validated = _validate_repos_sequence(repos)
    scope = set(validated) if validated else set(repo_refs(task))
    if not scope:
        return []
    return [rw for rw in composition.repos if rw.repo.id in scope]


def _scoped_unmatched(
    result: FederationResult,
    kind: str,
    rel_type: str,
    repo_ids: set[str],
    scope: set[str],
) -> tuple[list[Node], list[str]]:
    """Unmatched satellite nodes of ``kind`` whose relation identity is in ``scope`` (and not in ``repo_ids``)."""
    nodes_by_id = {n.id: n for n in result.nodes if n.kind == kind}
    matched_ids: list[str] = []
    misses: set[str] = set()
    for rel in result.relations:
        if (
            rel.type == rel_type
            and rel.from_ in scope
            and rel.from_ not in repo_ids
            and rel.to in nodes_by_id
        ):
            matched_ids.append(rel.to)
            misses.add(rel.from_)
    nodes = [nodes_by_id[nid] for nid in dict.fromkeys(matched_ids)]
    return nodes, sorted(misses)


def _unknown_repo_notes(
    config,
    explicit: tuple[str, ...],
    composed: Composition,
    result: FederationResult,
) -> list[str]:
    """Notes for explicit ``--repo`` names absent from a healthy constellation."""
    if not explicit:
        return []
    # Match Registry.resolve: an omitted `type` falls back to the source's section `name`.
    constellation_names = [
        spec.name for spec in config.sources if (spec.type or spec.name) == "constellation"
    ]
    if not constellation_names or any(name in result.degraded for name in constellation_names):
        return []
    repo_ids = {rw.repo.id for rw in composed.repos}
    ambiguous_names = {
        str(rw.repo.attrs["ambiguous_name"])
        for rw in composed.repos
        if rw.repo.attrs.get("ambiguous_name")
    }
    return [
        f"repo '{name}' not found in constellation"
        for name in explicit
        if name not in repo_ids and name not in ambiguous_names
    ]


def assemble_context(
    config,
    task: str | None,
    repos: Sequence[str] | None,
    federate: Callable[..., FederationResult],
) -> ScopedContext:
    """Run the ``iris context`` read and scope it for presentation (CLI and MCP parity)."""
    clean_task, explicit = normalize_context_args(task, repos)
    scope = set(explicit) if explicit else set(repo_refs(clean_task))
    kinds: set[str] = set()
    if scope:
        kinds.add(KIND_NODES)
    if clean_task:
        kinds.add(KIND_HITS)

    result = federate(
        config,
        Query(text=clean_task, kinds=frozenset(kinds), repos=explicit),
    )

    if KIND_NODES not in kinds:
        return ScopedContext(hits=list(result.hits), notes=list(result.notes))

    composed = compose_repo_issues(result)
    scoped_repos = relevant_repos(composed, clean_task, explicit)
    repo_ids = {rw.repo.id for rw in composed.repos}

    unmatched, issue_misses = _scoped_unmatched(result, "issue", _HAS_OPEN_ISSUE, repo_ids, scope)
    unmatched_tasks, task_misses = _scoped_unmatched(result, "task", _HAS_TASK, repo_ids, scope)

    notes = list(result.notes)
    if unmatched:
        notes.append(
            f"unmatched: {len(unmatched)} open issue(s) for {len(issue_misses)} identity(ies) with no repo "
            f"node ({', '.join(issue_misses)}) — identity-miss (Brief F6)"
        )
    if unmatched_tasks:
        notes.append(
            f"unmatched: {len(unmatched_tasks)} task(s) reference {len(task_misses)} repo(s) outside the "
            f"constellation ({', '.join(task_misses)})"
        )
    notes.extend(_unknown_repo_notes(config, explicit, composed, result))

    # Full F6 identity-miss counts stay in telemetry even when display is scoped.
    extra: dict[str, object] = {
        "unmatched_issues": len(composed.unmatched),
        "unmatched_tasks": len(composed.unmatched_tasks),
    }
    if explicit:
        extra["repos"] = list(explicit)

    return ScopedContext(
        repos=scoped_repos,
        unmatched=unmatched,
        unmatched_tasks=unmatched_tasks,
        hits=list(result.hits),
        notes=notes,
        telemetry_extra=extra,
    )


def inbound_sources(config, registry: Registry = DEFAULT) -> list[str]:
    """The names of the configured sources that read ``inbound`` (their ``produces`` contains it)."""
    return [
        source.name
        for source in registry.resolve(config)
        if KIND_INBOUND in (getattr(source, "produces", None) or frozenset())
    ]


def inbound_context(
    config, key: str, federate: Callable[..., FederationResult], registry: Registry = DEFAULT
) -> InboundContext:
    """The ``iris inbound`` read, shared by the CLI and the MCP adapter (parity by construction).

    Three passes (Spec v2): the item's live state (``chain`` on the key), the records citing it
    (``inbound`` on the key — the store names the citing tasks by anchor), and, only when ≥1 task cites
    it, the state of those tasks (``chain`` on their anchors). ``federate`` is passed in so each surface
    keeps its own seam; ``registry`` is the one every pass AND ``searched`` resolve against, so the sources
    named as searched are the sources read.
    """
    state = federate(config, Query(text=key, kinds=frozenset({KIND_CHAIN})), registry)
    citing = federate(config, Query(text=key, kinds=frozenset({KIND_INBOUND})), registry)
    anchors = list(dict.fromkeys(n.id for n in citing.nodes if n.kind == "task"))
    task_state = None
    if anchors:
        text = " ".join(f"^{anchor}" for anchor in anchors)
        task_state = federate(config, Query(text=text, kinds=frozenset({KIND_CHAIN})), registry)
    return compose_inbound(key, state, citing, task_state, searched=inbound_sources(config, registry))
