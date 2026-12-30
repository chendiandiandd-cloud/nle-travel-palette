#!/usr/bin/env python3
"""Zero-dependency TrueType/OpenType Unicode cmap glyph coverage checker."""
from __future__ import annotations

import argparse
from functools import lru_cache
import json
from pathlib import Path
import struct
import sys


@lru_cache(maxsize=64)
def load_font_codepoints(font_path: str) -> frozenset[int]:
    data = Path(font_path).read_bytes()
    if len(data) < 12:
        return frozenset()
    num_tables = struct.unpack_from(">H", data, 4)[0]
    cmap_offset = None
    for i in range(num_tables):
        rec = 12 + i * 16
        if rec + 16 > len(data):
            break
        if data[rec : rec + 4] == b"cmap":
            cmap_offset = struct.unpack_from(">I", data, rec + 8)[0]
            break
    if cmap_offset is None or cmap_offset + 4 > len(data):
        return frozenset()

    num_subtables = struct.unpack_from(">H", data, cmap_offset + 2)[0]
    subtables: list[tuple[int, int, int]] = []
    for i in range(num_subtables):
        rec = cmap_offset + 4 + i * 8
        if rec + 8 > len(data):
            break
        pid, eid, rel_off = struct.unpack_from(">HHI", data, rec)
        subtables.append((pid, eid, cmap_offset + rel_off))

    priority = {(3, 10): 0, (0, 4): 1, (3, 1): 2, (0, 3): 3}
    subtables.sort(key=lambda item: priority.get((item[0], item[1]), 99))

    cps: set[int] = set()
    for _, _, off in subtables:
        if off + 4 > len(data):
            continue
        fmt = struct.unpack_from(">H", data, off)[0]
        if fmt == 12 and off + 16 <= len(data):
            n_groups = struct.unpack_from(">I", data, off + 12)[0]
            for g in range(n_groups):
                pos = off + 16 + g * 12
                if pos + 12 > len(data):
                    break
                start_c, end_c, _ = struct.unpack_from(">III", data, pos)
                cps.update(range(start_c, min(end_c, 0x10FFFF) + 1))
            if cps:
                return frozenset(cps)
        elif fmt == 4 and off + 14 <= len(data):
            seg_count = struct.unpack_from(">H", data, off + 6)[0] // 2
            end_pos = off + 14
            start_pos = end_pos + seg_count * 2 + 2
            for s in range(seg_count):
                if start_pos + s * 2 + 2 > len(data):
                    break
                end_c = struct.unpack_from(">H", data, end_pos + s * 2)[0]
                start_c = struct.unpack_from(">H", data, start_pos + s * 2)[0]
                if start_c <= end_c and start_c != 0xFFFF:
                    cps.update(range(start_c, end_c + 1))
            if cps:
                return frozenset(cps)
    return frozenset(cps)


def check_text_coverage(text: str, font_paths: list[str | Path]) -> list[str]:
    covered: set[int] = set()
    for p in font_paths:
        covered.update(load_font_codepoints(str(p)))
    missing: list[str] = []
    for ch in text:
        if ch.isspace():
            continue
        if ord(ch) not in covered and ch not in missing:
            missing.append(ch)
    return missing


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Unicode glyph coverage against bundled TTF/OTF fonts.")
    parser.add_argument("--fonts", nargs="+", required=True, help="Bundled font file paths")
    parser.add_argument("--text", required=True, help="Text string to validate")
    args = parser.parse_args()
    missing = check_text_coverage(args.text, args.fonts)
    print(json.dumps({"glyph_coverage": "ok" if not missing else "missing", "missing": missing}, ensure_ascii=False))
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
