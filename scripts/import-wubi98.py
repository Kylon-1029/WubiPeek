#!/usr/bin/env python3
"""Build WubiPeek's Wubi 98 data snapshot from pinned upstream tables."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = PROJECT_ROOT / "data" / "wubi98-pyside.json"

SOURCE_COMMIT = "6b8b6fb9d3c34e0d5e3b17211e1f1c100e7eb697"
SOURCE_REPOSITORY = "https://github.com/yanhuacuo/98wubi-tables"
SOURCE_URL = (
    "https://raw.githubusercontent.com/yanhuacuo/98wubi-tables/"
    f"{SOURCE_COMMIT}/Wubi98-Unicode15.1.txt"
)
SOURCE_SHA256 = "1d63352c5f6498af0890494af551d698cdca77c7dfc8f9b04178df87defb27f6"

GB_SOURCE_URL = (
    "https://raw.githubusercontent.com/yanhuacuo/98wubi-tables/"
    f"{SOURCE_COMMIT}/GB18030-27533.txt"
)
GB_SOURCE_SHA256 = "79c9495006c5518a8e0d5c518862da86326c19b9233c913909767f39ce6e0f18"

CODE_RE = re.compile(r"^[a-y]{1,4}$")

# Wubi 98 key information. The root glyphs are inferred from the source corpus.
KEY_INFO = {
    "G": ("11", "王", "王旁青头五夫一"),
    "F": ("12", "土", "土干十寸未甘雨"),
    "D": ("13", "大", "大犬戊其古石厂"),
    "S": ("14", "木", "木丁西甫一四里"),
    "A": ("15", "工", "工戈草头右框七"),
    "H": ("21", "目", "目上卜止虎头具"),
    "J": ("22", "日", "日早两竖与虫依"),
    "K": ("23", "口", "口中两川三个竖"),
    "L": ("24", "田", "田甲方框四车里"),
    "M": ("25", "山", "山由贝骨下框集"),
    "T": ("31", "禾", "禾竹反文双人立"),
    "R": ("32", "白", "白斤气丘叉手提"),
    "E": ("33", "月", "月用力豸毛衣臼"),
    "W": ("34", "人", "人八登头单人几"),
    "Q": ("35", "金", "金夕鸟儿犭边鱼"),
    "Y": ("41", "言", "言文方点谁人去"),
    "U": ("42", "立", "立辛六羊病门里"),
    "I": ("43", "水", "水族三点鳖头小"),
    "O": ("44", "火", "火业广鹿四点米"),
    "P": ("45", "之", "之字宝盖补礻衤"),
    "N": ("51", "已", "已类左框心尸羽"),
    "B": ("52", "子", "子耳了也乃框皮"),
    "V": ("53", "女", "女刀九艮山西倒"),
    "C": ("54", "又", "又巴牛厶马失蹄"),
    "X": ("55", "纟", "幺母贯头弓和匕"),
}


def load_bytes(location: str, expected_sha256: str) -> bytes:
    if re.match(r"^https?://", location):
        request = urllib.request.Request(
            location,
            headers={"User-Agent": "WubiPeek-data-import/1.0"},
        )
        with urllib.request.urlopen(request, timeout=90) as response:
            payload = response.read()
    else:
        payload = Path(location).read_bytes()

    digest = hashlib.sha256(payload).hexdigest()
    if expected_sha256 and digest != expected_sha256:
        raise ValueError(
            f"SHA-256 mismatch for {location}: expected {expected_sha256}, got {digest}"
        )
    return payload


def decode_utf16(payload: bytes) -> str:
    text = payload.decode("utf-16")
    return text.removeprefix("\ufeff")


def parse_split_line(line: str) -> tuple[str, list[str], str] | None:
    line = line.rstrip("\r")
    if "\t" not in line:
        return None

    character, raw_fields = line.split("\t", 1)
    if len(character) != 1:
        return None

    fields = raw_fields.strip()
    if fields.startswith("["):
        fields = fields[1:]
    if fields.endswith("]"):
        fields = fields[:-1]

    parts = fields.split("※,※")
    if len(parts) < 2:
        return None

    roots = [
        token
        for token in parts[0].split("※")
        if len(token) == 1
    ]
    code = ""
    for part in parts[1:]:
        candidate = part.strip("※").strip().lower()
        if CODE_RE.fullmatch(candidate):
            code = candidate
            break
    if not roots or not code:
        return None
    return character, roots, code


def parse_gb_line(line: str) -> tuple[str, str] | None:
    line = line.rstrip("\r")
    if "\t" not in line:
        return None
    character, code = line.split("\t", 1)
    code = code.strip().lower()
    if len(character) != 1 or not CODE_RE.fullmatch(code):
        return None
    return character, code


def candidate_full_code(candidates: Iterable[str]) -> str:
    return max(candidates, key=lambda value: (len(value), value))


def build_key_roots(
    root_votes: dict[str, Counter[str]],
) -> tuple[dict[str, dict[str, object]], dict[str, object]]:
    roots_by_key: dict[str, list[str]] = {key: [] for key in KEY_INFO}
    ambiguous = []
    for root, votes in sorted(
        root_votes.items(),
        key=lambda item: (ord(item[0]), item[0]),
    ):
        total = sum(votes.values())
        key, count = votes.most_common(1)[0]
        confidence = count / total if total else 0.0
        if total >= 2 and confidence >= 0.55:
            roots_by_key[key].append(root)
        else:
            ambiguous.append(
                {
                    "root": root,
                    "code_point": f"U+{ord(root):04X}",
                    "votes": total,
                    "best_key": key,
                    "confidence": round(confidence, 4),
                }
            )

    roots: dict[str, dict[str, object]] = {}
    for key, (position, key_name, mnemonic) in KEY_INFO.items():
        roots[key] = {
            "zone": int(position[0]),
            "pos": int(position[1]),
            "key_name": key_name,
            "mnemonic": mnemonic,
            "roots": roots_by_key[key],
        }
    return roots, {
        "ambiguous_root_count": len(ambiguous),
        "ambiguous_roots": ambiguous[:100],
    }


def generate(source_location: str, gb_source_location: str) -> dict[str, object]:
    source_text = decode_utf16(load_bytes(source_location, SOURCE_SHA256))
    gb_text = decode_utf16(load_bytes(gb_source_location, GB_SOURCE_SHA256))

    code_candidates: dict[str, set[str]] = defaultdict(set)
    first_splits: dict[str, tuple[list[str], str]] = {}
    root_votes: dict[str, Counter[str]] = defaultdict(Counter)
    source_lines = 0

    for line in source_text.splitlines():
        parsed = parse_split_line(line)
        if parsed is None:
            continue
        source_lines += 1
        character, roots, code = parsed
        code_candidates[character].add(code)
        first_splits.setdefault(character, (roots, code))
        if len(roots) == len(code):
            for root, letter in zip(roots, code):
                root_votes[root][letter.upper()] += 1

    gb_codes: dict[str, str] = {}
    gb_conflicts = 0
    for line in gb_text.splitlines():
        parsed = parse_gb_line(line)
        if parsed is None:
            continue
        character, code = parsed
        previous = gb_codes.get(character)
        if previous is not None and previous != code:
            gb_conflicts += 1
            continue
        gb_codes[character] = code

    full_codes = {
        character: candidate_full_code(candidates)
        for character, candidates in code_candidates.items()
    }
    source_full_codes = dict(full_codes)
    mismatches = [
        {
            "character": character,
            "source": source_full_codes.get(character, ""),
            "gb18030": code,
        }
        for character, code in gb_codes.items()
        if source_full_codes.get(character) != code
    ]
    # The GB table explicitly stores one full code per character, so use it where available.
    full_codes.update(gb_codes)

    splits = {}
    for character, (roots, source_code) in first_splits.items():
        splits[character] = {
            "r": roots,
            "c": full_codes.get(character, source_code),
        }

    roots, root_report = build_key_roots(root_votes)
    pua_points = sorted(
        {
            ord(root)
            for roots_and_code in first_splits.values()
            for root in roots_and_code[0]
            if ord(root) >= 0xE000
        }
    )
    code_lengths = Counter(len(code) for code in full_codes.values())

    return {
        "version": "98",
        "source": {
            "repository": SOURCE_REPOSITORY,
            "commit": SOURCE_COMMIT,
            "file": "Wubi98-Unicode15.1.txt",
            "sha256": SOURCE_SHA256,
            "gb_file": "GB18030-27533.txt",
            "gb_sha256": GB_SOURCE_SHA256,
            "license": "Unlicense",
        },
        "stats": {
            "source_records": source_lines,
            "code_characters": len(full_codes),
            "split_characters": len(splits),
            "gb_characters": len(gb_codes),
            "gb_conflicts": gb_conflicts,
            "source_gb_full_code_mismatches": len(mismatches),
            "source_gb_mismatch_samples": mismatches[:100],
            "code_lengths": {str(length): code_lengths[length] for length in sorted(code_lengths)},
            "root_codepoints": len(pua_points),
            "root_min_codepoint": f"U+{pua_points[0]:04X}" if pua_points else "",
            "root_max_codepoint": f"U+{pua_points[-1]:04X}" if pua_points else "",
            **root_report,
        },
        "roots": roots,
        "codes": full_codes,
        "splits": splits,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        default=SOURCE_URL,
        help="Pinned Wubi98-Unicode15.1.txt URL or local path",
    )
    parser.add_argument(
        "--gb-source",
        default=GB_SOURCE_URL,
        help="Pinned GB18030-27533.txt URL or local path",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=OUTPUT_PATH,
        help="Output JSON path",
    )
    args = parser.parse_args()

    payload = generate(args.source, args.gb_source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    stats = payload["stats"]
    print(f"Wrote {args.output} ({args.output.stat().st_size} bytes)")
    print(
        f"source records={stats['source_records']} "
        f"characters={stats['code_characters']} "
        f"splits={stats['split_characters']} "
        f"gb_chars={stats['gb_characters']}"
    )
    print(
        f"GB full-code mismatches={stats['source_gb_full_code_mismatches']} "
        f"ambiguous roots={stats['ambiguous_root_count']}"
    )
    print(
        f"root PUA range={stats['root_min_codepoint']}..{stats['root_max_codepoint']} "
        f"({stats['root_codepoints']} codepoints)"
    )


if __name__ == "__main__":
    main()
