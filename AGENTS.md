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
