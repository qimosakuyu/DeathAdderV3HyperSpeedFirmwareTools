"""Offline Tail-Flash -> RAM Wired SOF Late-Read builder for Razer DeathAdder V3 HyperSpeed (00C5/00C4, v1.10.01_r1).

Builds on top of build_dav3hs_exe_offline.py / test_dav3hs_dispatch.py WITHOUT modifying
hook_0b86_dav3hs.c or replay_dav3hs.c:
  1. Builds the verified 93,636 B 0B:86 + replay Dev2 image (0x00010000..0x00026DC4).
  2. Compiles wired_lateread_dav3hs.c linked at RAM 0x20030240 (copied from blank tail Flash
     0x00026DC8 by stock __scatterload Entry 1 @ 0x000168F4, src=0x00016B88, dst=0x20020000).
  3. Updates ONLY three sites in Dev2:
       - 0x000168FC: scatter-load Entry 1 length 0x0001023C -> 0x00010240 + len(tail_bytes)
       - 0x0001849A (RAM 0x20021912): B.W 0x2002BD64 -> B.W wl_wired_burst_hook
       - 0x00020FD6 (RAM 0x2002A44E): BL hook_0b86_dav3hs -> BL wl_0b86_router
  4. Re-serializes DeviceUpdater.resources (.NET Resource v2), updating modified stock IHEX lines,
     appending 16-byte IHEX records for 0x00026DC4.. (4B pad + tail engine), updating Dev2FWLineNum,
     and verifying via Windows .NET ResourceReader.

Strictly offline: never runs any vendor updater and never touches hardware.
physical_flash_verified = False.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GH_VFT = HERE.parent / "gh-vft"
for p in (str(HERE), str(GH_VFT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import build_dav3hs_exe_offline as bd
import test_dav3hs_dispatch as td
from sfx_utils import ZIP_LEN_OFFSET, ZIP_START_OFFSET, calc_pe_checksum, decode_ihex, parse_dotnet_resources
from tail_flash_resources import (
    TYPE_INT32,
    TYPE_STRING,
    append_dev2_tail_blocks,
    make_ihex_record,
    parse_resources_v2,
    serialize_resources_v2,
    verify_with_dotnet_reader,
)

BASE = td.BASE  # 0x00010000
SIZE = td.SIZE  # 0x16DC4 (end = 0x00026DC4)
STOCK_END = BASE + SIZE  # 0x00026DC4
SCATTER_LEN_VA = 0x000168FC
SCATTER_SRC = 0x00016B88
SCATTER_DST = 0x20020000
SCATTER_ORIG_LEN = 0x0001023C
RAM_DELTA = SCATTER_DST - SCATTER_SRC  # 0x20009478

TAIL_FLASH_BASE = 0x00026DC8  # 4-byte pad at 0x00026DC4..0x00026DC8
TAIL_RAM_BASE = TAIL_FLASH_BASE + RAM_DELTA  # 0x20030240
SAFE_TAIL_MAX = 0x0007F000

TIMER3_BW_FLASH_VA = 0x0001849A
TIMER3_BW_RAM_VA = TIMER3_BW_FLASH_VA + RAM_DELTA  # 0x20021912
STOCK_BURST_FLASH_VA = 0x000228EC
STOCK_BURST_RAM_VA = STOCK_BURST_FLASH_VA + RAM_DELTA  # 0x2002BD64

HOOK_0B86_FLASH_VA = td.HOOK_CALL_SITE  # 0x00020FD6
HOOK_0B86_RAM_VA = HOOK_0B86_FLASH_VA + RAM_DELTA  # 0x2002A44E

STOCK_VER = "1.10.01"
GATE_VER = "1.99.00"
DEFAULT_OFFICIAL_EXE = Path(os.environ.get("RAZER_OFFICIAL_DIR", ".")) / "DeathAdderV3HyperSpeed_00C500C4_FirmwareUpdater_v1.10.01_r1.exe"
DEFAULT_OUT_EXE = HERE / "DeathAdderV3HyperSpeed_v1.99.00_tail_wired_preview.exe"


def _find_arm_tool(name: str) -> str:
    hit = shutil.which(name)
    if hit:
        return hit
    candidates = [
        Path(r"C:\Program Files (x86)\Arm GNU Toolchain arm-none-eabi\13.3 rel1\bin") / f"{name}.exe",
        Path(r"C:\Program Files (x86)\Arm GNU Toolchain arm-none-eabi\14.2 rel1\bin") / f"{name}.exe",
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    raise FileNotFoundError(f"ARM toolchain binary not found: {name}")


def encode_thumb_b(src: int, dst: int, is_bl: bool) -> bytes:
    off = dst - (src + 4)
    assert -(1 << 24) <= off < (1 << 24) and (off & 1) == 0, f"branch out of range: {src:#x} -> {dst:#x}"
    s = (off >> 24) & 1
    i1 = (off >> 23) & 1
    i2 = (off >> 22) & 1
    j1 = (~(i1 ^ s)) & 1
    j2 = (~(i2 ^ s)) & 1
    imm10 = (off >> 12) & 0x3FF
    imm11 = (off >> 1) & 0x7FF
    hw1 = 0xF000 | (s << 10) | imm10
    hw2 = (0xD000 if is_bl else 0x9000) | (j1 << 13) | (j2 << 11) | imm11
    return struct.pack("<HH", hw1, hw2)


def decode_thumb_bl(src: int, raw4: bytes) -> int:
    hw1, hw2 = struct.unpack("<HH", raw4)
    assert (hw1 & 0xF800) == 0xF000 and (hw2 & 0xD000) == 0xD000, f"not BL at {src:#x}: {raw4.hex()}"
    s = (hw1 >> 10) & 1
    j1 = (hw2 >> 13) & 1
    j2 = (hw2 >> 11) & 1
    i1 = (~(j1 ^ s)) & 1
    i2 = (~(j2 ^ s)) & 1
    imm = (s << 24) | (i1 << 23) | (i2 << 22) | ((hw1 & 0x3FF) << 12) | ((hw2 & 0x7FF) << 1)
    if s:
        imm -= 1 << 25
    return (src + 4 + imm) & 0xFFFFFFFF


def compile_tail_wired(fn_dav3hs_0b86_ram: int, elf_out: Path) -> tuple[bytes, dict[str, int]]:
    gcc = _find_arm_tool("arm-none-eabi-gcc")
    objcopy = _find_arm_tool("arm-none-eabi-objcopy")
    nm = _find_arm_tool("arm-none-eabi-nm")
    c_src = HERE / "wired_lateread_dav3hs.c"
    ld_src = HERE / "wired_lateread_dav3hs.ld"

    with tempfile.TemporaryDirectory() as tmp:
        bin_path = Path(tmp) / "tail.bin"
        cmd = [
            gcc,
            "-mcpu=cortex-m4",
            "-mthumb",
            "-Os",
            "-ffreestanding",
            "-fno-builtin",
            "-fno-exceptions",
            "-fno-unwind-tables",
            "-nostdlib",
            "-Wall",
            "-Wextra",
            f"-DFN_DAV3HS_0B86=0x{fn_dav3hs_0b86_ram:08X}U",
            "-T",
            str(ld_src),
            str(c_src),
            "-o",
            str(elf_out),
        ]
        subprocess.run(cmd, check=True)
        subprocess.run([objcopy, "-O", "binary", str(elf_out), str(bin_path)], check=True)
        nm_out = subprocess.check_output([nm, "-n", str(elf_out)], text=True)
        tail_bin = bin_path.read_bytes()

    syms: dict[str, int] = {}
    for ln in nm_out.splitlines():
        parts = ln.split()
        if len(parts) == 3 and parts[2] in ("wl_wired_burst_hook", "wl_0b86_router", "wl_cmd_handler"):
            syms[parts[2]] = int(parts[0], 16)
    assert "wl_wired_burst_hook" in syms and "wl_0b86_router" in syms, f"missing symbols: {syms}"
    # 4-byte align for word-wise __scatterload memcpy
    pad = (-len(tail_bin)) & 3
    tail_bin += b"\x00" * pad
    assert len(tail_bin) <= 0x1000, f"tail too big: {len(tail_bin)}"
    return tail_bin, syms


def patch_resources_with_tail(
    res_bytes: bytes,
    dev2_main: bytes,
    tail_addr: int,
    tail_bytes: bytes,
    gate_ver: str,
) -> tuple[bytes, dict]:
    assert len(dev2_main) == SIZE
    assert STOCK_END <= tail_addr and tail_addr + len(tail_bytes) <= SAFE_TAIL_MAX
    header, entries = parse_resources_v2(res_bytes)

    ver_tc, ver_val = entries["DevFWVer2"]
    assert ver_tc == TYPE_STRING and ver_val == STOCK_VER, f"unexpected DevFWVer2: {ver_val}"
    entries["DevFWVer2"] = (TYPE_STRING, gate_ver)

    line_items = sorted(
        (int(k[10:]), k, entries[k][1])
        for k in entries
        if k.startswith("Dev2FWLine") and k[10:].isdigit()
    )
    orig_count = len(line_items)
    assert entries["Dev2FWLineNum"] == (TYPE_INT32, orig_count)

    cur = 0
    patched_stock_lines = 0
    for _, key, raw_line in line_items:
        s = raw_line.strip()
        rec = bytes.fromhex(s[1:])
        n, addr, kind, payload = rec[0], int.from_bytes(rec[1:3], "big"), rec[3], rec[4:-1]
        if kind == 4:
            cur = int.from_bytes(payload, "big") << 16
            continue
        if kind == 2:
            cur = int.from_bytes(payload, "big") << 4
            continue
        if kind != 0:
            continue
        va = cur + addr
        if BASE <= va < BASE + len(dev2_main):
            np = dev2_main[va - BASE : va - BASE + n]
            if np != payload:
                entries[key] = (TYPE_STRING, make_ihex_record(addr, 0x00, np))
                patched_stock_lines += 1

    new_entries = append_dev2_tail_blocks(
        entries,
        [(tail_addr, tail_bytes)],
        safe_min=STOCK_END,
        safe_max=SAFE_TAIL_MAX,
    )
    new_count = new_entries["Dev2FWLineNum"][1]
    new_res = serialize_resources_v2(header, new_entries)
    return new_res, {
        "orig_lines": orig_count,
        "new_lines": new_count,
        "appended_lines": new_count - orig_count,
        "patched_stock_lines": patched_stock_lines,
        "total_entries": len(new_entries),
    }


def build_tail_wired_exe(
    official_exe: Path = DEFAULT_OFFICIAL_EXE,
    out_exe: Path = DEFAULT_OUT_EXE,
    txpower8: bool = False,
) -> dict:
    raw = official_exe.read_bytes()
    orig_zip_len, = struct.unpack_from("<Q", raw, ZIP_LEN_OFFSET)
    zip_off = ZIP_START_OFFSET
    with zipfile.ZipFile(io.BytesIO(raw[zip_off : zip_off + orig_zip_len]), "r") as zf:
        res_name = [n for n in zf.namelist() if n.endswith("DeviceUpdater.resources")][0]
        res_bytes = zf.read(res_name)

    entries_orig = parse_dotnet_resources(res_bytes)
    stock_dev2 = decode_ihex(entries_orig, "Dev2FWLine")
    assert len(stock_dev2) == SIZE, f"stock size mismatch: {len(stock_dev2)}"

    # 1. Build existing 0B:86 + replay unlock image without touching hook_0b86_dav3hs.c
    base_patched, _, _, _ = td.build_patched_image(stock_dev2)
    mut = bytearray(base_patched)
    assert mut[bd.INTERNAL_VER_VA - BASE : bd.INTERNAL_VER_VA - BASE + 3] == bd.INTERNAL_VER_STOCK
    mut[bd.INTERNAL_VER_VA - BASE : bd.INTERNAL_VER_VA - BASE + 3] = bd.INTERNAL_VER_PATCHED
    if txpower8:
        for va in bd.TXPOWER_PATCH_VAS:
            assert mut[va - BASE : va - BASE + 2] == b"\x04\x21"
            mut[va - BASE : va - BASE + 2] = b"\x08\x21"

    # Decode existing 0B:86 hook Flash address -> RAM address
    hook_0b86_flash = decode_thumb_bl(
        HOOK_0B86_FLASH_VA,
        bytes(mut[HOOK_0B86_FLASH_VA - BASE : HOOK_0B86_FLASH_VA - BASE + 4]),
    )
    hook_0b86_ram = hook_0b86_flash + RAM_DELTA

    # 2. Compile tail wired engine linked at RAM 0x20030240
    elf_out = HERE / "wired_lateread_dav3hs.elf"
    tail_bin, syms = compile_tail_wired(hook_0b86_ram, elf_out)

    # 3. Verify & patch scatter-load Entry 1 length, TIMER3 B.W, and 0B:86 BL
    orig_len, = struct.unpack_from("<I", mut, SCATTER_LEN_VA - BASE)
    assert orig_len == SCATTER_ORIG_LEN, f"scatter len drift: {orig_len:#x}"
    new_scatter_len = (TAIL_FLASH_BASE - SCATTER_SRC) + len(tail_bin)
    struct.pack_into("<I", mut, SCATTER_LEN_VA - BASE, new_scatter_len)

    exp_bw = encode_thumb_b(TIMER3_BW_RAM_VA, STOCK_BURST_RAM_VA, is_bl=False)
    cur_bw = bytes(mut[TIMER3_BW_FLASH_VA - BASE : TIMER3_BW_FLASH_VA - BASE + 4])
    assert cur_bw == exp_bw, f"TIMER3 B.W drift: {cur_bw.hex()} vs {exp_bw.hex()}"
    mut[TIMER3_BW_FLASH_VA - BASE : TIMER3_BW_FLASH_VA - BASE + 4] = encode_thumb_b(
        TIMER3_BW_RAM_VA, syms["wl_wired_burst_hook"], is_bl=False
    )

    mut[HOOK_0B86_FLASH_VA - BASE : HOOK_0B86_FLASH_VA - BASE + 4] = encode_thumb_b(
        HOOK_0B86_RAM_VA, syms["wl_0b86_router"], is_bl=True
    )

    # 4. Pack 4B pad (0x00026DC4..0x00026DC8) + tail_bin into trailing blank Flash
    tail_payload = b"\xff\xff\xff\xff" + tail_bin
    new_res, res_stats = patch_resources_with_tail(
        res_bytes, bytes(mut), STOCK_END, tail_payload, GATE_VER
    )
    verify_with_dotnet_reader(new_res, {"COUNT": res_stats["total_entries"], "DEV2NUM": res_stats["new_lines"], "DEV2VER": GATE_VER})

    # 5. Rebuild SFX ZIP + PE checksum
    out_zip_buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw[zip_off : zip_off + orig_zip_len]), "r") as zin:
        with zipfile.ZipFile(out_zip_buf, "w") as zout:
            for info in zin.infolist():
                data = new_res if info.filename == res_name else zin.read(info.filename)
                zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                zi.compress_type = info.compress_type
                zi.external_attr = info.external_attr
                zout.writestr(zi, data)
    new_zip = out_zip_buf.getvalue()
    sfx_mut = bytearray(raw[:zip_off] + new_zip + raw[zip_off + orig_zip_len:])
    assert zip_off == ZIP_START_OFFSET, f"zip_off {zip_off} != {ZIP_START_OFFSET}"
    struct.pack_into("<Q", sfx_mut, ZIP_LEN_OFFSET, len(new_zip))
    pe_off, = struct.unpack_from("<I", sfx_mut, 0x3C)
    csum_off = pe_off + 24 + 64
    struct.pack_into("<I", sfx_mut, csum_off, 0)
    struct.pack_into("<I", sfx_mut, csum_off, calc_pe_checksum(bytes(sfx_mut)))

    out_exe.write_bytes(sfx_mut)

    # 6. Full readback verification (including Dev1 untouched)
    rb_raw = out_exe.read_bytes()
    with zipfile.ZipFile(io.BytesIO(rb_raw[zip_off : zip_off + len(new_zip)]), "r") as zrb:
        rb_res = zrb.read(res_name)
    _, rb_v2 = parse_resources_v2(rb_res)
    _, orig_v2 = parse_resources_v2(res_bytes)
    for k, v in orig_v2.items():
        if k.startswith("Dev1FWLine") or k in ("Dev1FWLineNum", "DevFWVer1"):
            assert rb_v2[k] == v, f"Dev1 modified: {k}"

    rb_entries = parse_dotnet_resources(rb_res)
    rb_dev2 = decode_ihex(rb_entries, "Dev2FWLine")
    expected_full = bytes(mut) + tail_payload
    assert rb_dev2 == expected_full, f"readback mismatch: {len(rb_dev2)} vs {len(expected_full)}"

    sha = hashlib.sha256(rb_raw).hexdigest()
    return {
        "out_exe": str(out_exe),
        "exe_size": len(rb_raw),
        "sha256": sha,
        "tail_flash_start": TAIL_FLASH_BASE,
        "tail_flash_end": TAIL_FLASH_BASE + len(tail_bin),
        "tail_ram_start": TAIL_RAM_BASE,
        "tail_ram_end": TAIL_RAM_BASE + len(tail_bin),
        "tail_len": len(tail_bin),
        "new_scatter_len": new_scatter_len,
        "syms": syms,
        "res_stats": res_stats,
        "physical_flash_verified": False,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--official", type=Path, default=DEFAULT_OFFICIAL_EXE)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_EXE)
    ap.add_argument("--txpower8", action="store_true")
    args = ap.parse_args()
    info = build_tail_wired_exe(args.official, args.out, txpower8=args.txpower8)
    print(f"BUILT: {info['out_exe']} ({info['exe_size']:,} B)")
    print(f"SHA256: {info['sha256']}")
    print(
        f"TAIL: Flash 0x{info['tail_flash_start']:08X}..0x{info['tail_flash_end']:08X} "
        f"-> RAM 0x{info['tail_ram_start']:08X}..0x{info['tail_ram_end']:08X} ({info['tail_len']} B)"
    )
    print(f"SYMS: { {k: hex(v) for k, v in info['syms'].items()} }")
    print(f"RESOURCES: {info['res_stats']}")
    print("physical_flash_verified: False")


if __name__ == "__main__":
    main()
