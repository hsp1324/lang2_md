#!/usr/bin/env python3
"""Replay the LV10 join regression in Genesis Plus GX (Linux x86-64).

Use a fresh process per case. Boot an untouched release ROM with an in-memory
slot, select LOAD and auto-deploy using joypad input. The scenario shortcuts
below affect WRAM only. No user saves or emulator states are read or written.
"""

from __future__ import annotations

import argparse
import ctypes as ct
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.run_blastem_sequence import (
    MANUAL_SLOT_BASES,
    MANUAL_SLOT_CHECKSUM_OFFSET,
    MANUAL_SLOT_COMMANDER_RECORD_SIZE,
    MANUAL_SLOT_COMMANDER_ROSTER_OFFSET,
    SRAM_FORMAT_MARKER,
    SRAM_FORMAT_MARKER_OFFSET,
    SRAM_VALID_FLAGS_OFFSET,
    manual_slot_checksum,
)

# Scenario -> commander, starter, (chosen class, level, residual EXP) by row.
JOINS = {
    7: (7, 6, ((4, 1, 0), (43, 1, 0), (8, 1, 0))),
    10: (9, 7, ((5, 5, 16), (44, 7, 0), (10, 7, 0))),
    11: (10, 3, ((8, 7, 0), (9, 5, 0), (4, 5, 0))),
}
FIELD = 0xD760
CONFIRM = 8
START = 3
UP, DOWN, BACK = 4, 5, 0
P, U, S = ct.c_void_p, ct.c_uint, ct.c_size_t


class GameInfo(ct.Structure):
    _fields_ = [("path", ct.c_char_p), ("data", P), ("size", S), ("meta", ct.c_char_p)]


def manual_slot(rom, scenario, damaged):
    """Use the release's initial records, with previous joins already promoted."""
    data = bytearray(8192)
    data[SRAM_FORMAT_MARKER_OFFSET : SRAM_FORMAT_MARKER_OFFSET + 2] = (
        SRAM_FORMAT_MARKER.to_bytes(2, "big")
    )
    data[SRAM_VALID_FLAGS_OFFSET + 1] = 2
    base = MANUAL_SLOT_BASES[0]
    data[base + 1] = scenario
    # World-map cursor and clear flags from a chapter-two manual slot.
    data[base + 4 : base + 14] = bytes.fromhex("00 01 00 01 06 00 07 06 04 05")
    data[base + 0x130 : base + 0x133] = bytes.fromhex("B4 D9 FF")
    data[base + 0x142 : base + 0x148] = bytes.fromhex("70 0B 70 0C FF FF")
    data[base + 0x155] = 50
    data[base + 0x156 : base + 0x1A6] = bytes([255]) * 80
    for index in range(10):
        src = 0x5E64A + 14 * index
        dst = (
            base
            + MANUAL_SLOT_COMMANDER_ROSTER_OFFSET
            + MANUAL_SLOT_COMMANDER_RECORD_SIZE * index
        )
        data[dst : dst + 14] = rom[src : src + 14]
        for chapter, (unit, starter, choices) in JOINS.items():
            if index + 1 != unit or scenario <= chapter:
                continue
            if damaged and scenario == chapter + 1:
                data[dst : dst + 6] = bytes((starter, 19, damaged, 48, 40, 40))
            else:
                data[dst] = choices[1][0]
                data[dst + 2 : dst + 4] = bytes((1, 0))
        # Let the party survive repeated End Turns without hiring troops.
        if index + 1 in (1, 4, 5, 8) or (index == 6 and scenario > 8):
            data[dst + 5] = 32
    check = base + MANUAL_SLOT_CHECKSUM_OFFSET
    data[check : check + 2] = manual_slot_checksum(data, base).to_bytes(2, "big")
    return data


