"""Stage 10 DeathAdder V3 HyperSpeed (00C5/00C4, v1.10.01_r1 Dev2) offline Unicorn verification.
Verifies:
  - Case 0: Sensor INIT + all 4 modes (M0..M3) SPI traces 100% byte-for-byte identical to stock
  - Case 1..10: Full 0B:86 WRITE/READ/BUSY/invalid/bad-XOR/QUERY/CLEAR/replay/16-slot/passthrough
Offline Unicorn simulation only. No real hardware or flashing claims.
"""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import struct
import subprocess
import sys
import zipfile

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_THUMB, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_SP,
)

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from sfx_utils import (
    ZIP_LEN_OFFSET,
    ZIP_START_OFFSET,
    decode_ihex,
    parse_dotnet_resources,
    resolve_stock_exe,
    resolve_tool,
)

OFFICIAL_EXE = resolve_stock_exe("DAV3HS_STOCK", "DeathAdderV3HyperSpeed_00C500C4_FirmwareUpdater_v1.10.01_r1.exe")
ZIG_EXE = resolve_tool("ZIG_EXE", "zig")

BASE = 0x00010000
SIZE = 0x16DC4
SP_INIT = 0x20006AB0

DISPATCH_ENTRY = 0x00020F54
REQ_FLAG = 0x2000000F
PKT_BUF = 0x2000068C
SPI_BUSY = 0x20000205

HOOK_CALL_SITE = 0x00020FD6
STOCK_0B_HANDLER = 0x000212C4

STOCK_SPI_READ = 0x000233E0
STOCK_SPI_WRITE = 0x00023448

INIT_TABLE = (0x0001773C, 0x00017AB2, 0x00017AAE)  # start, end, tail_bw
MODE_TABLES = [
    (0x00017D94, 0x00017EEA, 0x00017EE6),  # M0 (compacted for replay cave)
    (0x00017EEA, 0x00018040, 0x0001803C),  # M1 (untouched except tail_bw)
    (0x00018040, 0x0001817E, 0x0001817A),  # M2 (untouched except tail_bw)
    (0x0001817E, 0x000182BC, 0x000182B8),  # M3 (untouched except tail_bw)
]

PERSIST_RAM = 0x2003F000
MAGIC1 = 0x44334853
MAGIC2 = 0xB9CCB7AC


def load_dev2() -> bytes:
    raw = OFFICIAL_EXE.read_bytes()
    zlen, = struct.unpack_from("<Q", raw, ZIP_LEN_OFFSET)
    zf = zipfile.ZipFile(io.BytesIO(raw[ZIP_START_OFFSET : ZIP_START_OFFSET + zlen]), "r")
    ents = parse_dotnet_resources(zf.read("DeviceUpdater.resources"))
    dev2 = decode_ihex(ents, "Dev2FWLine")
    assert len(dev2) == SIZE, f"Unexpected Dev2 size: {len(dev2):#x}"
    return dev2


def encode_bl(src: int, dst: int) -> bytes:
    off = dst - (src + 4)
    assert -(1 << 24) <= off < (1 << 24) and (off & 1) == 0
    s = (off >> 24) & 1
    i1 = (off >> 23) & 1
    i2 = (off >> 22) & 1
    j1 = (1 ^ i1) ^ s
    j2 = (1 ^ i2) ^ s
    imm10 = (off >> 12) & 0x3FF
    imm11 = (off >> 1) & 0x7FF
    return struct.pack("<HH", 0xF000 | (s << 10) | imm10, 0xD000 | (j1 << 13) | (j2 << 11) | imm11)


def encode_bw(src: int, dst: int) -> bytes:
    off = dst - (src + 4)
    assert -(1 << 24) <= off < (1 << 24) and (off & 1) == 0
    s = (off >> 24) & 1
    i1 = (off >> 23) & 1
    i2 = (off >> 22) & 1
    j1 = (1 ^ i1) ^ s
    j2 = (1 ^ i2) ^ s
    imm10 = (off >> 12) & 0x3FF
    imm11 = (off >> 1) & 0x7FF
    return struct.pack("<HH", 0xF000 | (s << 10) | imm10, 0x9000 | (j1 << 13) | (j2 << 11) | imm11)


