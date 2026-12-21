"""Review finding #4: the `ground` and `context` CLI commands run and render composed
output (SP-T7 / PR6). Uses a real cli-json subprocess (a python3 one-liner emitting
canned JSON) so the generic source path is exercised end-to-end, plus constellation."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from iris.cli import app

runner = CliRunner()

_FAKE_JSON = (
    "import json; print(json.dumps({'items':[{'ref':'r1','excerpt':'E',"
    "'trust':{'status':'ok','age_days':1}}]}))"
)


def _config(tmp_path: Path) -> Path:
    repo = tmp_path / "meta-system"
    repo.mkdir()
    (repo / "catalog-info.yaml").write_text(
        "metadata:\n  tags: [meta]\nspec:\n  type: library\n", encoding="utf-8"
    )
    mrconfig = tmp_path / ".mrconfig"
    mrconfig.write_text(f"[{repo}]\ncheckout = x\n", encoding="utf-8")
    cfg = tmp_path / "sources.toml"
    cfg.write_text(
        f'[sources.constellation]\ntype = "constellation"\nmrconfig = "{mrconfig}"\n\n'
        f'[sources.fake]\ntype = "cli-json"\ncommand = ["python3", "-c", "{_FAKE_JSON}"]\n'
        'items = "items"\n[sources.fake.map]\nref = "ref"\nexcerpt = "excerpt"\n',
        encoding="utf-8",
    )
    return cfg


def test_ground_renders_hits(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("IRIS_CONFIG", str(_config(tmp_path)))
    result = runner.invoke(app, ["ground", "anything"])
    assert result.exit_code == 0
    assert "r1" in result.output
    assert "E" in result.output


def test_context_suppresses_join_less_repos_renders_grounding(tmp_path, monkeypatch) -> None:
    # iris#38 + iris#88: a query with no `--repo` and no `<repo>#<n>` skips KIND_NODES completely and
    # renders grounding only — never dumping the roster or unrelated repos.
    monkeypatch.setenv("IRIS_CONFIG", str(_config(tmp_path)))
    result = runner.invoke(app, ["context", "some task"])
    assert result.exit_code == 0
    assert "## grounding" in result.output
    assert "r1" in result.output
    assert "meta-system" not in result.output


_FAKE_ISSUES = "import json; print(json.dumps([{'number': 5, 'title': 'ISSUE-TITLE'}]))"


def _config_with_tracker(tmp_path: Path) -> Path:
    repo = tmp_path / "meta-system"
    repo.mkdir()
    mrconfig = tmp_path / ".mrconfig"
    mrconfig.write_text(f"[{repo}]\ncheckout = x\n", encoding="utf-8")
    cfg = tmp_path / "sources.toml"
    cfg.write_text(
        f'[sources.constellation]\ntype = "constellation"\nmrconfig = "{mrconfig}"\n\n'
        f'[sources.tracker]\ntype = "tracker"\nmrconfig = "{mrconfig}"\n'
        f'command = ["python3", "-c", "{_FAKE_ISSUES}"]\n',
        encoding="utf-8",
    )
    return cfg


def test_context_joins_open_issues_under_their_repo(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("IRIS_CONFIG", str(_config_with_tracker(tmp_path)))
    # the task names the repo (iris#36: the tracker scopes its fan-out to the repos the query cites)
    result = runner.invoke(app, ["context", "some task on meta-system#5"])
    assert result.exit_code == 0
    assert "## repos" in result.output
    assert "meta-system" in result.output
    # the issue is rendered under its repo (the cross-source join), not as a bare list
    assert "meta-system#5" in result.output
    assert "ISSUE-TITLE" in result.output


def test_context_surfaces_unmatched_issue(tmp_path, monkeypatch) -> None:
    # constellation sees `alpha`; the tracker (a DIFFERENT mrconfig) sees `ghost` — so ghost's issue
    # matches no repo node and must surface under `## unmatched issues` (the F6 identity-miss), not vanish.
    alpha = tmp_path / "alpha"
    alpha.mkdir()
    con_mr = tmp_path / "con.mrconfig"
    con_mr.write_text(f"[{alpha}]\ncheckout = x\n", encoding="utf-8")
    ghost = tmp_path / "ghost"
    ghost.mkdir()
    trk_mr = tmp_path / "trk.mrconfig"
    trk_mr.write_text(f"[{ghost}]\ncheckout = x\n", encoding="utf-8")
    cfg = tmp_path / "sources.toml"
    cfg.write_text(
        f'[sources.constellation]\ntype = "constellation"\nmrconfig = "{con_mr}"\n\n'
        f'[sources.tracker]\ntype = "tracker"\nmrconfig = "{trk_mr}"\n'
        f'command = ["python3", "-c", "{_FAKE_ISSUES}"]\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("IRIS_CONFIG", str(cfg))
    # the task cites ghost, so the tracker spawns there (iris#36); ghost matches no repo node → unmatched
    result = runner.invoke(app, ["context", "look at ghost#5"])
    assert result.exit_code == 0
    assert "## unmatched issues" in result.output
    assert "ghost#5" in result.output


_FAKE_TASKS = (
    "import json; print(json.dumps([{'id':'aa1','text':'do meta-system#9 now'},"
    "{'id':'bb2','text':'unrelated storage cleanup'}]))"
)


def _config_with_tasks(tmp_path: Path) -> Path:
    repo = tmp_path / "meta-system"
    repo.mkdir()
    mrconfig = tmp_path / ".mrconfig"
    mrconfig.write_text(f"[{repo}]\ncheckout = x\n", encoding="utf-8")
    cfg = tmp_path / "sources.toml"
    cfg.write_text(
        f'[sources.constellation]\ntype = "constellation"\nmrconfig = "{mrconfig}"\n\n'
        f'[sources.gtd]\ntype = "tasks"\ncommand = ["python3", "-c", "{_FAKE_TASKS}"]\n',
        encoding="utf-8",
    )
    return cfg


def test_context_joins_referencing_tasks_under_their_repo(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("IRIS_CONFIG", str(_config_with_tasks(tmp_path)))
    result = runner.invoke(app, ["context", "--repo", "meta-system", "some task"])
    assert result.exit_code == 0
    # the task that names meta-system#9 is rendered under meta-system (the cross-source join)
    assert "task ^aa1" in result.output
    assert "do meta-system#9 now" in result.output
    # the task naming no repo is outside the join — not rendered
    assert "bb2" not in result.output


_FAKE_MULTI_REPO_TASK = (
    "import json; print(json.dumps([{'id':'t1','text':'flip alpha#6 and touch beta#7'}]))"
)


def _config_with_two_repos_and_task(tmp_path: Path) -> Path:
    for name in ("alpha", "beta"):
        (tmp_path / name).mkdir()
    mrconfig = tmp_path / ".mrconfig"
    mrconfig.write_text(
        f"[{tmp_path / 'alpha'}]\ncheckout = x\n[{tmp_path / 'beta'}]\ncheckout = x\n",
        encoding="utf-8",
    )
    cfg = tmp_path / "sources.toml"
    cfg.write_text(
        f'[sources.constellation]\ntype = "constellation"\nmrconfig = "{mrconfig}"\n\n'
        f'[sources.gtd]\ntype = "tasks"\ncommand = ["python3", "-c", "{_FAKE_MULTI_REPO_TASK}"]\n',
        encoding="utf-8",
    )
    return cfg


def test_context_does_not_scatter_a_multi_repo_task_under_unqueried_repos(tmp_path, monkeypatch) -> None:
    # iris#38 arm-2: a task naming alpha#6 AND beta#7 emits a has-task edge to BOTH. A query naming
    # only alpha must render that task under alpha, NOT drag beta in purely as task scatter — beta
    # is not query-named and has no issues of its own.
    monkeypatch.setenv("IRIS_CONFIG", str(_config_with_two_repos_and_task(tmp_path)))
    result = runner.invoke(app, ["context", "work on alpha#6"])
    assert result.exit_code == 0
    assert "task ^t1" in result.output  # the task renders (under its queried repo)
    # a repo header is a bare id on its own line; beta must not appear as one (it is suppressed),
    # even though "beta#7" still shows inside the shared task's text line under alpha.
    header_lines = result.output.splitlines()
    assert "alpha" in header_lines
    assert "beta" not in header_lines


# --- SP-T6: `iris inbound` — item state ⋈ citing records -----------------------------------------

from types import SimpleNamespace  # noqa: E402

import iris.cli as cli  # noqa: E402
from iris.core.federation import FederationResult  # noqa: E402
from iris.core.model import Node  # noqa: E402

_FAKE_CONFIG = SimpleNamespace(sources=[])

_ITEM = Node(id="iris#34", kind="issue", title="database as a source", roles=["open"], source="tracker")
_TASK = Node(id="8g58ft", kind="task", title="", roles=[], source="notes")  # as the store names it (v2)
_TASK_STATE = Node(id="8g58ft", kind="task", title="chase iris#34 in a TJPA session\nmore", roles=["open"],
                   source="gtd")
_CITE = Node(id="journal/2026-09-04.md#a-block", kind="citation", title="journal/2026-09-04.md#a-block",
             roles=["refs"], source="notes")


def _canned(monkeypatch, module, state=None, citing=None, task_state=None, seen=None):
    """Fake the federation passes: the first chain pass returns `state`, the inbound pass `citing`, and
    the second chain pass (the citing tasks' state, Spec v2) `task_state`. `seen` collects each query."""
    chain_calls = []

    def fake_federate(config, query, *a, **k):
        if seen is not None:
            seen.append((sorted(query.kinds), query.text))
        if "inbound" in query.kinds:
            return citing or FederationResult()
        assert "chain" in query.kinds
        chain_calls.append(query.text)
        if len(chain_calls) == 1:
            return state or FederationResult()
        return task_state or FederationResult()

    monkeypatch.setattr(module, "federate", fake_federate)
    monkeypatch.setattr(module, "_load_config" if module is cli else "active_config", lambda *a, **k: _FAKE_CONFIG)


def test_cli_inbound_renders_item_tasks_and_citations(monkeypatch):
    _canned(monkeypatch, cli, FederationResult(nodes=[_ITEM]), FederationResult(nodes=[_TASK, _CITE]),
            FederationResult(nodes=[_TASK_STATE]))
    result = runner.invoke(cli.app, ["inbound", "iris#34"])
    assert result.exit_code == 0
    out = result.stdout
    assert "## item\niris#34  [open]  database as a source" in out
    assert "## tasks citing iris#34\n^8g58ft  [open]  chase iris#34 in a TJPA session\n" in out
    assert "## citations\njournal/2026-09-04.md#a-block  [refs]" in out
    assert "## unknown" not in out  # an empty section is omitted


def test_cli_inbound_unresolved_item_and_empty_sections_omitted(monkeypatch):
    _canned(monkeypatch, cli, FederationResult(), FederationResult(nodes=[_CITE]))
    out = runner.invoke(cli.app, ["inbound", "iris#34"]).stdout
    assert "iris#34  unknown — could not resolve" in out
    assert "## tasks citing" not in out


def test_cli_inbound_unknown_source_never_claims_no_records(monkeypatch):
    _canned(monkeypatch, cli, FederationResult(), FederationResult(degraded=["notes"], notes=["notes: degraded"]))
    result = runner.invoke(cli.app, ["inbound", "iris#34"])
    assert result.exit_code == 0
    assert "## unknown\nnotes" in result.stdout
    assert "no records cite" not in result.output


def test_cli_inbound_nothing_cites_and_nothing_unknown(monkeypatch):
    _canned(monkeypatch, cli, FederationResult(nodes=[_ITEM]), FederationResult())
    monkeypatch.setattr("iris._present.inbound_sources", lambda config, registry=None: ["notes"])
    result = runner.invoke(cli.app, ["inbound", "iris#34"])
    assert result.exit_code == 0
    assert "# no records in notes cite iris#34" in result.stderr


def test_cli_inbound_invalid_key_exits_2(monkeypatch):
    _canned(monkeypatch, cli)
    for bad in ["see iris#34", "iris#3 iris#4", ""]:
        result = runner.invoke(cli.app, ["inbound", bad])
        assert result.exit_code == 2, bad
        assert "invalid key" in result.stderr


def test_cli_inbound_citation_without_link_type_has_no_empty_brackets(monkeypatch):
    bare = Node(id="notes/d.md", kind="citation", title="notes/d.md", roles=[], source="notes")
    _canned(monkeypatch, cli, FederationResult(nodes=[_ITEM]), FederationResult(nodes=[bare]))
    out = runner.invoke(cli.app, ["inbound", "iris#34"]).stdout
    assert "## citations\nnotes/d.md\n" in out


# --- SP-T10 (Spec v2): the citing tasks' state, a third pass ---------------------------------------


def test_cli_inbound_reads_task_state_by_anchor_only_when_a_task_cites(monkeypatch):
    seen = []
    _canned(monkeypatch, cli, FederationResult(nodes=[_ITEM]), FederationResult(nodes=[_TASK, _CITE]),
            FederationResult(nodes=[_TASK_STATE]), seen=seen)
    runner.invoke(cli.app, ["inbound", "iris#34"])
    assert seen == [(["chain"], "iris#34"), (["inbound"], "iris#34"), (["chain"], "^8g58ft")]

    seen.clear()
    _canned(monkeypatch, cli, FederationResult(nodes=[_ITEM]), FederationResult(nodes=[_CITE]), seen=seen)
    runner.invoke(cli.app, ["inbound", "iris#34"])
    assert seen == [(["chain"], "iris#34"), (["inbound"], "iris#34")]  # no task cites: no third pass


def test_cli_inbound_unresolved_task_renders_state_unknown(monkeypatch):
    _canned(monkeypatch, cli, FederationResult(nodes=[_ITEM]), FederationResult(nodes=[_TASK]), FederationResult())
    out = runner.invoke(cli.app, ["inbound", "iris#34"]).stdout
    assert "## tasks citing iris#34\n^8g58ft  [state unknown]\n" in out


def test_cli_inbound_degraded_task_state_pass_is_unknown(monkeypatch):
    _canned(monkeypatch, cli, FederationResult(nodes=[_ITEM]), FederationResult(nodes=[_TASK]),
            FederationResult(degraded=["gtd"], notes=["gtd: degraded"]))
    out = runner.invoke(cli.app, ["inbound", "iris#34"]).stdout
    assert "## unknown\ngtd" in out


# --- SP-T11 (Spec v2): what an absence covers — searched + not searched ----------------------------


def test_cli_inbound_always_prints_searched_and_not_searched(monkeypatch):
    monkeypatch.setattr("iris._present.inbound_sources", lambda config, registry=None: ["notes"])
    _canned(monkeypatch, cli, FederationResult(nodes=[_ITEM]), FederationResult(nodes=[_CITE]))
    out = runner.invoke(cli.app, ["inbound", "iris#34"]).stdout
    assert "## searched\nnotes\n" in out
    assert "## not searched\nforge items citing the key (cross-forge fan-in)\n" in out
    assert "forge URL or a bare #<n>" in out


def test_cli_inbound_with_no_inbound_source_never_claims_no_records(monkeypatch):
    monkeypatch.setattr("iris._present.inbound_sources", lambda config, registry=None: [])
    _canned(monkeypatch, cli, FederationResult(nodes=[_ITEM]), FederationResult())
    result = runner.invoke(cli.app, ["inbound", "iris#34"])
    assert "no records" not in result.output
    assert "nothing was searched" in result.stderr


def test_inbound_sources_names_only_sources_producing_inbound():
    from iris._present import inbound_sources
    from iris.config import Config, SourceSpec
    from iris.core.registry import Registry

    reg = Registry()
    reg.register("a", lambda name, opts: SimpleNamespace(name=name, produces=frozenset({"inbound", "hits"})))
    reg.register("b", lambda name, opts: SimpleNamespace(name=name, produces=frozenset({"chain"})))
    reg.register("c", lambda name, opts: SimpleNamespace(name=name))  # no produces: never named
    config = Config(sources=[SourceSpec(name=n, type=n, options={}) for n in ("a", "b", "c")])
    assert inbound_sources(config, reg) == ["a"]


# --- SP-T8 (Spec v1.2, iris#61): `repos --tag` answers from the descriptor's system and the registry's words ---


def _two_system_config(tmp_path: Path) -> Path:
    body = ""
    for name, system in (("first", "s"), ("second", "t")):
        repo = tmp_path / name
        repo.mkdir()
        (repo / "catalog-info.yaml").write_text(f"spec:\n  system: {system}\n", encoding="utf-8")
        body += f"[{repo}]\ncheckout = x\ntags = word-{name}\n\n"
    bare = tmp_path / "bare"
    bare.mkdir()
    body += f"[{bare}]\ntags = word-first\n"
    mrconfig = tmp_path / ".mrconfig"
    mrconfig.write_text(body, encoding="utf-8")
    cfg = tmp_path / "sources.toml"
    cfg.write_text(
        f'[sources.constellation]\ntype = "constellation"\nmrconfig = "{mrconfig}"\n', encoding="utf-8"
    )
    return cfg


def _listed(result) -> list[str]:
    return [line.split()[0] for line in result.stdout.splitlines() if line and not line.startswith("#")]


def test_repos_tag_filter_matches_the_descriptor_system(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("IRIS_CONFIG", str(_two_system_config(tmp_path)))
    result = runner.invoke(app, ["repos", "--tag", "s"])
    assert result.exit_code == 0
    assert _listed(result) == ["first"]


def test_repos_tag_filter_matches_a_registry_tag_word(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("IRIS_CONFIG", str(_two_system_config(tmp_path)))
    # a word only the registry carries: one repo with a descriptor, one without
    assert _listed(runner.invoke(app, ["repos", "--tag", "word-first"])) == ["first", "bare"]
    assert _listed(runner.invoke(app, ["repos", "--tag", "word-second"])) == ["second"]


def test_context_renders_the_system_and_registry_words_of_a_joined_repo(tmp_path, monkeypatch) -> None:
    cfg = _config_with_tracker(tmp_path)
    repo = tmp_path / "meta-system"
    (repo / "catalog-info.yaml").write_text("spec:\n  system: s\n", encoding="utf-8")
    mrconfig = tmp_path / ".mrconfig"
    mrconfig.write_text(mrconfig.read_text(encoding="utf-8") + "tags = w\n", encoding="utf-8")
    monkeypatch.setenv("IRIS_CONFIG", str(cfg))
    result = runner.invoke(app, ["context", "some task on meta-system#5"])
    assert "meta-system  [s, w]" in result.output


# --- iris#88: explicit `--repo` scoping, strict empty-scope, optional task, unknown/unmatched scoping ---


def _full_two_repo_config(tmp_path: Path, tasks_json: str, *, fail_ground: bool = False) -> Path:
    for name, system in (("alpha", "sys-a"), ("beta", "sys-b")):
        repo = tmp_path / name
        repo.mkdir()
        (repo / "catalog-info.yaml").write_text(f"spec:\n  system: {system}\n", encoding="utf-8")
    mrconfig = tmp_path / ".mrconfig"
    mrconfig.write_text(
        f"[{tmp_path / 'alpha'}]\ncheckout = x\n[{tmp_path / 'beta'}]\ncheckout = x\n",
        encoding="utf-8",
    )
    ground_cmd = (
        '["python3", "-c", "import sys; sys.exit(1)"]'
        if fail_ground
        else f'["python3", "-c", "{_FAKE_JSON}"]'
    )
    cfg = tmp_path / "sources.toml"
    cfg.write_text(
        f'[sources.constellation]\ntype = "constellation"\nmrconfig = "{mrconfig}"\n\n'
        f'[sources.tracker]\ntype = "tracker"\nmrconfig = "{mrconfig}"\n'
        f'command = ["python3", "-c", "{_FAKE_ISSUES}"]\n\n'
        f'[sources.gtd]\ntype = "tasks"\ncommand = ["python3", "-c", "{tasks_json}"]\n\n'
        f'[sources.notes]\ntype = "cli-json"\ncommand = {ground_cmd}\n'
        'items = "items"\n[sources.notes.map]\nref = "ref"\nexcerpt = "excerpt"\n',
        encoding="utf-8",
    )
    return cfg


def test_context_unscoped_query_returns_grounding_only_and_skips_nodes(tmp_path, monkeypatch) -> None:
    import json as json_mod

    tasks_json = (
        "import json; print(json.dumps(["
        "{'id': 'a1', 'text': 'work alpha#1'},"
        "{'id': 'b1', 'text': 'work beta#2'}]))"
    )
    cfg = _full_two_repo_config(tmp_path, tasks_json)
    log_path = tmp_path / "req.jsonl"
    monkeypatch.setenv("IRIS_CONFIG", str(cfg))
    monkeypatch.setenv("IRIS_REQUEST_LOG", str(log_path))

    # Even when the query mentions a repo name without `--repo` or `#<n>`, no unscoped repo dump happens.
    result = runner.invoke(app, ["context", "alpha finanças fatura Inter"])
    assert result.exit_code == 0
    assert "## grounding" in result.stdout
    assert "r1" in result.stdout
    assert "## repos" not in result.stdout
    assert "task ^a1" not in result.stdout and "task ^b1" not in result.stdout
    # KIND_NODES was skipped (BR07): telemetry omits F6 unmatched counters and logs nodes=0.
    rec = json_mod.loads(log_path.read_text(encoding="utf-8").strip())
    assert rec["nodes"] == 0 and rec["hits"] == 1
    assert "unmatched_issues" not in rec and "unmatched_tasks" not in rec


def test_context_explicit_repo_scopes_issues_tasks_and_grounding(tmp_path, monkeypatch) -> None:
    tasks_json = (
        "import json; print(json.dumps(["
        "{'id': 'a1', 'text': 'work alpha#1'},"
        "{'id': 'b1', 'text': 'work beta#2'}]))"
    )
    monkeypatch.setenv("IRIS_CONFIG", str(_full_two_repo_config(tmp_path, tasks_json)))

    res = runner.invoke(app, ["context", "--repo", "alpha", "finanças fatura Inter"])
    assert res.exit_code == 0
    assert "## repos" in res.stdout
    assert "alpha  [sys-a]" in res.stdout
    assert "issue alpha#5  ISSUE-TITLE" in res.stdout
    assert "task ^a1" in res.stdout
    assert "beta" not in res.stdout and "task ^b1" not in res.stdout
    assert "## grounding" in res.stdout

    # Repeatable --repo returns both requested repos (deduped in order).
    both = runner.invoke(app, ["context", "--repo", "beta", "--repo", "alpha", "--repo", "beta"])
    assert both.exit_code == 0
    assert "alpha  [sys-a]" in both.stdout and "beta  [sys-b]" in both.stdout
    assert both.stdout.index("alpha") < both.stdout.index("beta")  # constellation order preserved


def test_context_explicit_repo_overrides_text_refs(tmp_path, monkeypatch) -> None:
    tasks_json = (
        "import json; print(json.dumps(["
        "{'id': 'a1', 'text': 'work alpha#1'},"
        "{'id': 'b1', 'text': 'work beta#2'}]))"
    )
    monkeypatch.setenv("IRIS_CONFIG", str(_full_two_repo_config(tmp_path, tasks_json)))

    res = runner.invoke(app, ["context", "--repo", "alpha", "investigate link to beta#2"])
    assert res.exit_code == 0
    assert "alpha  [sys-a]" in res.stdout
    assert "issue alpha#5" in res.stdout
    assert "beta#5" not in res.stdout and "task ^b1" not in res.stdout


def test_context_repo_only_without_task_skips_grounding(tmp_path, monkeypatch) -> None:
    tasks_json = "import json; print(json.dumps([{'id': 'a1', 'text': 'work alpha#1'}]))"
    # Grounding command exits 1 if called — proving KIND_HITS is skipped when TASK is omitted.
    monkeypatch.setenv("IRIS_CONFIG", str(_full_two_repo_config(tmp_path, tasks_json, fail_ground=True)))

    res = runner.invoke(app, ["context", "--repo", "alpha"])
    assert res.exit_code == 0
    assert "alpha  [sys-a]" in res.stdout
    assert "issue alpha#5" in res.stdout
    assert "task ^a1" in res.stdout
    assert "## grounding" not in res.stdout
    assert res.stderr == ""  # failing grounding source was never called


def test_context_known_scoped_repo_with_no_satellites_still_renders(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("IRIS_CONFIG", str(_config(tmp_path)))
    res = runner.invoke(app, ["context", "--repo", "meta-system"])
    assert res.exit_code == 0
    assert "## repos\nmeta-system  [meta]\n" == res.stdout
    assert res.stderr == ""


def test_context_unknown_explicit_repo_emits_note(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("IRIS_CONFIG", str(_config(tmp_path)))
    res = runner.invoke(app, ["context", "--repo", "pje-2.1"])
    assert res.exit_code == 0
    assert res.stdout == ""
    assert "# repo 'pje-2.1' not found in constellation" in res.stderr


def test_context_ambiguous_explicit_repo_does_not_claim_not_found(tmp_path, monkeypatch) -> None:
    one = tmp_path / "x1"
    two = tmp_path / "x2"
    for repo, org in ((one, "org1"), (two, "org2")):
        (repo / ".git").mkdir(parents=True)
        (repo / ".git" / "config").write_text(f'[remote "origin"]\n\turl = git@github.com:{org}/foo.git\n')
    mrconfig = tmp_path / ".mrconfig"
    mrconfig.write_text(f"[{one}]\n[{two}]\n", encoding="utf-8")
    cfg = tmp_path / "sources.toml"
    cfg.write_text(
        f'[sources.constellation]\ntype = "constellation"\nmrconfig = "{mrconfig}"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("IRIS_CONFIG", str(cfg))
    res = runner.invoke(app, ["context", "--repo", "foo"])
    assert res.exit_code == 0
    assert "ambiguous identity (two or more registry entries): foo" in res.stderr
    assert "not found in constellation" not in res.stderr


def test_context_degraded_or_absent_constellation_suppresses_not_found(tmp_path, monkeypatch) -> None:
    # Custom-named constellation failing -> suppress "not found in constellation" (BR04 + BR02).
    bad_cfg = tmp_path / "bad.toml"
    bad_cfg.write_text(
        f'[sources.registry]\ntype = "constellation"\nmrconfig = "{tmp_path / "missing.mrconfig"}"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("IRIS_CONFIG", str(bad_cfg))
    res = runner.invoke(app, ["context", "--repo", "alpha"])
    assert res.exit_code == 0
    assert "registry: failed" in res.stderr
    assert "not found in constellation" not in res.stderr

    # Config with NO constellation source at all -> suppress "not found in constellation".
    no_con_cfg = tmp_path / "nocon.toml"
    no_con_cfg.write_text(
        '[sources.gtd]\ntype = "tasks"\ncommand = ["python3", "-c", "print(\'[]\')"]\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("IRIS_CONFIG", str(no_con_cfg))
    res2 = runner.invoke(app, ["context", "--repo", "alpha"])
    assert res2.exit_code == 0
    assert "not found in constellation" not in res2.stderr


def test_context_scopes_unmatched_tasks_and_notes_while_keeping_f6_telemetry(tmp_path, monkeypatch) -> None:
    import json as json_mod

    tasks_json = (
        "import json; print(json.dumps(["
        "{'id': 'a1', 'text': 'work alpha#1'},"
        "{'id': 'g1', 'text': 'chase ghost1#4 and ghost2#5'}]))"
    )
    cfg = _full_two_repo_config(tmp_path, tasks_json)
    log_path = tmp_path / "req.jsonl"
    monkeypatch.setenv("IRIS_CONFIG", str(cfg))
    monkeypatch.setenv("IRIS_REQUEST_LOG", str(log_path))

    # Scoped to alpha: ghost1/ghost2 must NOT leak to stdout or stderr, yet F6 telemetry keeps count=1.
    res = runner.invoke(app, ["context", "--repo", "alpha"])
    assert res.exit_code == 0
    assert "alpha  [sys-a]" in res.stdout
    assert "ghost1" not in res.output and "ghost2" not in res.output
    rec = json_mod.loads(log_path.read_text(encoding="utf-8").strip())
    assert rec["nodes"] == 1
    assert rec["unmatched_tasks"] == 1
    assert rec["repos"] == ["alpha"]

    # Scoped to ghost1: surfaces ^g1 under unmatched tasks, note names ONLY ghost1 (not ghost2).
    res_g = runner.invoke(app, ["context", "--repo", "ghost1"])
    assert res_g.exit_code == 0
    assert "## repos" not in res_g.stdout
    assert "## tasks referencing repos outside the constellation" in res_g.stdout
    assert "- ^g1" in res_g.stdout
    assert "outside the constellation (ghost1)" in res_g.stderr
    assert "ghost2" not in res_g.stderr
    assert "# repo 'ghost1' not found in constellation" in res_g.stderr


def test_context_invalid_args_exit_2(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("IRIS_CONFIG", str(_config(tmp_path)))
    for argv in [["context"], ["context", "   "], ["context", "--repo", ""], ["context", "--repo", "  ", "topic"]]:
        res = runner.invoke(app, argv)
        assert res.exit_code == 2, argv
        assert res.stderr.strip() != ""


# --- correctness-reader regressions (D1, D3, D4) ---


def test_context_constellation_without_explicit_type_honors_fallback(tmp_path, monkeypatch) -> None:
    # D1a: [sources.constellation] omitting `type` + degraded sibling still reports unknown --repo.
    alpha = tmp_path / "alpha"
    alpha.mkdir()
    mr = tmp_path / ".mrconfig"
    mr.write_text(f"[{alpha}]\ncheckout = x\n", encoding="utf-8")
    cfg = tmp_path / "c1.toml"
    cfg.write_text(
        f'[sources.constellation]\nmrconfig = "{mr}"\n\n'
        f'[sources.tracker]\ntype = "tracker"\nmrconfig = "{mr}"\n'
        'command = ["python3", "-c", "import sys; sys.exit(1)"]\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("IRIS_CONFIG", str(cfg))
    res = runner.invoke(app, ["context", "--repo", "alpha", "--repo", "typo"])
    assert res.exit_code == 0
    assert "repo 'typo' not found in constellation" in res.stderr

    # D1b: [sources.constellation] omitting `type` with empty registry still reports unknown --repo.
    empty_mr = tmp_path / "empty.mrconfig"
    empty_mr.write_text("", encoding="utf-8")
    cfg2 = tmp_path / "c2.toml"
    cfg2.write_text(f'[sources.constellation]\nmrconfig = "{empty_mr}"\n', encoding="utf-8")
    monkeypatch.setenv("IRIS_CONFIG", str(cfg2))
    res2 = runner.invoke(app, ["context", "--repo", "typo"])
    assert res2.exit_code == 0
    assert "repo 'typo' not found in constellation" in res2.stderr

    # D1c: degraded [sources.constellation] (no explicit type) + healthy second constellation -> suppress.
    cfg3 = tmp_path / "c3.toml"
    cfg3.write_text(
        f'[sources.constellation]\nmrconfig = "{tmp_path / "missing.mrconfig"}"\n\n'
        f'[sources.c2]\ntype = "constellation"\nmrconfig = "{empty_mr}"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("IRIS_CONFIG", str(cfg3))
    res3 = runner.invoke(app, ["context", "--repo", "alpha"])
    assert res3.exit_code == 0
    assert "not found in constellation" not in res3.stderr


def test_non_constellation_repo_source_never_claims_not_found_in_constellation() -> None:
    # D3: no constellation source configured -> never emit "not found in constellation".
    from iris._present import assemble_context
    from iris.config import Config, SourceSpec

    cfg = Config(sources=[SourceSpec("custom", {}, type="custom")])
    scoped = assemble_context(
        cfg,
        "",
        ["beta"],
        lambda c, q: FederationResult(nodes=[Node(id="alpha", kind="repo", title="alpha", source="custom")]),
    )
    assert scoped.repos == []
    assert not any("not found in constellation" in n for n in scoped.notes)


def test_present_rejects_bare_string_or_non_str_repos() -> None:
    # D4: passing a bare str/bytes/bytearray or non-str items as `repos` fails loudly with TypeError.
    import pytest

    from iris._present import normalize_context_args, relevant_repos
    from iris.core.compose import Composition

    for bad in ("iris", b"iris", bytearray(b"iris"), [b"iris"], [None], [123]):
        with pytest.raises(TypeError):
            normalize_context_args("", bad)  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            relevant_repos(Composition(), "iris#1", bad)  # type: ignore[arg-type]