class Genesis:
    def __init__(self, core, rom, slot, tmp):
        self.lib = lib = ct.CDLL(str(core.resolve()))
        self.key = None
        self.callbacks = []
        self.frames = 0
        system = bytes(Path(tmp))

        def environment(cmd, ptr):
            if cmd == 10:  # SET_PIXEL_FORMAT
                return True
            if cmd in (9, 30, 31):
                ct.cast(ptr, ct.POINTER(ct.c_char_p))[0] = system
                return True
            if cmd == 3:
                ct.c_bool.from_address(ptr).value = False
                return True
            return False

        def bind(name, func, *signature):
            callback = ct.CFUNCTYPE(*signature)(func)
            self.callbacks.append(callback)
            getattr(lib, "retro_set_" + name)(callback)

        bind("environment", environment, ct.c_bool, U, P)
        bind("video_refresh", lambda *_: None, None, P, U, U, S)
        bind("audio_sample", lambda *_: None, None, ct.c_int16, ct.c_int16)
        bind("audio_sample_batch", lambda _, n: n, S, P, S)
        bind("input_poll", lambda: None, None)
        bind(
            "input_state",
            lambda port, dev, idx, key: int(port == 0 and key == self.key),
            ct.c_int16,
            U,
            U,
            U,
            U,
        )
        lib.retro_init()
        lib.retro_load_game.restype = ct.c_bool
        game = GameInfo(bytes(rom.resolve()), None, 0, None)
        if not lib.retro_load_game(ct.byref(game)):
            raise RuntimeError("Core failed to load the ROM")
        lib.retro_set_controller_port_device(0, 1)
        lib.retro_get_memory_data.restype = P
        lib.retro_get_memory_size.restype = S
        lib.retro_serialize_size.restype = S
        lib.retro_serialize.restype = lib.retro_unserialize.restype = ct.c_bool

        def memory(i):
            return (ct.c_uint8 * lib.retro_get_memory_size(i)).from_address(
                lib.retro_get_memory_data(i)
            )

        self.ram, self.save = memory(2), memory(0)
        if len(self.ram) != 65536 or len(self.save) < 16384:
            raise RuntimeError("Unexpected Genesis Plus GX memory layout")
        self.save[1:0x4000:2] = slot

    def byte(self, address):
        return self.ram[address ^ 1]  # GX exposes 68000 words in host byte order

    def word(self, address):
        return (self.byte(address) << 8) | self.byte(address + 1)

    def write(self, address, value):
        self.ram[address ^ 1] = value

    def callback(self):
        return (self.word(0x8004) << 16) | self.word(0x8006)

    def run(self, n, key=None):
        self.key = key
        for _ in range(n):
            self.lib.retro_run()
        self.frames += n

    def tap(self, key=CONFIRM, duration=10):
        self.run(3, key)
        self.run(duration - 3)

    def wait(self, *callbacks, limit=3500):
        for _ in range(limit):
            if self.callback() in callbacks:
                return
            self.tap()
        raise RuntimeError(
            f"Timeout at callback {self.callback():06X}, frame {self.frames}"
        )

    def deploy(self, scenario):
        self.run(150)
        for _ in range(3):
            self.tap(START, 80)
        self.run(100)
        for _ in range(2):
            self.tap(START, 80)
        self.tap(DOWN, 15)
        self.tap(CONFIRM, 60)
        self.tap(DOWN, 15)
        self.tap(CONFIRM, 100)
        assert self.word(0xA49C) == scenario
        self.run(100)
        self.tap(CONFIRM, 120)
        for _ in range(500):
            self.run(10, CONFIRM)
            if self.callback() == 0x249F8:
                break
        self.run(130)
        assert self.callback() == 0x249F8
        for key in (UP, CONFIRM, DOWN, DOWN, CONFIRM, DOWN, DOWN, CONFIRM):
            self.tap(key, 65)

    def end_turn(self):
        for key in (START, UP, CONFIRM):
            self.tap(key, 40)

    def unit(self, commander):
        return next(
            a
            for a in range(0x603C, 0x603C + 20 * 96, 96)
            if self.byte(a + 1) == commander
        )


