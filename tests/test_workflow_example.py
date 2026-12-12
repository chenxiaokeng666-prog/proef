"""The shipped example workflow runs offline, as the quickstart says (it once crashed with KeyError: 'assay')."""
from __future__ import annotations

from pathlib import Path

import pytest

from proef.cli import main

pytest.importorskip("yaml")   # workflow files need the `yaml` extra; not in CI's core environment

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "workflow.yml"


def test_example_workflow_runs_offline_without_an_assay_block(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["campaign", "run", str(EXAMPLE)]) == 0
    out = capsys.readouterr().out
    assert "survivors" in out and "provenance" in out


def test_workflow_without_assay_block_uses_the_default_assay(tmp_path, monkeypatch, capsys):
    wf = tmp_path / "wf.yml"
    wf.write_text("lab:\n  adapter: simulator\n  seed: 1\nstore:\n  path: x.db\n")
    monkeypatch.chdir(tmp_path)
    assert main(["campaign", "run", str(wf)]) == 0
    assert "run sim-" in capsys.readouterr().out