def compile_thumb(c_name: str, sym_name: bytes, out_name: str) -> bytes:
    src = HERE / c_name
    obj = HERE / f".{out_name}.o"
    out = HERE / out_name
    cmd = [
        str(ZIG_EXE), "cc",
        "-target", "thumb-freestanding-eabi",
        "-mcpu=cortex_m4",
        "-Oz", "-ffreestanding", "-fno-builtin", "-fno-exceptions", "-fno-unwind-tables",
        "-c", str(src), "-o", str(obj),
    ]
    subprocess.run(cmd, check=True)
    elf = obj.read_bytes()
    obj.unlink(missing_ok=True)
    e_shoff, = struct.unpack_from("<I", elf, 32)
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", elf, 46)
    shdrs = [struct.unpack_from("<10I", elf, e_shoff + i * e_shentsize) for i in range(e_shnum)]
    shstr = elf[shdrs[e_shstrndx][4] : shdrs[e_shstrndx][4] + shdrs[e_shstrndx][5]]

    def sname(off: int) -> bytes:
        return shstr[off : shstr.index(b"\x00", off)]

    text = None
    for sh in shdrs:
        nm = sname(sh[0])
        if nm == b".text":
            text = elf[sh[4] : sh[4] + sh[5]]
        elif nm.startswith(b".rel.text") and sh[5] > 0:
            raise AssertionError(f"Unexpected relocation in {c_name}")
    assert text and len(text) > 0
    sym_found = False
    for sh in shdrs:
        if sh[1] == 2:
            strtab = elf[shdrs[sh[6]][4] : shdrs[sh[6]][4] + shdrs[sh[6]][5]]
            for off in range(0, sh[5], 16):
                st_name, st_val, _, _, _, _ = struct.unpack_from("<IIIBBH", elf, sh[4] + off)
                if strtab[st_name : strtab.index(b"\x00", st_name)] == sym_name:
                    assert (st_val & ~1) == 0, f"{sym_name} not at offset 0: {st_val:#x}"
                    sym_found = True
    assert sym_found
    out.write_bytes(text)
    return text


def trace_fn_unicorn(
    img: bytes,
    start_addr: int,
    persist_bytes: bytes | None = None,
    sensor_init: dict | None = None,
) -> tuple[list[tuple[int, int]], dict]:
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    uc.mem_map(0x00000000, 0x40000)
    uc.mem_map(0x20000000, 0x40000)
    uc.mem_write(BASE, img)
    if persist_bytes:
        uc.mem_write(PERSIST_RAM, persist_bytes)
    uc.reg_write(UC_ARM_REG_SP, SP_INIT)
    STOP_ADDR = 0x2000FF00
    uc.reg_write(UC_ARM_REG_LR, STOP_ADDR | 1)

    sensor = dict(sensor_init or {})
    cur_bank = [0]
    spi_log: list[tuple[int, int]] = []

    def hook_code(u, addr, size, _):
        if addr == STOP_ADDR:
            u.emu_stop()
            return
        if addr == STOCK_SPI_WRITE:
            reg = u.reg_read(UC_ARM_REG_R0) & 0xFF
            val = u.reg_read(UC_ARM_REG_R1) & 0xFF
            spi_log.append((reg, val))
            if reg == 0x7F:
                cur_bank[0] = val
            else:
                sensor[(cur_bank[0], reg)] = val
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
            return
        if addr == STOCK_SPI_READ:
            reg = u.reg_read(UC_ARM_REG_R0) & 0xFF
            u.reg_write(UC_ARM_REG_R0, sensor.get((cur_bank[0], reg), 0x00))
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
            return

    uc.hook_add(UC_HOOK_CODE, hook_code)
    uc.emu_start(start_addr | 1, STOP_ADDR, count=50000)
    return spi_log, sensor


