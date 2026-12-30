# SPDX-License-Identifier: MIT
"""The fault runner (scripts/mutation.py) must be able to say no: only a failing check is a
catch, and nothing is judged by a gate that fails on the unmodified code. The gate's own
program is stood in for."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import mutation
import pytest


@pytest.mark.parametrize(
    ("answer", "verdict"),
    [
        ((0, "208 passed"), "SURVIVED"),
        ((1, "F\nFAILED tests/test_chip.py::test_x"), "caught"),
        ((1, "No module named pytest"), "BREAKS"),
        ((2, "ERROR tests/test_chip.py - SyntaxError"), "BREAKS"),
        ((4, "file or directory not found"), "BREAKS"),
        ((5, "no tests ran"), "BREAKS"),
        (subprocess.TimeoutExpired("pytest", 300), "NOT JUDGED"),
    ],
)
def test_only_a_failing_check_is_a_catch(monkeypatch, answer, verdict):
    def run(command, **kwargs):
        if isinstance(answer, Exception):
            raise answer
        return subprocess.CompletedProcess(command, *answer, "")

    monkeypatch.setattr(mutation.subprocess, "run", run)
    assert mutation.gate(Path("tree"))[0] == verdict


def test_the_gate_must_pass_unmodified(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["mutation.py"])
    monkeypatch.setattr(mutation, "gate", lambda tree: ("caught", ""))
    assert mutation.main() == 2
    assert "fails without a mutant" in capsys.readouterr().out
