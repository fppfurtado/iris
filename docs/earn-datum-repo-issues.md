# Earn datum — `repo ⋈ open-issues` (iris#31, Brief S3)

The `costura-iris-fonte` Brief frames the publish/hold gate `^dogfd1` as **earn-or-retire**: iris earns
its place when a **second federated source** makes the composition beat the direct calls (the
single-source re-expose surface then becomes permanent and S6 finally validates). Candidate F4 — the
strongest earn-path — is `repo ⋈ open-issues`: constellation knows the repo, a `gh`/`glab` tracker knows
its issues, and **no single source does the join**.

This document records the **datum**, not the verdict. The publish/hold call is the operator's (Brief N2).

## The comparison

**The manual sequence a session runs today (N direct calls):**

```sh
iris repos                       # or: mr list          → the repo set (1 call)
gh issue list --repo <r1> ...    # per repo             → open issues of r1
gh issue list --repo <r2> ...    # per repo             → open issues of r2
# … one forge call per repo, then join issues to repos BY HAND
```

**The single composed iris call (1 call):**

```sh
iris context --repo <r1> --repo <r2>   # those repos ⋈ their open issues, already joined
```

With a `tracker` source declared (see `sources.example.toml`), `iris context` returns each repo it names
(by `--repo`, or by `<repo>#<n>` in the task text) followed by its open issues in one pass — the join iris now owns (seam rule C6/R1). The manual `1 + N` calls plus a
hand-join collapse to **one** call.

## The equivalence is proven, deterministically

`tests/test_earn_datum.py` proves the buildable half of S3: over a fixture, the single composed call
(`compose_repo_issues ∘ federate`) returns **exactly** the union the manual `repos + per-repo issues`
sequence returns, hand-joined by identity. Composition equals the manual join — so the one call loses
nothing the N calls would surface.

## Companion datum — `repo ⋈ referencing-tasks` (iris#29 arm-a)

The same earn shape, a **third** federated source: a `tasks` source brings the open GTD/next-action list
from a knowledge base, and `context` files each task under the repo(s) it names by `<repo>#<number>` in
its text. This is a genuine cross-source join (tasks live in the KB, repos in the registry — **no single
source does it**), and it recurs every session-open (the "what should I work on here?" hand-cross), so it
is an *established-cause* earn candidate, not an n=1 (epistemics Route A).

**The manual sequence today:** read `mneme task list --json` (or any task CLI), then scan every task's
text for `<repo>#<n>` references and file it under that repo BY HAND — exactly the cross a session does to
notice "which standing tasks land on this repo, and does any land here at all?".

**The one composed call:** `iris context --repo <repo>` returns, under the repo, its open issues **and** the
tasks referencing it, in one pass. A task text naming no repo returns grounding only.

`tests/test_earn_datum.py::test_composed_gtd_join_equals_manual_hand_cross` proves the equivalence
deterministically: the composed `repo ⋈ tasks` equals the hand-cross, a task naming two repos lands under
both, and a task naming none stays outside the join (no noise). A task referencing a repo not in the
registry surfaces under `## tasks referencing repos outside the constellation` (F6 identity-miss, honest —
never swallowed), distinct in wording from the issue miss because a task naming an un-checked-out repo is
not a registry inconsistency, just a pointer to a repo you don't track locally.

## What is still the operator's call (not decided here)

- **Does 1 call beating N calls clear the publish/hold bar?** That is the `^dogfd1` earn-or-retire verdict
  (Brief N2) — this datum feeds it; it does not settle it.
- **Identity beyond the shared derivation (Brief F6).** The join keys on the forge name both sources derive
  from the same repo registry (the checkout basename until Spec `spec-repo-issues-federation` v2). An identity-miss (a tracker issue whose repo has no registry node) is
  surfaced under `## unmatched issues`, not swallowed — the signal that would escalate F6 to a declared
  cross-store identity protocol.
