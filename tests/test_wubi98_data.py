import json
import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "wubi98-pyside.json"
CODE_PATTERN = re.compile(r"^[a-y]{1,4}$")


def load_data():
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def test_wubi98_snapshot_metadata_and_coverage():
    data = load_data()

    assert data["version"] == "98"
    assert data["source"]["commit"] == "6b8b6fb9d3c34e0d5e3b17211e1f1c100e7eb697"
    assert data["source"]["license"] == "Unlicense"
    assert data["stats"]["source_records"] > 100000
    assert data["stats"]["code_characters"] > 99000
    assert data["stats"]["split_characters"] > 99000
    assert data["stats"]["gb_characters"] > 27000
    assert data["stats"]["source_gb_full_code_mismatches"] == 0


def test_wubi98_has_all_keyboard_keys_and_root_groups():
    data = load_data()
    expected_keys = set("GFDSAHJKLM TREWQYUIOPNBVCX".replace(" ", ""))

    assert set(data["roots"]) == expected_keys
    assert all(metadata["roots"] for metadata in data["roots"].values())
    assert {
        f"{metadata['zone']}{metadata['pos']}"
        for metadata in data["roots"].values()
    } == {
        f"{zone}{position}"
        for zone in range(1, 6)
        for position in range(1, 6)
    }


def test_wubi98_codes_and_splits_are_consistent():
    data = load_data()

    assert all(CODE_PATTERN.fullmatch(code) for code in data["codes"].values())
    assert set(data["splits"]) == set(data["codes"])
    for character, split in data["splits"].items():
        assert split["r"]
        assert split["c"] == data["codes"][character]


def test_wubi98_pinned_root_glyph_range_is_documented():
    data = load_data()
    stats = data["stats"]

    assert stats["root_codepoints"] > 300
    assert stats["root_min_codepoint"] == "U+F0000"
    assert stats["root_max_codepoint"] == "U+F016F"