def compact_pure_table(mut: bytearray, start: int, end: int, pairs: list[tuple[int, int]], tail_redirect: bool) -> dict:
    """Emit compact Thumb loop for pure static SPI_WRITE table.
    If tail_redirect=True, last pair is emitted via movs r0,r1 + pop + b.w STOCK_SPI_WRITE (patchable).
    Otherwise all pairs run in loop + pop {r4, r5, pc}.
    """
    if tail_redirect:
        loop_pairs = pairs[:-1]
        last_r, last_v = pairs[-1]
        n = len(loop_pairs)
        tail_bw_va = start + 28
        data_va = (start + 32 + 3) & ~3
        adr_pc = (start + 2 + 4) & ~3
        adr_imm = (data_va - adr_pc) >> 2
        buf = bytearray()
        buf += struct.pack("<H", 0xB530)              # +0:  push {r4, r5, lr}
        buf += struct.pack("<H", 0xA400 | adr_imm)    # +2:  adr r4, data
        buf += struct.pack("<H", 0x2500 | n)          # +4:  movs r5, #n
        buf += struct.pack("<H", 0x7820)              # +6:  ldrb r0, [r4, #0]
        buf += struct.pack("<H", 0x7861)              # +8:  ldrb r1, [r4, #1]
        buf += struct.pack("<H", 0x3402)              # +10: adds r4, #2
        buf += encode_bl(start + 12, STOCK_SPI_WRITE) # +12: bl STOCK_SPI_WRITE
        buf += struct.pack("<H", 0x3D01)              # +16: subs r5, #1
        buf += struct.pack("<H", 0xD1F8)              # +18: bne +6
        buf += struct.pack("<H", 0x2000 | last_r)     # +20: movs r0, #last_r
        buf += struct.pack("<H", 0x2100 | last_v)     # +22: movs r1, #last_v
        buf += struct.pack("<HH", 0xE8BD, 0x4030)     # +24: pop.w {r4, r5, lr}
        buf += encode_bw(tail_bw_va, STOCK_SPI_WRITE) # +28: b.w STOCK_SPI_WRITE
        if start + len(buf) < data_va:
            buf += struct.pack("<H", 0xBF00)
        for r, v in loop_pairs:
            buf += bytes([r, v])
    else:
        n = len(pairs)
        tail_bw_va = None
        data_va = (start + 22 + 3) & ~3
        adr_pc = (start + 2 + 4) & ~3
        adr_imm = (data_va - adr_pc) >> 2
        buf = bytearray()
        buf += struct.pack("<H", 0xB530)              # +0:  push {r4, r5, lr}
        buf += struct.pack("<H", 0xA400 | adr_imm)    # +2:  adr r4, data
        buf += struct.pack("<H", 0x2500 | n)          # +4:  movs r5, #n
        buf += struct.pack("<H", 0x7820)              # +6:  ldrb r0, [r4, #0]
        buf += struct.pack("<H", 0x7861)              # +8:  ldrb r1, [r4, #1]
        buf += struct.pack("<H", 0x3402)              # +10: adds r4, #2
        buf += encode_bl(start + 12, STOCK_SPI_WRITE) # +12: bl STOCK_SPI_WRITE
        buf += struct.pack("<H", 0x3D01)              # +16: subs r5, #1
        buf += struct.pack("<H", 0xD1F8)              # +18: bne +6
        buf += struct.pack("<H", 0xBD30)              # +20: pop {r4, r5, pc}
        if start + len(buf) < data_va:
            buf += struct.pack("<H", 0xBF00)
        for r, v in pairs:
            buf += bytes([r, v])

    cave_start = (start + len(buf) + 3) & ~3
    spare = end - cave_start
    mut[start - BASE : end - BASE] = bytes(end - start)
    mut[start - BASE : start - BASE + len(buf)] = buf
    return {"start": start, "end": end, "pairs": len(pairs), "tail_bw": tail_bw_va, "cave": cave_start, "spare": spare}


