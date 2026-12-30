# SPDX-License-Identifier: MIT
"""What one-token faults showed the other tests to miss: each rule at every register it holds
for, the whole state out of /RESET, and the conformance kit's limits and exit statuses."""

from __future__ import annotations

import dataclasses
import io
from itertools import pairwise
from pathlib import Path

import pytest

from ay8910_python import AY8910, PSG, SUNSOFT_5B, VARIANTS, YM2149, chip
from ay8910_python.conformance import Event, Manifest, diff_traces, main, trace_manifest


def test_the_registers_have_gis_numbers() -> None:
    assert (chip.TONE_A_FINE, chip.TONE_A_COARSE, chip.NOISE_PERIOD, chip.MIXER) == (0, 1, 6, 7)
    assert (chip.VOLUME_A, chip.ENVELOPE_FINE, chip.ENVELOPE_COARSE) == (8, 11, 12)
    assert (chip.ENVELOPE_SHAPE, chip.PORT_A, chip.PORT_B) == (13, 14, 15)


@pytest.mark.parametrize("part", VARIANTS.values(), ids=lambda part: part.name)
def test_reset_leaves_every_counter_at_zero(part) -> None:
    psg = PSG(part)
    for used in (False, True):
        if used:
            for register in range(16):
                psg.write_register(register, 0xD5)
            psg.run(12_345)
            psg.reset()
        assert psg.registers == [0] * 16
        assert (psg.address, psg.selected, psg.bus) == (0, False, 0)
        assert psg.tone_period == psg.tone_count == [0, 0, 0]
        assert (psg.tone_held, psg.tone_output) == ([True] * 3, [1] * 3)
        assert (psg.noise_period, psg.noise_count, psg.noise_half) == (0, 0, 0)
        assert (psg.noise_register, psg.noise_held) == (0, True)
        assert (psg.envelope_period, psg.envelope_count, psg.envelope_half) == (0, 0, 0)
        assert (psg.envelope_step, psg.envelope_held) == (0, True)
        assert (psg.envelope_rising, psg.envelope_holding) == (False, False)
        assert psg.envelope_level == part.envelope_steps - 1
        assert (psg.clock, psg.phase, psg.outputs) == (0, 0, [])


def expired(psg: PSG, register: int) -> bool:
    """Whether the counter whose period ``register`` holds has just expired."""
    if register == 6:
        return psg.noise_held
    return psg.envelope_held if register in (11, 12) else psg.tone_held[register >> 1]


@pytest.mark.parametrize("register", [0, 1, 2, 3, 4, 5, 6, 11, 12])
def test_every_period_register_is_compared_while_the_strobe_is_open(register: int) -> None:
    """Shortened in the clock after the strobe, a period ends at once; a clock later, not until
    the next strobe."""
    coarse = register in (1, 3, 5, 12)
    long = 3 if coarse else 25
    for late in (False, True):
        psg = PSG(AY8910, record=False)
        psg.write_register(register, long)
        psg.run(8 * 20 + chip.STROBE_PHASE + 1 + late)  # twenty counts in, the strobe just run
        assert not expired(psg, register)
        psg.write_register(register, 0)
        assert expired(psg, register) is not late


def test_an_envelope_period_is_sixteen_bits() -> None:
    """An AY's step is 16 clocks a count, a Yamaha part's 8: fine 1 and coarse 1 are 257."""
    for part, clocks in ((AY8910, 16), (YM2149, 8)):
        psg = PSG(part, record=False)
        psg.write_register(11, 1)
        psg.write_register(12, 1)
        psg.write_register(13, 0x0C)
        steps = []
        level = psg.envelope_level
        while len(steps) < 3:
            psg.tick()
            assert psg.envelope_half in (0, 1) and psg.noise_half in (0, 1)
            if psg.envelope_level != level:
                level = psg.envelope_level
                steps.append(psg.clock)
        assert [b - a for a, b in pairwise(steps)] == [257 * clocks] * 2


def test_the_bus_shows_through_every_bit_a_register_lacks() -> None:
    nothing = dataclasses.replace(AY8910, name="nothing kept", register_masks=(0,) * 16)
    psg = PSG(nothing)
    psg.write_register(3, 0xFF)
    assert psg.read() == 0xFF  # the byte just written, still on the bus
    psg.select(3)
    assert psg.read() == 0  # the address byte left 0 there


def test_three_different_levels_are_added() -> None:
    for part in (AY8910, YM2149, SUNSOFT_5B):
        psg = PSG(part)
        psg.write_register(7, 0x3F)
        for register, volume in ((8, 15), (9, 11), (10, 6)):
            psg.write_register(register, volume)
        codes = psg.levels()
        assert len(set(codes)) == 3
        a, b, c = (part.dac[code] for code in codes)
        assert psg.mix() == a + b + c > max(a + b, b + c, a + c)
        psg.run(2)
        assert psg.take_samples() == [a + b + c] * 2


def test_an_event_holds_bytes_and_a_clock() -> None:
    assert Event(0, "read") == Event(0, "read", 0, 0)
    assert Event(0, "write", 255, 255).b == 255
    for t, a, b in ((-1, 0, 0), (0, 256, 0), (0, 0, 256), (0, -1, 0), (0, 0, -1)):
        with pytest.raises(ValueError, match="event out of range"):
            Event(t, "write", a, b)
    events = (Event(1, "read"), Event(9, "read"))
    assert Manifest("x", "YM2149", events, 9).clocks == 9  # on the last clock is not after it
    with pytest.raises(ValueError, match="after the end"):
        Manifest("x", "YM2149", events, 8)
    for half in "\ud800\udbff\udc00\udfff":
        with pytest.raises(ValueError, match="surrogate"):
            Manifest(half, "YM2149", (), 0)
    assert Manifest("\ud7ff\ue000", "YM2149", (), 0).name == "\ud7ff\ue000"


def test_check_and_diff_say_what_differs(tmp_path: Path) -> None:
    manifest = Manifest("s", "YM2149", (Event(1, "read", 7),), 4)
    whole = list(trace_manifest(manifest))
    assert whole == [
        "# ay8910-trace 1",
        "# s YM2149",
        "L 0 1 1 1",
        "P 0 255 255",
        "R 1 0",
        "# end 4 clocks 1 events",
    ]
    traces = {"same": whole, "short": whole[:4], "long": [*whole, "more"]}
    for name, lines in traces.items():
        (tmp_path / f"{name}.json").write_text(manifest.to_json(), encoding="utf-8")
        (tmp_path / f"{name}.trace").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def run(*arguments: object) -> tuple[int, str]:
        out = io.StringIO()
        return main([str(argument) for argument in arguments], stdout=out), out.getvalue()

    def diff(name: str) -> tuple[int, str]:
        return run("diff", tmp_path / f"{name}.json", tmp_path / f"{name}.trace")

    assert diff("same") == (0, "s: traces are identical\n")
    cut = "s: traces differ at line 5\n  reference: R 1 0\n  external:  (end of trace)\n"
    assert diff("short") == (1, cut)
    rest = "s: traces differ at line 7\n  reference: (end of trace)\n  external:  more\n"
    assert diff("long") == (1, rest)
    assert run("check", tmp_path) == (1, "differs: long\ndiffers: short\n3 checked, 2 differ\n")
    assert run("diff", tmp_path / "same.json", tmp_path / "none")[0] == 2
    with pytest.raises(SystemExit) as stopped:
        main([])
    assert stopped.value.code == 2
    assert diff_traces(whole, whole) is None
