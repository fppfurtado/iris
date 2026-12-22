# iris

**Sovereign, read-only agent-context layer.** A small core that **federates** the context sources you
already trust — a knowledge base, a repo/asset registry, and more — and **serves** a unified view of them
to AI agents through a **CLI** and an **MCP** adapter.

Thesis: *federation of sovereign canonicals + bridges by resolved identity* — integral **by federation, not
by a totalizing store**. iris **owns no data**: it reads each source through that source's own interface and
composes the results. **No write path exists anywhere** — read-only by construction.

Named for Iris — the messenger goddess and the rainbow that bridges realms: federation-by-bridges and
context delivery in one symbol.

## Why

Your context already lives in tools you trust — a notes/knowledge base, a repository manifest, a service
catalog. Copying it into yet another store creates a second source of truth that drifts and locks you in.
iris instead reads each canonical **in place**, through its own read interface, and presents one federated
view. Sovereignty (you keep your data where it is), portability (each source stays independently usable),
and programmatic access (CLI + MCP) are load-bearing, not afterthoughts.

## Install

Requires Python **3.11+**. iris ships two console scripts — `iris` (CLI) and `iris-mcp` (MCP server).

iris is not yet published to a package index, so install from a checkout:

```sh
git clone <this-repo> && cd iris

uv tool install .             # with uv (recommended)
# or
pip install .                # with pip
```

For development, `uv` installs the `dev` dependency group (pytest, a pinned ruff) by default:

```sh
uv sync
uv run iris --help
uv run pytest
uv run ruff check
```

## Configure — `sources.toml`

iris reads a **`sources.toml`** that declares which sources are active and their per-source options.
Federation reads **only** the declared sources, in order; adding or removing a source is a local edit to
this file (plus one source module for a genuinely new source *type*) — no other module is touched.

Copy the example and adapt it:

```sh
cp sources.example.toml sources.toml          # project-local, gitignored
# or place it at ~/.config/iris/sources.toml   # user-level default
```

### Config discovery

`iris` and `iris-mcp` find the active `sources.toml` so they run from any directory. Precedence,
**most-specific first**:

| # | Location | Purpose |
|---|----------|---------|
| 1 | **`IRIS_CONFIG`** env var | Explicit override — used verbatim; errors if it points nowhere (you asked for that path). |
| 2 | **`./sources.toml`** | Project-local config in the current directory. |
| 3 | **`$XDG_CONFIG_HOME/iris/sources.toml`** (default `~/.config/iris/sources.toml`) | User-level default. |

If none exists, iris errors listing the searched locations. Set `IRIS_CONFIG` or create one of the paths.

### Declaring sources

Each `[sources.<name>]` table declares one source instance. `type` selects the implementation (the registry
maps `type` → factory); the remaining keys are that type's options. Five source types ship built-in:

| type | reads | serves |
|---|---|---|
| `constellation` | an `mr` manifest + Backstage `catalog-info.yaml` files (repos, resources, relations; a repo's tags are its descriptor's `metadata.tags` and `spec.system` plus the words of its manifest section's `tags =` line); on-disk `roots` for `check` | all commands |
| `cli-json` | any CLI that emits JSON, mapped into grounding hits; with an `inbound` table, the records (and tasks) citing an item | `ground`, `context`, `inbound` |
| `tracker` | open issues per repo from a forge CLI (`gh`/`glab`), and a referenced issue's state | `context`, `chain`, `inbound` |
| `tasks` | open (and done) task-list items from a knowledge base CLI; for `inbound`, the citing tasks' state | `context`, `chain`, `inbound` |
| `forge-repos` | the repo listing of each configured forge org | `check` |

The two most common, as an example:

```toml
# A repo/asset registry from an `mr` manifest + Backstage catalog-info.yaml files.
[sources.constellation]
type = "constellation"
# mrconfig = "~/.mrconfig"   # optional; realpath / symlink-aware

# A generic CLI-JSON source: shell out to ANY command that emits JSON and map its
# fields into the model — this is how you plug a knowledge base or notes tool that
# has a `--json` read, by config, with no code change.
[sources.notes]
type = "cli-json"
command = ["notes", "search", "{query}", "--json"]   # {query} substituted per call
items = "results"                                     # dotted path to the item list
[sources.notes.map]
ref = "id"                                            # dotted paths into each item
excerpt = "summary"
# trust = "meta.status"
# age = "meta.age_days"
# Optional: the records citing one item, for `iris inbound` ({key} = `<repo>#<n>` or `^<anchor>`).
[sources.notes.inbound]
command = ["notes", "backlinks", "{key}", "--json"]
items = ""                                            # "" = the top-level array
tasks = "lists/tasks.md#^"                            # a record under this prefix is a citing TASK (rest = its anchor)
# skip = ["drafts/"]                                  # drop records whose locator starts with a prefix
[sources.notes.inbound.map]
locator = "source"
type = "type"
```

See [`sources.example.toml`](sources.example.toml) for the annotated reference.

## Use — CLI

```sh
iris repos [--tag <tag>]      # list repos with their tags/roles (filter by a tag, a system/cluster name or a manifest tag word)
iris ground "<query>"         # ground a query across federated sources
iris context ["<task>"] [--repo <repo>]...  # assemble context for a task and/or repo(s)
iris chain "<item text>"      # resolve a work item's cross-repo dependency chain in one shot
iris inbound <key>            # what cites one item (<repo>#<n> or ^<anchor>), joined to its live state
iris check [--json]           # check constellation membership for drift (exit 0/1/2)
```

`chain` parses the `<repo>#<n>` and `^<anchor>` references in a work item's prose, fetches each
referenced node's **live state across the repos** (issues incl. closed, anchors incl. done), and
surfaces the OPEN ones as **candidate blockers** — you judge the actual blocker. Refs it cannot resolve
are shown as **UNKNOWN**, never folded into "clear":

```
## candidate blockers (OPEN — you judge the actual blocker)
  - ^dogfd1  review dogfood…  [gate]
  - iris#5  public flip
## resolved (not blocking)
  - iris#6  [closed]  min scrub
## unknown — could NOT resolve (not confirmed clear)
  - agent-kit#1464
```

`chain` needs the `tracker` source to declare a per-issue `view` command (fetching one issue by number
incl. its state) — at the top level or, for a registry that spans several forges, per host in a
`forges."<host>"` entry (with a `states` map when the forge's state words differ, e.g. glab's `opened`) — and, to resolve *done* anchors, the `tasks` source to declare a `done_command` — see
[`sources.example.toml`](sources.example.toml).

`inbound` is the reverse of `chain`: given ONE item key, it shows the item's live state and the records a
knowledge source returns as citing it — its tasks (open and done) among them. A source that could not be read
is listed under **unknown** and never folded into "no citations". Every result also says what it **searched**
and what it did **not search** (forge items citing the key; citations written as a URL or a bare `#<n>`), so
an empty result is never read as "nothing anywhere cites it":

```
## item
iris#34  [open]  Frame: database as a source
## tasks citing iris#34
^8g58ft  [open]  chase iris#34 in a session with a live case
## citations
journal/2026/2026-09-04.md#a-block  [refs]
## unknown
tracker
## searched
notes
## not searched
forge items citing the key (cross-forge fan-in)
citations written as a forge URL or a bare #<n> (outside identity)
```

`inbound` reads the item's state through the same `chain` reads, and the citations from a `cli-json` source
that declares an `inbound` table. The store decides which of its records cite the key, tasks included: a
record whose locator starts with the table's `tasks` prefix is a citing task, and iris reads only that task's
state (open/done, shown `[state unknown]` if not found) through the `tasks` source's `chain` read — see
[`sources.example.toml`](sources.example.toml). An invalid key exits **2**.

`context` **synthesizes** rather than juxtaposes: pass `--repo <name>` (repeatable; overrides `<repo>#<n>`
refs in `<task>`) or cite `<repo>#<n>` in `<task>` to restrict the composed repo set. For the repos in scope,
it joins each repo with its **open issues** (from `tracker`) and the standing **tasks** referencing it (from
`tasks`), alongside grounding on `<task>` (when non-empty). A topic-only query with neither `--repo` nor
`<repo>#<n>` skips the node sources and returns grounding only; omitting both `<task>` and `--repo` (or
passing a blank `--repo`) exits **2**:

```
## repos
meta-system  [meta]
  - meta-system#42  wire the new adapter
  - meta-system#47  pin the dependency
## grounding
…
```

### `check` — constellation membership and drift

`iris check` reads the whole repo **universe** — the registry (`mrconfig`), every checkout under the
constellation source's on-disk `roots`, and the repo listing of each org a `forge-repos` source names —
and reports **membership drift**. A repo is a **member** when its checkout carries a `catalog-info.yaml`;
a repo the forge reports archived is never a live member. Repos are matched by their **forge slug**
(`<host>/<path>`, from the checkout's `origin` remote), never by directory name. Knowingly non-member
repos go in the `[check.exclude]` table with a reason; human-maintained member lists can be declared as
`[[check.mirrors]]` and are checked against membership. Configuration: see
[`sources.example.toml`](sources.example.toml).

Drift kinds (a closed set):

| kind | fires when |
|---|---|
| `undeclared-member` | a local checkout has no descriptor and is neither excluded nor archived |
| `uncloned` | a live, non-excluded forge repo has no local checkout and no registry entry |
| `stale-remote` | a checkout's `origin` is on a forge org that was read, but the forge does not list it |
| `phantom` | a registry entry's path does not exist |
| `unregistered` | a member has no registry entry |
| `archived-registered` | an archived forge repo still has a registry entry |
| `archived-host` | a Resource's host repo is archived |
| `dangling-dependency` | a `dependsOn: resource:<x>` names no declared Resource |
| `one-end-only` | a Resource's consumers (`dependsOn`) differ from its `dependencyOf` list |
| `name-mismatch` | a member's descriptor `metadata.name` differs from its slug's name |
| `exclusion-invalid` | an exclusion has an empty reason, or names no repo in the universe |
| `exclusion-promoted` | an excluded repo's checkout carries a descriptor |
| `mirror-missing` | a live member is not listed in a mirror |
| `mirror-stale` | a mirror lists a name that is no live member |
| `duplicate-identity` | two local paths resolve to one slug |

Output is one `## <kind>` section per kind found, skipped dimensions on stderr (`# skipped: …`) and a
one-line summary; `--json` emits `{"drift": [...], "skipped": [...], "counts": {...}}`. Exit codes, for a
scheduler to act on:

- **0** — no drift, and every dimension ran;
- **1** — at least one drift item;
- **2** — no drift found, but a dimension was skipped (forge unreachable or not configured, no roots,
  an unreadable mirror) — never reported as clean.

The universe is read only by `check`: `repos`, `context` and `chain` never scan the roots or call the forge.

All commands are **read-only**. Diagnostic notes are printed to stderr (prefixed `#`), so stdout stays
clean for piping.

## Use — MCP

`iris-mcp` exposes the **same** federated data off the same core, over MCP (stdio transport, zero infra):

- tool **`ground(query)`** — ground a query across federated sources
- tool **`repos(tag?)`** — list repos with tags/roles; `tag` takes a descriptor tag, a system (cluster) name or a manifest tag word
- tool **`context(task?, repos?)`** — scoped repos ⋈ their open issues and referencing tasks, plus grounding when `task` is non-empty (the same composition and scoping the CLI renders; `repos` takes precedence over `<repo>#<n>` refs in `task`)
- tool **`chain(item)`** — a work item ⋈ its referenced nodes' live state, with candidate blockers and a distinct `unknown_unresolved` (the same composition the CLI renders)
- tool **`inbound(key)`** — one item's live state ⋈ the tasks and records that cite it, with a distinct `unknown`, plus `searched` and `not_covered`; each task carries `state` (`open` / `done` / `unknown`) (the same composition the CLI renders)
- resource **`iris://nodes`** — all federated nodes (read-only enumerable)

Point your MCP-capable agent at the `iris-mcp` command. Example client config:

```json
{
  "mcpServers": {
    "iris": { "command": "iris-mcp" }
  }
}
```

The MCP SDK is pinned (`fastmcp>=2,<3`) against upstream API churn.

## Read-only by construction

iris has **no write path** — not in the CLI, not in the MCP adapter, not in any source. Sources are read
through their own interfaces; iris composes, it never mutates. A guard test asserts the exposed MCP surface
stays read-only.

## Status

Phase 1 is **stdio-only** and ships the five built-in source types above. HTTP/remote MCP transport and
additional federated sources grow by validated need (tracked in the issue backlog).

## Development

This repo follows the [**throughline**](AGENTS.md) working discipline. Tests and lint:

```sh
uv run pytest
uv run ruff check
```