def build_patched_image(stock_img: bytes) -> tuple[bytes, list[dict], bytes, bytes]:
    hook_code = compile_thumb("hook_0b86_dav3hs.c", b"overlay", "hook_0b86_dav3hs.thumb")
    replay_code = compile_thumb("replay_dav3hs.c", b"post_mode_tail", "replay_dav3hs.thumb")

    mut = bytearray(stock_img)
    init_pairs, _ = trace_fn_unicorn(stock_img, INIT_TABLE[0])
    m0_pairs, _ = trace_fn_unicorn(stock_img, MODE_TABLES[0][0])

    w_init = compact_pure_table(mut, INIT_TABLE[0], INIT_TABLE[1], init_pairs, tail_redirect=False)
    w_m0 = compact_pure_table(mut, MODE_TABLES[0][0], MODE_TABLES[0][1], m0_pairs, tail_redirect=True)

    assert len(hook_code) <= w_init["spare"], f"hook too big: {len(hook_code)} > {w_init['spare']}"
    assert len(replay_code) <= w_m0["spare"], f"replay too big: {len(replay_code)} > {w_m0['spare']}"

    assert mut[HOOK_CALL_SITE - BASE : HOOK_CALL_SITE - BASE + 4] == encode_bl(HOOK_CALL_SITE, STOCK_0B_HANDLER)
    tail_sites = [w_m0["tail_bw"], MODE_TABLES[1][2], MODE_TABLES[2][2], MODE_TABLES[3][2]]
    for tv in tail_sites:
        assert mut[tv - BASE : tv - BASE + 4] == encode_bw(tv, STOCK_SPI_WRITE), f"tail drift @ {tv:#x}"

    mut[w_init["cave"] - BASE : w_init["cave"] - BASE + len(hook_code)] = hook_code
    mut[w_m0["cave"] - BASE : w_m0["cave"] - BASE + len(replay_code)] = replay_code
    mut[HOOK_CALL_SITE - BASE : HOOK_CALL_SITE - BASE + 4] = encode_bl(HOOK_CALL_SITE, w_init["cave"])
    for tv in tail_sites:
        mut[tv - BASE : tv - BASE + 4] = encode_bw(tv, w_m0["cave"])
    return bytes(mut), [w_init, w_m0], hook_code, replay_code


def make_pkt(cmd_class: int, cmd_id: int, args: bytes, data_size: int | None = None, bad_xor: bool = False) -> bytes:
    pkt = bytearray(90)
    pkt[0] = 0x00
    pkt[1] = 0x1F
    pkt[5] = len(args) if data_size is None else data_size
    pkt[6] = cmd_class
    pkt[7] = cmd_id
    pkt[8 : 8 + len(args)] = args
    x = 0
    for b in pkt[2:88]:
        x ^= b
    pkt[88] = (x ^ 0xFF) if bad_xor else x
    return bytes(pkt)


def run_dispatch(img: bytes, pkt: bytes, persist_bytes: bytes | None = None, spi_busy: int = 0, sensor_init: dict | None = None) -> tuple[bytes, list[tuple[int, int]], bytes, dict, bool]:
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    uc.mem_map(0x00000000, 0x40000)
    uc.mem_map(0x20000000, 0x40000)
    uc.mem_write(BASE, img)
    uc.mem_write(REQ_FLAG, b"\x01")
    uc.mem_write(PKT_BUF, pkt)
    uc.mem_write(SPI_BUSY, bytes([spi_busy]))
    if persist_bytes:
        uc.mem_write(PERSIST_RAM, persist_bytes)
    uc.reg_write(UC_ARM_REG_SP, SP_INIT)
    STOP_ADDR = 0x2000FF00
    uc.reg_write(UC_ARM_REG_LR, STOP_ADDR | 1)

    sensor = dict(sensor_init or {})
    cur_bank = [0]
    spi_log: list[tuple[int, int]] = []
    stock_0b_called = [False]

    def hook_code(u, addr, size, _):
        if addr == STOP_ADDR:
            u.emu_stop()
            return
        if addr == STOCK_0B_HANDLER:
            stock_0b_called[0] = True
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
            return
        if addr == STOCK_SPI_WRITE:
            reg = u.reg_read(UC_ARM_REG_R0) & 0xFF
            val = u.reg_read(UC_ARM_REG_R1) & 0xFF
            spi_log.append((reg, val))
            if reg == 0x7F:
                cur_bank[0] = val
            else:
                sensor[(cur_bank[0], reg)] = val
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
            return
        if addr == STOCK_SPI_READ:
            reg = u.reg_read(UC_ARM_REG_R0) & 0xFF
            u.reg_write(UC_ARM_REG_R0, sensor.get((cur_bank[0], reg), 0x00))
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
            return

    uc.hook_add(UC_HOOK_CODE, hook_code)
    uc.emu_start(DISPATCH_ENTRY | 1, STOP_ADDR, count=50000)
    resp = bytes(uc.mem_read(PKT_BUF, 90))
    ram = bytes(uc.mem_read(PERSIST_RAM, 128))
    assert bytes(uc.mem_read(REQ_FLAG, 1)) == b"\x00"
    return resp, spi_log, ram, sensor, stock_0b_called[0]


