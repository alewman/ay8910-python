# SPDX-License-Identifier: MIT
# AYUMI_YM is from ayumi (Peter Sovietov, MIT): its notice is in variants.py and NOTICE.md.
"""What random one-token faults, and faults in the decimal numbers, got past the other tests.

The two measured DAC tables are typed here from the sources variants.py cites, fetched at the
commits scripts/fetch_references.py pins. The other answers are docs/contract.md's and
docs/conformance.md's; the comment at each says which sentence."""

from __future__ import annotations

import io
import runpy
import sys
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from ay8910_python import (
    AY8910,
    AY8912,
    AY8914,
    DAC_AY_MEASURED,
    DAC_YM_MEASURED,
    PSG,
    SUNSOFT_5B,
    VARIANTS,
    YM2149,
)
from ay8910_python.conformance import Event, Manifest, TraceDifference, trace_manifest

#: Matthew Westcott's volts at levels 0-15 (public domain), as MAME's ay8910.cpp quotes them.
WESTCOTT = (
    1.147, 1.162, 1.169, 1.178, 1.192, 1.213, 1.238, 1.299,
    1.336, 1.457, 1.573, 1.707, 1.882, 2.06, 2.32, 2.58,
)  # fmt: skip
#: ayumi.c, ``YM_dac_table``.
AYUMI_YM = (
    0.0, 0.0, 0.00465400167849, 0.00772106507973,
    0.0109559777218, 0.0139620050355, 0.0169985503929, 0.0200198367285,
    0.024368657969, 0.029694056611, 0.0350652323186, 0.0403906309606,
    0.0485389486534, 0.0583352407111, 0.0680552376593, 0.0777752346075,
    0.0925154497597, 0.111085679408, 0.129747463188, 0.148485542077,
    0.17666895552, 0.211551079576, 0.246387426566, 0.281101701381,
    0.333730067903, 0.400427252613, 0.467383840696, 0.53443198291,
    0.635172045472, 0.75800717174, 0.879926756695, 1.0,
)  # fmt: skip


def test_the_measured_tables_are_their_sources_at_every_code() -> None:
    assert DAC_YM_MEASURED == AYUMI_YM
    low, high = WESTCOTT[0], WESTCOTT[-1]  # level 0 taken as silence, level 15 as 1.0
    levels = [(volts - low) / (high - low) for volts in WESTCOTT]
    assert levels == pytest.approx(DAC_AY_MEASURED)


@pytest.mark.parametrize("part", VARIANTS.values(), ids=lambda part: part.name)
def test_a_part_has_sixteen_registers(part) -> None:
    # contract.md, the two tables of fields: "0 to 15", and on a Yamaha part "all eight" bits.
    assert len(part.register_masks) == 16
    if part is not AY8914:
        assert part.register_order == tuple(range(16))
    if part in (YM2149, SUNSOFT_5B):
        assert set(part.register_masks) == {0xFF}


@pytest.mark.parametrize("part", [AY8910, AY8912, YM2149], ids=lambda part: part.name)
def test_reset_lets_go_of_the_ports_and_tells_the_board(part) -> None:
    # contract.md: /RESET makes "both ports inputs", and port_a_out is called "when what the
    # chip drives changes: the latch while the port is an output, $FF while it is an input".
    driven: list[tuple[str, int]] = []
    chip = PSG(part)
    chip.port_a_out = lambda value: driven.append(("a", value))
    chip.port_b_out = lambda value: driven.append(("b", value))
    for directions, outputs in ((0x40, "a"), (0x80, "b"), (0xC0, "ab")):
        chip.write_register(14, 0x12)
        chip.write_register(15, 0x34)
        chip.write_register(7, directions)
        driven.clear()
        chip.reset()
        assert driven == [(port, 0xFF) for port in outputs if port.upper() in part.ports]
        driven.clear()
        chip.reset()
        assert driven == []  # nothing changed the second time


def lines(*events: Event, part: str = "AY-3-8910") -> list[str]:
    """A trace of ten clocks, without its heading, its codes and its end."""
    trace = trace_manifest(Manifest("x", part, events, 10))
    return [line for line in trace if line[0] in "RP"]


def test_a_data_event_writes_to_whatever_is_selected() -> None:
    # conformance.md, "data": "a data byte alone, to whatever is selected". Both such events
    # of the committed examples fall on a deselected chip, where they do nothing.
    read = lines(
        Event(1, "select", 2), Event(2, "data", 0, 0x5A), Event(3, "read", 2), Event(4, "read", 0)
    )
    assert read == ["P 0 255 255", "R 3 90", "R 4 0"]


def test_a_reset_event_shows_the_ports_let_go() -> None:
    # conformance.md: a P line "at the start and whenever an event changes them".
    port = lines(
        Event(1, "write", 14, 0x12),
        Event(2, "write", 15, 0x34),
        Event(3, "write", 7, 0xC0),
        Event(4, "reset"),
    )
    assert port == ["P 0 255 255", "P 3 18 52", "P 4 255 255"]


def test_parts_and_the_kits_records_are_values() -> None:
    # contract.md: the part is "a value, not a subclass"; variants.py shares one of each.
    for value, name in (
        (AY8910, "ports"),
        (Event(0, "read"), "t"),
        (Manifest("x", "YM2149", (), 0), "clocks"),
        (TraceDifference(1, "a", "b"), "line"),
    ):
        with pytest.raises(FrozenInstanceError):
            setattr(value, name, 1)
        assert value in {value}


def test_the_kit_run_as_a_module_hands_on_its_exit_status(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The docstring of main(): 0 on success or equal traces, 1 on a difference, 2 on bad input.
    manifest = Manifest("x", "YM2149", (), 4)
    (tmp_path / "x.json").write_text(manifest.to_json(), encoding="utf-8")
    good = "\n".join(trace_manifest(manifest)) + "\n"
    for name, trace, status in (("x", good, 0), ("x", good + "more\n", 1), ("none", good, 2)):
        (tmp_path / "port.trace").write_text(trace, encoding="utf-8")
        monkeypatch.delitem(sys.modules, "ay8910_python.conformance", raising=False)
        monkeypatch.setattr(sys, "stdout", io.StringIO())
        arguments = ["diff", str(tmp_path / f"{name}.json"), str(tmp_path / "port.trace")]
        monkeypatch.setattr(sys, "argv", ["conformance", *arguments])
        with pytest.raises(SystemExit) as stopped:
            runpy.run_module("ay8910_python.conformance", run_name="__main__")
        assert stopped.value.code == status
