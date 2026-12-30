# SPDX-License-Identifier: MIT
"""The conformance command line on bad input: exit status 2 and a message (its ``--help``: "0 on
success or equal traces, 1 on a difference, 2 on bad input"). Status 1, which a traceback ends a
program with, would say that two traces differ; status 0 that they are equal."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from ay8910_python import variants
from ay8910_python.conformance import main

GOOD = {"version": 1, "name": "x", "variant": "AY-3-8910", "clocks": 9, "events": []}


def run(*arguments: object) -> tuple[int, str]:
    out = io.StringIO()
    return main([str(argument) for argument in arguments], stdout=out), out.getvalue()


def written(folder: Path, stem: str = "m", **changes: object) -> Path:
    path = folder / f"{stem}.json"
    path.write_text(json.dumps({**GOOD, **changes}), encoding="utf-8")
    return path


def test_check_says_how_many_it_checked_and_refuses_none(tmp_path: Path) -> None:
    for name in ("a", "b"):
        manifest = written(tmp_path, name)
        assert run("trace", manifest, "--out", manifest.with_suffix(".trace")) == (0, "")
    assert run("check", tmp_path) == (0, "2 checked, 0 differ\n")
    (tmp_path / "empty").mkdir()
    for path in (tmp_path / "missing", tmp_path / "empty", tmp_path / "a.json"):
        assert run("check", path) == (2, f"error: no manifest (*.json) in {path}\n")
    (tmp_path / "b.trace").unlink()
    status, text = run("check", tmp_path)
    assert status == 2 and "b.trace" in text and "differ" not in text


def test_a_file_that_cannot_be_written_or_read(tmp_path: Path) -> None:
    good, port = written(tmp_path), tmp_path / "port"
    status, text = run("trace", good, "--out", tmp_path / "none" / "x")
    assert status == 2 and text.startswith("error: ") and "No such file" in text
    port.write_bytes(b"# ay8910-trace 1\n\xff\n")
    status, text = run("diff", good, port)
    assert status == 2 and text.startswith("error: ") and "utf-8" in text
    for path in (tmp_path / "none", tmp_path):
        assert run("diff", good, path)[0] == 2
    port.write_text("[" * 200_000)
    for manifest in (port, tmp_path / "none", tmp_path):
        status, text = run("trace", manifest)
        assert status == 2 and text.startswith("error: ")


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"version": True}, "unsupported manifest version True"),
        ({"version": 1.0}, "unsupported manifest version 1.0"),
        ({"version": 0}, "unsupported manifest version 0"),
        ({"name": None}, "name and variant must be strings: None, 'AY-3-8910'"),
        ({"variant": 8910}, "name and variant must be strings: 'x', 8910"),
        ({"clocks": "9"}, "clocks must be an integer: '9'"),
        ({"clocks": 9.9}, "clocks must be an integer: 9.9"),
        ({"clocks": True}, "clocks must be an integer: True"),
        ({"events": {}}, "events is not a list"),
        ({"events": [[1.0, "write", 7, 1]]}, "event numbers must be integers"),
        ({"events": [[1, "write", 7.5, 1]]}, "event numbers must be integers"),
        ({"events": [[1, "write", 7, True]]}, "event numbers must be integers"),
        ({"events": [[1, ["write"], 7, 1]]}, "unknown event kind ['write']"),
        ({"events": [[1, "poke", 7, 1]]}, "unknown event kind 'poke'"),
        ({"name": "a\nL 0 9 9 9"}, "name has a control character or a line's end"),
        ({"name": "a\x85b"}, "name has a control character or a line's end"),
        ({"name": "a\u2028b"}, "name has a control character or a line's end"),
    ],
)
def test_a_manifest_is_held_to_its_types(tmp_path: Path, changes: dict, message: str) -> None:
    status, text = run("trace", written(tmp_path, **changes))
    assert status == 2 and text.startswith(f"error: {message}") and text.count("\n") == 1


def test_a_manifest_lacks_nothing_and_is_an_object(tmp_path: Path) -> None:
    path = tmp_path / "m.json"
    for key in ("name", "variant", "clocks"):
        path.write_text(json.dumps({k: v for k, v in GOOD.items() if k != key}))
        assert run("trace", path) == (2, f"error: missing manifest keys: ['{key}']\n")
    path.write_text("[]")
    assert run("trace", path) == (2, "error: a manifest is a JSON object\n")
    path.write_text(json.dumps({k: v for k, v in GOOD.items() if k != "events"}))
    assert run("trace", path)[0] == 0  # no events is a run


def test_a_blank_line_is_not_the_end_of_a_trace(tmp_path: Path) -> None:
    good, port = written(tmp_path), tmp_path / "port"
    run("trace", good, "--out", port)
    whole = port.read_text()
    port.write_text(whole + "\n")
    assert run("diff", good, port) == (
        1,
        "x: traces differ at line 6\n  reference: (end of trace)\n  external:  \n",
    )
    port.write_text(whole.replace("P 0 255 255", ""))
    assert run("diff", good, port)[1].endswith("reference: P 0 255 255\n  external:  \n")


def test_the_shell_sees_the_status_and_a_trace_may_come_on_stdin(tmp_path: Path) -> None:
    good = written(tmp_path)
    module = [sys.executable, "-m", "ay8910_python.conformance"]
    source = str(Path(variants.__file__).resolve().parents[1])

    def shell(*arguments: object, given: bytes = b"") -> tuple[int, bytes, bytes]:
        done = subprocess.run(
            [*module, *map(str, arguments)],
            input=given,
            capture_output=True,
            env={**os.environ, "PYTHONPATH": source, "PYTHONUTF8": "1"},
        )
        return done.returncode, done.stdout.replace(b"\r\n", b"\n"), done.stderr

    status, trace, errors = shell("trace", good)
    assert (status, errors) == (0, b"") and trace.startswith(b"# ay8910-trace 1\n")
    assert shell("diff", good, "-", given=trace) == (0, b"x: traces are identical\n", b"")
    assert shell("diff", good, "-", given=trace[:-1] + b"!\n")[0] == 1
    status, text, errors = shell("diff", good, "-", given=b"\xff")
    assert (status, errors) == (2, b"") and text.startswith(b"error: ")
    status, text, errors = shell("check", tmp_path / "none")
    assert (status, errors) == (2, b"") and text.startswith(b"error: no manifest")


def test_the_outside_drives_each_port_by_itself(tmp_path: Path) -> None:
    """pins_a and pins_b in one run: neither changes what the other port reads."""
    events = [[1, "pins_a", 0x35, 0], [1, "read", 14, 0], [1, "read", 15, 0]]
    events += [[2, "pins_b", 0xC2, 0], [2, "read", 14, 0], [2, "read", 15, 0]]
    status, text = run("trace", written(tmp_path, events=events))
    reads = [line for line in text.splitlines() if line.startswith("R ")]
    assert status == 0 and reads == ["R 1 53", "R 1 255", "R 2 53", "R 2 194"]


def test_a_part_answers_at_exactly_sixteen_addresses() -> None:
    assert list(variants.AY8910_ORDER) == list(range(16))
    for part in variants.VARIANTS.values():
        assert sorted(part.register_order) == list(range(16))
        assert len(part.register_masks) == 16