def verify_xor(resp: bytes) -> bool:
    x = 0
    for b in resp[2:88]:
        x ^= b
    return resp[88] == x


def main() -> None:
    global OFFICIAL_EXE, ZIG_EXE
    ap = argparse.ArgumentParser(description="Offline Unicorn verification for DeathAdder V3 HyperSpeed 0B:86")
    ap.add_argument("--official", default=None, help="Path to stock DeathAdder V3 HyperSpeed updater EXE")
    ap.add_argument("--zig", default=None, help="Path to zig executable (or set ZIG_EXE)")
    args = ap.parse_args()
    if args.official:
        OFFICIAL_EXE = Path(args.official)
    if args.zig:
        ZIG_EXE = Path(args.zig)
    stock = load_dev2()
    patched, windows, hook_code, replay_code = build_patched_image(stock)
    assert hook_code.count(b"\xbf\xf3\x5f\x8f") >= 2, "Expected >= 2 Thumb-2 DMB SY barriers in hook_0b86_dav3hs.thumb"
    print(f"COMPILED hook_0b86_dav3hs.c (-Oz): {len(hook_code)}/{windows[0]['spare']} B @ 0x{windows[0]['cave']:X} sha256={hashlib.sha256(hook_code).hexdigest()}")
    print(f"COMPILED replay_dav3hs.c (-Oz): {len(replay_code)}/{windows[1]['spare']} B @ 0x{windows[1]['cave']:X} sha256={hashlib.sha256(replay_code).hexdigest()}")

    # Case 0: INIT + all 4 modes zero-drift vs stock
    for label, addr in [("INIT", INIT_TABLE[0])] + [(f"M{i}", MODE_TABLES[i][0]) for i in range(4)]:
        l1, s1 = trace_fn_unicorn(stock, addr)
        l2, s2 = trace_fn_unicorn(patched, addr)
        assert l1 == l2 and s1 == s2, f"{label} drift!"
    print("PASS Case 0: Sensor INIT + all 4 modes (M0..M3) SPI traces 100% byte-for-byte identical to stock")

    # Case 1: op=1 WRITE
    resp, lg, ram, sens, called = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([1, 5, 0x42, 0x55])))
    assert not called and resp[0] == 2 and verify_xor(resp) and resp[8:12] == bytes([0xAA, 5, 0x42, 0x55])
    assert lg == [(0x7F, 5), (0x42, 0x55), (0x7F, 0)] and sens[(5, 0x42)] == 0x55
    assert struct.unpack_from("<IIII", ram, 0) == (MAGIC1, MAGIC2, 1, 0x054255)
    print("PASS Case 1: 0B:86 op=1 WRITE 05:42=0x55 via 0x00020F54 (status=2, 0xAA, valid XOR, D3HS RAM persisted)")

    # Case 2: op=2 READ
    r1, lg1, ram1, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([2, 5, 0x42, 0])), sensor_init={(5, 0x42): 0x6A})
    assert r1[0] == 2 and verify_xor(r1) and r1[8:12] == bytes([0xAA, 5, 0x42, 0x6A]) and lg1 == [(0x7F, 5), (0x7F, 0)]
    assert struct.unpack_from("<I", ram1, 0)[0] == 0
    r2, lg2, _, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([2, 0, 0x10, 0])), sensor_init={(0, 0x10): 0x3C})
    assert r2[0] == 2 and r2[8:12] == bytes([0xAA, 0, 0x10, 0x3C]) and lg2 == []
    print("PASS Case 2: 0B:86 op=2 READ (bank 5 + bank 0 no-bank-switch, never persisted)")

    # Case 3: SPI_BUSY
    rb, lgb, _, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([1, 5, 0x42, 0x55])), spi_busy=1)
    assert rb[0] == 3 and verify_xor(rb) and rb[8] == 0xBB and lgb == []
    print("PASS Case 3: 0B:86 SPI_BUSY gate (status=3, 0xBB, valid XOR, 0 SPI TX)")

    # Case 4: 8 invalid inputs
    for args, dsz in [
        (bytes([0, 0, 0, 0]), 4), (bytes([5, 0, 0, 0]), 4),
        (bytes([1, 0x19, 0x10, 1]), 4), (bytes([1, 0, 0x7F, 1]), 4),
        (bytes([1, 0, 0x80, 1]), 4), (bytes([2, 0xFF, 0x10, 0]), 4),
        (bytes([1, 0, 0x10, 1]), 3), (bytes([1, 0, 0x10, 1]), 5),
    ]:
        ri, lgi, _, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, args, data_size=dsz))
        assert ri[0] == 5 and verify_xor(ri) and lgi == []
    print("PASS Case 4: 8 invalid 0B:86 inputs rejected (status=5, 0 SPI TX)")

    # Case 5: bad XOR
    rx, lgx, _, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([1, 5, 0x42, 0x55]), bad_xor=True))
    assert rx[0] == 3 and lgx == []
    print("PASS Case 5: bad XOR packet rejected at 0x00020F72 (status=3, 0 SPI TX)")

    # Case 6: QUERY & CLEAR
    rq, lgq, _, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([4, 0, 0, 0])), persist_bytes=ram)
    assert rq[0] == 2 and rq[8:12] == bytes([0xAA, 0, 0, 1]) and lgq == []
    rc, lgc, ram_clr, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([3, 0, 0, 0])), persist_bytes=ram)
    assert rc[0] == 2 and rc[8:12] == bytes([0xAA, 0, 0, 0]) and lgc == []
    rq2, _, _, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([4, 0, 0, 0])), persist_bytes=ram_clr)
    assert rq2[11] == 0
    print("PASS Case 6: 0B:86 op=4 QUERY (1->0) & op=3 CLEAR (status=2, 0xAA, 0 SPI TX)")

    # Case 7a: replay invalid slot restores Bank 0 before continue
    ram_inv = bytearray(128)
    struct.pack_into("<III", ram_inv, 0, MAGIC1, MAGIC2, 2)
    struct.pack_into("<I", ram_inv, 12, (0x19 << 16) | (0x10 << 8) | 0x11)
    struct.pack_into("<I", ram_inv, 16, (0x05 << 16) | (0x42 << 8) | 0x55)
    _, s_inv = trace_fn_unicorn(patched, MODE_TABLES[1][0], persist_bytes=bytes(ram_inv))
    assert (0x05, 0x42) in s_inv and s_inv[(0x05, 0x42)] == 0x55
    assert (0x00, 0x7F) not in s_inv
    # Case 7b: op=2 READ with val!=0 is accepted
    r_val, lg_val, _, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([2, 5, 0x42, 0x99])), sensor_init={(5, 0x42): 0x6A})
    assert r_val[0] == 2 and r_val[8:12] == bytes([0xAA, 5, 0x42, 0x6A]) and lg_val == [(0x7F, 5), (0x7F, 0)]
    # Case 7c: op=0x1F exact 17-byte length only
    r_1f_exact, lg_1f_exact, _, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([0x1F]) + bytes(16)))
    assert r_1f_exact[0] == 2 and r_1f_exact[8] == 0xAA and lg_1f_exact == []
    r_1f_long, lg_1f_long, _, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([0x1F]) + bytes(17), data_size=18))
    assert r_1f_long[0] == 5 and lg_1f_long == []
    # Case 7d: decode_ihex empty mem returns b"" and fills NOR holes with 0xFF
    assert decode_ihex({}, "Dev2FWLine") == b""
    assert decode_ihex({"Dev2FWLine0": {"val": ":0100000011EE"}, "Dev2FWLine1": {"val": ":0100030022DA"}, "Dev2FWLine2": {"val": ":00000001FF"}}, "Dev2FWLine") == b"\x11\xFF\xFF\x22"
    # Case 7: All 4 modes replay persisted entries
    entries = [(0x05, 0x61, 0x22), (0x00, 0x40, 0x80), (0x07, 0x42, 0x99)]
    ram_m = bytearray(128)
    struct.pack_into("<III", ram_m, 0, MAGIC1, MAGIC2, len(entries))
    for i, (b, r, v) in enumerate(entries):
        struct.pack_into("<I", ram_m, 12 + i * 4, (b << 16) | (r << 8) | v)
    for i in range(4):
        _, s = trace_fn_unicorn(patched, MODE_TABLES[i][0], persist_bytes=bytes(ram_m))
        assert s[(0x05, 0x61)] == 0x22 and s[(0x00, 0x40)] == 0x80 and s[(0x07, 0x42)] == 0x99
    print("PASS Case 7: All 4 modes (M0..M3) -> post_mode_tail replay persisted overrides cleanly")

    # Case 8: CLEAR disables replay
    _, s_stk = trace_fn_unicorn(stock, MODE_TABLES[1][0])
    _, s_clr = trace_fn_unicorn(patched, MODE_TABLES[1][0], persist_bytes=ram_clr)
    assert s_clr == s_stk
    print("PASS Case 8: op=3 CLEAR disables replay cleanly (M1 restores exact stock sensor state)")

    # Case 9: 16-slot full table & upsert
    ram16 = bytearray(128)
    struct.pack_into("<III", ram16, 0, MAGIC1, MAGIC2, 16)
    for i in range(16):
        struct.pack_into("<I", ram16, 12 + i * 4, (5 << 16) | ((0x10 + i) << 8) | i)
    rf, lgf, _, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([1, 5, 0x50, 0x99])), persist_bytes=bytes(ram16))
    assert rf[0] == 3 and rf[8] == 0xEE and lgf == []
    ru, _, ram16u, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([1, 5, 0x15, 0x77])), persist_bytes=bytes(ram16))
    assert ru[0] == 2 and ru[8:12] == bytes([0xAA, 5, 0x15, 0x77])
    assert struct.unpack_from("<I", ram16u, 12 + 5 * 4)[0] == 0x051577
    print("PASS Case 9: 16-slot full table returns status=3/0xEE (0 SPI TX) while existing-key upsert succeeds")

    # Case 10: stock 0x0B passthrough
    for cid in (0x01, 0x04, 0x05, 0x81, 0x85):
        r, lg, _, _, called = run_dispatch(patched, make_pkt(0x0B, cid, bytes([0, 0, 0, 0])))
        assert called and r[0] == 2 and lg == []
    print("PASS Case 10: 5 stock 0x0B commands pass through cleanly to 0x000212C5")

    # Case 11: op=0x1F auth fingerprint (valid 17B + short <17 reject + zero plaintext in thumb)
    r1f, lg1f, _, _, c1f = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([0x1F]) + bytes(16)))
    assert not c1f and r1f[0] == 2 and r1f[8] == 0xAA and lg1f == []
    fp = bytes(r1f[9:25])
    assert fp[:4] == b"SY\x01E" and fp[4:14] == bytes(b ^ 0x5A for b in bytes([0x2B,0x33,0x37,0x35,0x29,0x3B,0x31,0x2F,0x23,0x2F]))
    x = 0xA5
    for b in fp[:14]:
        x ^= b
    assert fp[14] == x and fp[15] == (sum(fp[:14]) & 0xFF)
    r1fs, lg1fs, _, _, _ = run_dispatch(patched, make_pkt(0x0B, 0x86, bytes([0x1F]) + bytes(15), data_size=16))
    assert r1fs[0] == 5 and lg1fs == []
    assert bytes(b ^ 0x5A for b in bytes([0x2B,0x33,0x37,0x35,0x29,0x3B,0x31,0x2F,0x23,0x2F])) not in hook_code
    print("PASS Case 11: 0B:86 op=0x1F auth fingerprint valid 17B + short<17 reject + zero plaintext")
    print("PASS ALL STAGE 10 DAV3HS DISPATCH (12/12): 100% green (offline Unicorn simulation only, no real hardware)")


if __name__ == "__main__":
    main()