def verify(g, chapter, damaged, old, early, rom):
    commander, starter, choices = JOINS[chapter]
    scenario = chapter + bool(damaged)
    g.deploy(scenario)
    unit = g.unit(commander)
    level, exp = unit + 46, unit + 47
    trace = []
    if not damaged:
        g.wait(FIELD)
        g.run(15)
        for key in (START, UP, UP, CONFIRM, CONFIRM, DOWN, DOWN, CONFIRM, BACK, BACK):
            g.tap(key, 40)
        assert (g.byte(unit), g.byte(level)) == (starter, 10)
        if chapter == 10:
            # No writes to the battlefield until after the actual NPC fights.
            for _ in range(3 if early else 5):
                g.end_turn()
                g.wait(FIELD)
                g.run(10)
                trace.append((g.byte(level), g.byte(exp)))
            if early:
                assert trace[-1] == (10, 15), trace
            elif old:
                assert trace[-1][0] > 10, trace
            else:
                assert trace[-1][0] == 10 and trace[-1][1] >= 24, trace
        else:
            if chapter == 7:
                g.write(0xA5F1, 5)  # trigger Keith's turn-six arrival
                g.end_turn()
                g.wait(FIELD)
                g.run(20)
            # Stress the same pre-result scan with at least two full bars.
            g.write(exp, 64)
        # Mark only the remaining enemy groups defeated, then use End Turn.
        for index in range(*{7: (10, 18), 10: (8, 18), 11: (7, 17)}[chapter]):
            enemy = 0x603C + index * 96
            g.write(enemy + 2, g.byte(enemy + 2) | 128)
            g.write(enemy + 3, 0)
            g.write(enemy + 6, 255)
        g.end_turn()

    roster = 0xA4CC + 24 * (commander - 1)
    for _ in range(1200):
        if (
            g.word(0xAA00) == commander
            and g.word(0xAA02) == choices[0][0]
            and g.word(0xAA04) == choices[1][0]
        ):
            break
        if g.word(0xA49C) != scenario or g.callback() == FIELD:
            break
        g.tap()
    if old and not early:
        assert g.byte(unit) == starter and g.byte(level) > 10
        assert g.byte(roster + 2) > 10
        return {"turns": trace, "stuck": g.byte(level)}
    g.run(160)
    assert g.callback() == 0x25536 and g.byte(level) == 10, (
        g.callback(),
        g.byte(level),
    )
    if damaged:
        # A starter that overran the growth table can also have invalid
        # stats. Check both current MP and the persistent maximum.
        src = 0x5E64A + 14 * (commander - 1)
        expected = rom[src : src + 6]
        actual = bytes(g.byte(unit + n) for n in (0, 0x39, 46, 47, 0x3A, 0x3B))
        assert actual == expected, (actual.hex(), expected.hex())
        assert g.byte(roster + 1) == expected[1]
    assert tuple(g.word(0xAA02 + 2 * i) for i in range(3)) == tuple(
        row[0] for row in choices
    )
    g.tap(CONFIRM, 100)
    assert g.callback() == 0x24F72
    # First choice is uninterrupted. Replaying the other choices also tests
    # restoring a menu after its SRAM pending byte has already been consumed.
    state = ct.create_string_buffer(g.lib.retro_serialize_size())
    assert g.lib.retro_serialize(state, len(state))
    results = []
    for index, expected in enumerate(choices):
        if index:
            assert g.lib.retro_unserialize(state, len(state))
        for _ in range(index):
            g.tap(DOWN, 30)
        g.tap(CONFIRM, 25)
        g.wait(FIELD if damaged else 0xCEC4, 0xCEFE, 0x29968, limit=300)
        result = g.byte(unit), g.byte(level), g.byte(exp)
        assert result == expected, (result, expected, g.frames)
        if not damaged:
            g.wait(0x29968, limit=300)
            assert (g.byte(roster), g.byte(roster + 2), g.byte(roster + 3)) == result
        results.append(result)
        if old:
            break
    return {"turns": trace, "choices": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--chapter", type=int, choices=JOINS, default=10)
    parser.add_argument(
        "--damaged",
        type=int,
        choices=(11, 12),
        help="Load next chapter with this starter LV",
    )
    parser.add_argument(
        "--old", action="store_true", help="Expect the v1.4.2 regression"
    )
    parser.add_argument(
        "--early",
        action="store_true",
        help="Clear chapter 10 before the NPC fills the gauge",
    )
    args = parser.parse_args()
    if not __debug__ or (args.early and (args.chapter != 10 or args.damaged)):
        parser.error(
            "Use normal Python assertions and --early only for an undamaged chapter 10"
        )
    rom = args.rom.read_bytes()
    slot = manual_slot(rom, args.chapter + bool(args.damaged), args.damaged)
    with tempfile.TemporaryDirectory() as tmp:
        game = Genesis(args.core, args.rom, slot, tmp)
        try:
            result = verify(game, args.chapter, args.damaged, args.old, args.early, rom)
            print(
                json.dumps(
                    dict(
                        rom=hashlib.sha256(rom).hexdigest(),
                        chapter=args.chapter,
                        damaged=args.damaged,
                        frames=game.frames,
                        **result,
                    )
                )
            )
        finally:
            game.lib.retro_unload_game()
            game.lib.retro_deinit()


if __name__ == "__main__":
    main()
