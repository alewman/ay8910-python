# SPDX-License-Identifier: MIT
"""Without the judges the comparisons say what is missing and stop with status 3."""

from __future__ import annotations

from pathlib import Path

import pytest
import referee
import ssg_referee


@pytest.mark.parametrize("script", [referee, ssg_referee], ids=["die", "ssg"])
def test_a_missing_judge_is_named(script, monkeypatch, capsys):
    monkeypatch.setattr(script, "REFEREE", Path("/nonexistent"))
    assert script.main([]) == 3
    assert "EMU_TOOLS_GPL" in capsys.readouterr().err
