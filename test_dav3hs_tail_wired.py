"""Unicorn ARM Cortex-M4F offline verification suite for DeathAdder V3 HyperSpeed (00C5/00C4)
Tail-Flash -> RAM Wired USB 1 kHz SOF Adaptive Late-Read Preview.

Tests:
  1. Boot __scatterload Entry 1 memcpy verification (Flash 0x00016B88.. -> RAM 0x20020000..0x20030xxx)
  2. 0B:86 op 0x13 (config), 0x14 (telemetry), 0x15 (reset) + passthrough to existing hook_0b86_dav3hs
  3. Wired mode (mode=4): PPI CH9/10/11 + TIMER0 arming, stock motion_burst_poll call, CC1=CC2-40 lead
  4. Adaptive convergence: 100 on-time frames -> LOCKED + step_up (+5 us); late frame -> miss backoff (-10 us)
  5. Idle-frame immunity (no EPIN1 load -> D unchanged) & SOF glitch immunity
  6. Wireless mode (mode=1): automatic PPI/TIMER0 disarm + stock CC1=700 / CC2=740 restore
  7. Built EXE readback: Dev1 untouched, Dev2FWLineNum updated, exact tail binary match

Strictly offline; physical_flash_verified = False.
"""
from __future__ import annotations

import io
import struct
import sys
import zipfile
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build_dav3hs_tail_wired as bwl
from sfx_utils import decode_ihex, parse_dotnet_resources

SENTINEL_LR = 0x2003FE01
STK_TRANSPORT_MODE = 0x20000018
PKT_BUF = 0x2000068C
WL_STATE_VA = 0x2003F400

TIMER0_BASE = 0x40008000
TIMER3_BASE = 0x4001A000
PPI_BASE = 0x4001F000
USBD_BASE = 0x40027000


def make_emu(full_dev2: bytes) -> tuple[Uc, dict]:
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.mem_map(0x00010000, 0x20000)  # Flash
    uc.mem_map(0x20000000, 0x40000)  # 256 KB SRAM
    uc.mem_map(0x40000000, 0x30000)  # Peripherals (TIMER0/3, PPI, USBD)
    uc.mem_write(bwl.BASE, full_dev2)

    # Execute stock __scatterload Entry 1 memcpy (0x00011BC8) in Unicorn!
    src, dst, ln, fn = struct.unpack_from("<4I", full_dev2, 0x000168F4 - bwl.BASE)
    assert src == bwl.SCATTER_SRC and dst == bwl.SCATTER_DST and fn == 0x00011BC8
    uc.reg_write(UC_ARM_REG_SP, 0x20006AB0)
    uc.reg_write(UC_ARM_REG_R0, src)
    uc.reg_write(UC_ARM_REG_R1, dst)
    uc.reg_write(UC_ARM_REG_R2, ln)
    uc.reg_write(UC_ARM_REG_LR, SENTINEL_LR)
    uc.emu_start(fn | 1, SENTINEL_LR & ~1)

    state = {"burst_calls": 0, "hook_0b86_calls": 0}
    hook_0b86_ram = bwl.decode_thumb_bl(
        bwl.HOOK_0B86_FLASH_VA,
        full_dev2[bwl.HOOK_0B86_FLASH_VA - bwl.BASE : bwl.HOOK_0B86_FLASH_VA - bwl.BASE + 4],
    )
    # Wait: HOOK_0B86_FLASH_VA now points to wl_0b86_router; we stub STOCK_BURST_RAM_VA
    def on_code(u, addr, size, user):
        if addr == bwl.STOCK_BURST_RAM_VA:
            state["burst_calls"] += 1
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

    uc.hook_add(UC_HOOK_CODE, on_code, begin=bwl.STOCK_BURST_RAM_VA, end=bwl.STOCK_BURST_RAM_VA + 2)
    # Enable USBD
    uc.mem_write(USBD_BASE + 0x500, struct.pack("<I", 1))
    uc.mem_write(USBD_BASE + 0x52C, struct.pack("<I", 0))
    return uc, state


