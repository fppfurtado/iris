# Domain Model — iris (sovereign agent-context layer)

Source of the ubiquitous vocabulary, aggregates, and **durable domain rules**. The truth of *what always
holds in the domain* — distinct from an effort's frozen Spec, which carries *what we were authorized to
build in that effort* (per-effort acceptance does NOT live here).

## Domain overview

iris is a read-only layer that **federates** context from several sovereign canonicals (a repo registry, a
knowledge base, …) and **composes** them into one uniform, cross-harness read surface (a CLI and an MCP
server). It owns transport and cross-source composition; it never owns a source's data or re-implements a
source's within-source logic. Global premise: **every read is non-mutating** — iris models its inputs as
frozen value objects and exposes no write path to any source.

## Ubiquitous language

### Source
- **Definition:** a read-only adapter that maps one sovereign canonical into iris's normalized model,
  implementing the `Source` protocol (`name`, `produces`, `read(Query)`).
- **Relations:** registered by `type` in the `Registry`; read by `Federation`. Owns its within-source read
  and resolution; never the cross-source composition.

### Federation
- **Definition:** reading every declared source independently and concatenating the results, with per-source
  isolation (a failing source becomes a note, not a crash).
- **Relations:** fan-out over `Source`s; produces a `FederationResult`. Distinct from Composition.

### Composition
- **Definition:** deriving a joined, cross-source unit from the federated results (e.g. `repo ⋈ open-issues`,
  `repo ⋈ referencing-tasks`, `item ⋈ referenced-nodes`, `item ⋈ citing-records`) — the value iris adds over
  calling each source directly.
- **Relations:** operates on a `FederationResult`; the seam rule (BR01) assigns it to iris, not to any source.
- **Aliases/Synonyms:** the seam; cross-source join.

