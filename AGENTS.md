# AGENTS.md — iris

## What iris is

**iris** is a sovereign, read-only **agent-context layer**: a small core that **federates** the context
sources you already trust — a knowledge base, a repository/asset registry, and more — and **serves** a
unified view of them to AI agents through a CLI and an MCP adapter.

Thesis: **federation of sovereign canonicals + bridges by resolved identity** — integral by federation, not
by a totalizing store. iris **owns no data**: it reads each source through that source's own interface and
composes the results. No write path exists anywhere (read-only by construction).

Named for Iris — the messenger goddess and the rainbow that bridges realms: federation-by-bridges and
context delivery in one symbol.

## Language

Project language is **English** by default — code, comments, CLI help, docs, and commit messages.

## Domain model

The durable domain — ubiquitous language, the seam rule, and cross-feature invariants — lives in
`docs/domain.md` (per-effort acceptance stays in each effort's frozen Spec, never copied there).

throughline: domain-glossary

<!-- floor block vendored below; never edit inside it, extend below the closing marker -->

<!-- Operational floor, trimmed 2026-12-02 from the agent-kit block: the rungs that met their verdict left it
     (session isolation in a worktree and issue-first live in the global instructions; staging, merge and
     destructive-act rules are delivered at the act by the guards plugin; review before land stays with the
     land-gate CI where a repo runs one). What stays leaves with the backlog unit (capture sweep). -->
## Working norm (operational floor)

- **Cycle-close capture sweep.** <!-- rung:cycle-close-capture-sweep --> An error, gap, drift, or optimization candidate detected MID-flow
  appends ONE line, at detection, to the session findings ledger — `.throughline/dossiers/session-findings-<slug>.md`
  in the working worktree (a worktree-less or in-place session → the same path at the repo root):
  create the directory if absent and keep it gitignored (a
  `.throughline/.gitignore` carrying `/dossiers/`); it is a CONVENTION, not a tool dependency — with no
  throughline install, any gitignored session-notes file serves the same role. A line is owed when the
  finding is not already tracked and outlives the session or names a class — one you fixed in-flow too,
  marked fixed with the fix named — so the close sweep reads a FILE, never working memory. Before removing the
  session worktree, sweep the ledger's lines to their dispositions (or copy the file out) — a bare
  worktree removal deletes it. At the close of ANY session — a landing cycle OR a
  landing-free analysis/review/hygiene pass that lands nothing — sweep the ledger PLUS any follow-ups, drifts, and gaps recalled at close (the ledger augments the
  sweep's feed, it never bars a late entry) and
  dispose each **per item, to a durable surface**: enumerate each surfaced follow-up (an odd-class one — a
  one-off "run `X`" mechanical step — counts too) and name where it durably lands (fixed in this cycle,
  naming the fix; a filed tracker item; or a recorded reason it needs none), never swallowed — whether or
  not the session lands. A **break** (code the change lands that fails) is disposed by its land-gate record
  (`land_gate.py breaks` in a throughline install), never by a filed item alone. Two things are never "fixed": a finding whose fix is still an open choice, and a
  change to how an agent judges (a prompt, skill, or instruction edit) not yet verified to behave as
  intended — file those. Fixing one instance of a wider class is fixed AND filed for the class. An **aggregate** "all
  handled" and a mention in **chat, an ephemeral close summary, or un-attested prose** are NOT durable
  dispositions: reasoning over the class lets an odd-class item slip and land nowhere. **Nor does your
  agent harness's own memory/notes store suffice** — it is the hardest of these to see, because unlike the
  others it genuinely persists and may be loaded automatically, which is exactly why it reads as a
  disposition. It lives outside the repo — unversioned, absent from any diff or review — so a finding
  disposed only there discharges nothing this floor can verify. Write it there as **well** if your harness
  offers one; it does not stand **instead** of a durable surface. **A finding that is a rule or a method —
  not a fact about this repo's own state — is written to its durable home in the cycle that finds it** (a
  doc or guideline in this repo, or a section you add below this block's closing marker); that write is its
  "fixed in this cycle" disposition (so the two never-fixed cases above still bind), and the store entry
  for it is a pointer to that home, never the only copy, because promoting it later is a step nobody
  schedules. A landing cycle records each where the change lands; a landing-free pass writes no home — it
  files the finding, or records it in the pass's own output.