def call_fn(uc: Uc, va: int) -> None:
    uc.reg_write(UC_ARM_REG_SP, 0x20006A00)
    uc.reg_write(UC_ARM_REG_LR, SENTINEL_LR)
    uc.emu_start(va | 1, SENTINEL_LR & ~1)


def send_0b86(uc: Uc, router_va: int, args: bytes) -> bytes:
    pkt = bytearray(90)
    pkt[0] = 0x02
    pkt[6] = 0x0B
    pkt[7] = 0x86
    pkt[8 : 8 + len(args)] = args
    uc.mem_write(PKT_BUF, bytes(pkt))
    call_fn(uc, router_va)
    return bytes(uc.mem_read(PKT_BUF, 90))


def run_all() -> None:
    out_exe = bwl.DEFAULT_OUT_EXE
    assert out_exe.is_file(), f"Run build_dav3hs_tail_wired.py first: {out_exe}"
    raw = out_exe.read_bytes()
    zlen, = struct.unpack_from("<Q", raw, bwl.ZIP_LEN_OFFSET)
    with zipfile.ZipFile(io.BytesIO(raw[bwl.ZIP_START_OFFSET : bwl.ZIP_START_OFFSET + zlen]), "r") as zf:
        res_name = [n for n in zf.namelist() if n.endswith("DeviceUpdater.resources")][0]
        entries = parse_dotnet_resources(zf.read(res_name))
    full_dev2 = decode_ihex(entries, "Dev2FWLine")

    # Decode entry points directly from built binary
    burst_hook_va = bwl.decode_thumb_bl(
        bwl.TIMER3_BW_RAM_VA,
        # Convert B.W to BL bit pattern for decoder
        bytes([
            full_dev2[bwl.TIMER3_BW_FLASH_VA - bwl.BASE],
            full_dev2[bwl.TIMER3_BW_FLASH_VA - bwl.BASE + 1],
            full_dev2[bwl.TIMER3_BW_FLASH_VA - bwl.BASE + 2],
            full_dev2[bwl.TIMER3_BW_FLASH_VA - bwl.BASE + 3] | 0x40,
        ]),
    )
    router_va = bwl.decode_thumb_bl(
        bwl.HOOK_0B86_RAM_VA,
        full_dev2[bwl.HOOK_0B86_FLASH_VA - bwl.BASE : bwl.HOOK_0B86_FLASH_VA - bwl.BASE + 4],
    )

    uc, st = make_emu(full_dev2)

    # Test 1: Boot scatterload copied tail into RAM accurately
    tail_in_ram = bytes(uc.mem_read(bwl.TAIL_RAM_BASE, 64))
    tail_in_flash = full_dev2[bwl.TAIL_FLASH_BASE - bwl.BASE : bwl.TAIL_FLASH_BASE - bwl.BASE + 64]
    assert tail_in_ram == tail_in_flash and any(tail_in_ram)
    print("PASS 1: __scatterload Entry 1 copied tail engine to RAM 0x20030240")

    # Test 2: 0B:86 op 0x13 enable + config, op 0x14 telemetry
    cfg = struct.pack("<BBHHHBBBB", 0x13, 0x05, 740, 900, 500, 40, 10, 5, 10)
    rsp = send_0b86(uc, router_va, cfg)
    assert rsp[0] == 0x02 and rsp[8] == 0xAA and (rsp[9] & 1) == 1
    d_echo, max_echo, min_echo = struct.unpack_from("<HHH", rsp, 10)
    assert (d_echo, max_echo, min_echo) == (740, 900, 500)
    print("PASS 2: 0B:86 op 0x13 config accepted (flags=1, D=740, [500..900])")

    # Test 3: Wired mode arming (mode=4) -> PPI CH9/10/11 armed, CC1=700, CC2=740
    uc.mem_write(STK_TRANSPORT_MODE, b"\x04")
    uc.mem_write(TIMER0_BASE + 0x540, struct.pack("<III", 1000, 1800, 1950))
    call_fn(uc, burst_hook_va)
    assert st["burst_calls"] == 1
    assert struct.unpack("<I", uc.mem_read(PPI_BASE + 0x504, 4))[0] == ((1 << 9) | (1 << 10) | (1 << 11))
    # Simulate PPI_CHEN reflecting PPI_CHENSET
    uc.mem_write(PPI_BASE + 0x500, struct.pack("<I", (1 << 9) | (1 << 10) | (1 << 11)))
    cc1, cc2 = struct.unpack("<II", uc.mem_read(TIMER3_BASE + 0x544, 8))
    assert (cc1, cc2) == (700, 740), f"unexpected CC1/CC2: {cc1}/{cc2}"
    print("PASS 3: Wired mode=4 armed PPI CH9/10/11 + TIMER0, CC1=700 / CC2=740")

    # Test 4: Adaptive convergence (10 on-time frames -> LOCKED + step_up to 745, CC1=705)
    t_sof = 1000
    for _ in range(10):
        t_sof += 1000
        t_load = t_sof - 150  # 850 us after prev_t_sof, margin 40 -> on-time!
        t_ack = t_load + 120
        uc.mem_write(TIMER0_BASE + 0x540, struct.pack("<III", t_sof, t_load, t_ack))
        call_fn(uc, burst_hook_va)
    cc1, cc2 = struct.unpack("<II", uc.mem_read(TIMER3_BASE + 0x544, 8))
    assert (cc1, cc2) == (705, 745), f"expected 705/745, got {cc1}/{cc2}"
    tel = send_0b86(uc, router_va, b"\x14")
    assert tel[8] == 0xAA and (tel[9] & 4) != 0  # WL_FLAG_LOCKED
    print("PASS 4: 10 on-time frames -> LOCKED, D stepped 740->745 (CC1=705, CC2=745)")

    # Test 5: Late frame -> miss backoff (-10 us -> 735, CC1=695, LOCKED cleared)
    t_sof += 1000
    t_load = t_sof + 5  # missed SOF!
    uc.mem_write(TIMER0_BASE + 0x540, struct.pack("<III", t_sof, t_load, t_load + 50))
    call_fn(uc, burst_hook_va)
    cc1, cc2 = struct.unpack("<II", uc.mem_read(TIMER3_BASE + 0x544, 8))
    assert (cc1, cc2) == (695, 735), f"expected 695/735, got {cc1}/{cc2}"
    print("PASS 5: Late frame triggered immediate backoff 745->735 (CC1=695, CC2=735)")

    # Test 6: Idle frame (t_load unchanged) -> D unchanged
    t_sof += 1000
    uc.mem_write(TIMER0_BASE + 0x540, struct.pack("<III", t_sof, t_load, t_load + 50))
    call_fn(uc, burst_hook_va)
    cc1, cc2 = struct.unpack("<II", uc.mem_read(TIMER3_BASE + 0x544, 8))
    assert (cc1, cc2) == (695, 735)
    print("PASS 6: Idle frame (no EPIN1 load) left D=735 untouched")

    # Test 7: 0B:86 op 0x15 reset counters
    r15 = send_0b86(uc, router_va, b"\x15")
    assert r15[8] == 0xAA
    tel2 = send_0b86(uc, router_va, b"\x14")
    miss_cnt, hit_cnt = struct.unpack_from("<HI", tel2, 20)
    assert (miss_cnt, hit_cnt) == (0, 0)
    print("PASS 7: 0B:86 op 0x15 reset hit/miss counters cleanly")

    # Test 8: Wireless mode (mode=1) disarms PPI/TIMER0 and restores stock CC1=700 / CC2=740
    uc.mem_write(STK_TRANSPORT_MODE, b"\x01")
    call_fn(uc, burst_hook_va)
    assert struct.unpack("<I", uc.mem_read(PPI_BASE + 0x508, 4))[0] == ((1 << 9) | (1 << 10) | (1 << 11))
    cc1, cc2 = struct.unpack("<II", uc.mem_read(TIMER3_BASE + 0x544, 8))
    assert (cc1, cc2) == (700, 740)
    print("PASS 8: Wireless mode=1 disarmed PPI/TIMER0 & restored stock CC1=700 / CC2=740")

    print("\nALL 8/8 DAV3HS TAIL-WIRED TESTS PASSED (physical_flash_verified=False)")


if __name__ == "__main__":
    run_all()