### ReferencedChain
- **Definition:** the `item ⋈ referenced-nodes` composition (F6-mínimo, iris#43): the live state of the
  SPECIFIC nodes a work item's prose references (`<repo>#<n>` issues across repos + `^<id>` anchors),
  with the OPEN ones marked as data-derived candidate blockers. It has TWO unknown faces, both surfaced
  as UNKNOWN and never as clear (the failure-mode guard): `unresolved` (a ref that resolved to no node)
  and `state_unknown` (a resolved node with no state in its kind's closed vocabulary — no role, or a value
  outside it) — "nothing blocks" holds only when both are empty.
- **Relations:** the referencing edge (an item *references* a node) is realized STRUCTURALLY by chain
  membership, not stored as a `Relation` — the referencing item has no persisted node identity to be a
  relation's `from_`. The identity match is still by resolved id (BR06: `<slug>#<n>` / `^<id>`).

### InboundContext
- **Definition:** the `item ⋈ citing-records` composition (iris#38 part 3) — the records in other sources
  that cite one item by its parsed identity, joined to the item's live state; a degraded source is unknown,
  never "no citations".
- **Relations:** the item is keyed by one `<repo>#<n>` or `^<id>` (BR06). Its live state comes from the
  `chain` reads. The citing records, tasks included, are the ones the store's inbound read returns (the
  store resolves which of its records cite the key, BR01); iris reads only each citing task's state, by
  anchor, through the `chain` read. The result also names the sources it searched and what none searches,
  so an absence is never read beyond them.

### Node
- **Definition:** a federated entity — a repo, a resource, a system, a concept, an issue — with `id`, `kind`,
  `title`, `tags`, `roles`, `source`, and `attrs` (the source facts a composition needs beyond display, e.g.
  a repo's local path and forge slug). A `scope` node is not an entity: it records whether one dimension of
  a universe read (the registry, a root, a forge org) was read, so an unread dimension is never taken for
  an empty one.
- **Relations:** the graph vertex; linked by `Relation`.

### Relation
- **Definition:** a directed edge between two nodes (`from_`, `type`, `to`), keyed by node identity.
- **Relations:** the graph edge; the carrier of a Composition's join (e.g. `has-open-issue`).

### GroundHit
- **Definition:** a grounding excerpt with provenance (`ref`, `excerpt`, `trust`, `age`) from a knowledge
  source.
- **Relations:** the `hits` result-kind; consumed by `ground`.

### Kind
- **Definition:** a result-kind label declaring what a source emits / a caller consumes (`nodes`, `hits`,
  `chain`, `universe`, `inbound`). `chain` = the live state of the SPECIFIC nodes an item references (issues
  incl. closed, anchors incl. done), distinct from `nodes` (a repo's open satellites). `universe` = every
  repo a source can see beyond the registry (see Universe). `inbound` = the records that CITE one item (see
  InboundContext) — the reverse direction of `chain`.
- **Relations:** drives kind-aware federation (BR07) — a source producing none of a query's kinds is skipped.

### Identity
- **Definition:** the key by which an entity is matched ACROSS sources for a Composition. For the `context`,
  `chain` and `inbound` joins, a repo's **forge name** — the last segment of the forge slug of its `origin`
  (or of its registry clone URL) — derived identically by every source from the shared sovereign repo
  registry; an entry with no forge slug falls back to its checkout basename, and a name two registry entries
  would take is ambiguous (taken by neither, reported, refs to it unresolved). It is the name the other
  stores cite a repo by. For the membership check, a repo's full forge slug `<host>/<path>` (see Member),
  since a name is not unique once on-disk roots and forges join the universe.
- **Relations:** mediates cross-context joining (BR06). A *declared* cross-store identity protocol beyond the
  shared derivation is an open domain question (Brief F6).

### Repo
- **Parent:** Node (`kind="repo"`).
- **Definition:** a repository entity, identified by its forge name (see Identity). Its origin is the repo registry,
  or — in a universe read only — a checkout under an on-disk root or a forge org's listing. Its `tags` are
  what its descriptor declares — `metadata.tags` and the system it belongs to (`spec.system`) — followed by
  the tag words of its registry entry; the descriptor states which system a repo belongs to, the registry
  words are the registry owner's own labels.

### Resource
- **Parent:** Node (`kind="resource"`).
- **Definition:** a non-code entity (an account, a database, a shared secret…) declared as a
  `kind: Resource` document in a repo's descriptor, and hosted by that repo (`hosted-by` Relation). A shared
  Resource is declared at both ends: each consumer declares its dependency on it, and the Resource lists its
  consumers back; the two must agree.

### Member
- **Definition:** a repo whose local checkout carries a descriptor (`catalog-info.yaml`) — membership IS
  having a descriptor. A repo the forge reports archived is not a live member. Members are matched by forge
  slug (`<host>/<path>`), not by checkout basename.

### Universe
- **Definition:** the union of the repo registry, the checkouts under the configured on-disk roots and the
  forge orgs' repo listings — read only for a `universe`-kind query (`iris check`).

### Drift
- **Definition:** a divergence between membership and its declarations, from the closed set of drift kinds
  fixed by the Spec `constellation-membership-check` (by reference; not restated here).

### Exclusion list
- **Definition:** the `[check.exclude]` table — repos knowingly NOT members, each keyed by slug with a
  non-empty reason.

### Mirror
- **Definition:** a human-maintained list of member names outside iris that must match membership,
  declared in `[[check.mirrors]]` with a pattern that extracts the listed names.

### Context scope
- **Definition:** the repos a `context` read composes: the repos it names explicitly (`--repo` / `repos`),
  else the repos its text cites by `<repo>#<n>`; a bare repo name is not a citation. Issues and tasks are
  shown only for that scope, and so are identity misses (the request log keeps their whole counts), and a known repo in scope is shown even with
  no issue or task. A read with no scope composes no repos: it returns grounding only.

### Issue
- **Parent:** Node (`kind="issue"`).
- **Definition:** a tracker issue from a forge (gh/glab). In a `context` read only OPEN issues are
  modeled, bound to a repo by a `has-open-issue` Relation. In a `chain` read (F6-mínimo, iris#43) a
  SPECIFICALLY-REFERENCED issue is modeled regardless of state, carrying its lifecycle state
  (`roles=["open"]` | `["closed"]`) — closed matters there (a discharged gate in a dependency chain). The
  vocabulary is closed: the tracker maps each forge's state words to `open` / `closed` (its `states` table),
  and any other value is an unknown state, never a discharged one.

### Task
- **Parent:** Node (`kind="task"`).
- **Definition:** a task-list item (a GTD/next-action) from a knowledge base. In a `context` read only
  OPEN tasks are modeled, bound to each repo they name by a `has-task` Relation — repo linkage is not a
  store field but derived from the `<repo>#<number>` references in the task's text (BR06: identity, not a
  carried key); a task naming no repo stays outside the join. In a `chain` read a SPECIFICALLY-REFERENCED
  anchor (`^<id>`) is resolved regardless of state, carrying its lifecycle state (`roles=["open"]` |
  `["done"]`); the vocabulary is closed — any other value is an unknown state, never a discharged one. In an `inbound` read a task is one the store's inbound read names as citing the key; its
  list state comes from the `chain` read, and it is never the item itself.

### Citation
- **Parent:** Node (`kind="citation"`).
- **Definition:** a record a knowledge source returns as citing an item (a journal block, a note),
  identified by the store's own locator and carrying the link type in `roles`. Which records cite the item
  is the store's within-source resolution (BR01): iris passes the key through and does not re-match them.

## Aggregates and Entities

This domain has **no mutable aggregate / consistency boundary**: iris's model types are frozen, read-only
value objects (it never mutates a source, only reads and composes). The nearest structural wholes are the
`FederationResult` (the concatenated fan-out) and a composed `repo ⋈ open-issues` unit — both *derived on
read*, never persisted, so neither owns an invariant a write could violate. Name an aggregate here only if a
future capability introduces mutable, transactionally-consistent state (none exists today).

## Invariants and business rules (DURABLE)

Stable rules that hold across **all** features — domain knowledge, not derivable from a Spec.

- **BR01 (the seam rule / R1):** iris owns (a) the uniform cross-harness transport (MCP + CLI) and (b) the
  cross-source composition/federation; each source owns its data and its within-source reads/resolution. iris
  RE-EXPOSES a source read (transport) and COMPOSES across sources — it never re-implements a source's logic.
- **BR02 (source-agnostic adapters):** every source adapter is source-agnostic/public by construction — it
  names no private instance (store, org, host); the concrete instance lives only in private config
  (`sources.toml`). Verifiable by reading the adapter code.
- **BR03 (read-only):** iris only reads and composes; no source exposes a write path.
- **BR04 (per-source isolation):** a source that raises or reports failure contributes a note and degrades
  gracefully; one failing source never sinks the federation.
- **BR05 (converge, not sum N+1):** the layer absorbs / derives / federates; it does not duplicate the read
  of a canonical. A surface that only re-exposes a single source's read does not reduce surfaces-to-trust —
  its cost is justified only when composition across >1 source earns it.
- **BR06 (identity-mediated cross-context):** cross-context joining is mediated by resolved identity, never by
  positional or incidental coincidence.
- **BR07 (kind-aware federation):** a query declares the result-kinds it will consume; a source that produces
  none of them is skipped (no wasted read of a discarded result).

> **The line (do not re-own the Spec).** PER-EFFORT acceptance — the EARS conditions of ONE feature — lives
> in that effort's frozen Spec, never copied here. This doc = domain truth; the Spec = what we were
> authorized to build now.
