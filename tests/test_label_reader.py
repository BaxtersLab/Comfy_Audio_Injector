"""
Tests for AudacityLabelReader node.
Run: python tests/test_label_reader.py
"""

import json
import sys
import tempfile
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from comfy_audio_injector.label_reader import AudacityLabelReader


def _write_labels(tmp_dir: str, content: str) -> str:
    p = pathlib.Path(tmp_dir) / "labels.txt"
    p.write_text(content, encoding="utf-8")
    return str(p)


def test_single_label():
    with tempfile.TemporaryDirectory() as tmp:
        path = _write_labels(tmp, "12.5\t14.2\tinjection_point\n")
        node = AudacityLabelReader()
        start, end, name, meta_json = node.read_labels(path)
        assert abs(start - 12.5) < 0.001, f"start wrong: {start}"
        assert abs(end - 14.2) < 0.001, f"end wrong: {end}"
        assert name == "injection_point", f"name wrong: {name}"
        meta = json.loads(meta_json)
        assert meta["source"] == "audacity_labels"
        assert "error" not in meta
        print("PASS test_single_label")


def test_multiple_labels_index():
    with tempfile.TemporaryDirectory() as tmp:
        content = "1.0\t2.0\talpha\n3.0\t4.0\tbeta\n5.0\t6.0\tgamma\n"
        path = _write_labels(tmp, content)
        node = AudacityLabelReader()
        start, end, name, _ = node.read_labels(path, label_index=1)
        assert abs(start - 3.0) < 0.001
        assert name == "beta"
        print("PASS test_multiple_labels_index")


def test_name_filter():
    with tempfile.TemporaryDirectory() as tmp:
        content = "1.0\t2.0\talpha\n3.0\t4.0\tinjection\n5.0\t6.0\tother\n"
        path = _write_labels(tmp, content)
        node = AudacityLabelReader()
        start, _, name, _ = node.read_labels(path, label_name_filter="injection")
        assert abs(start - 3.0) < 0.001, f"filter returned wrong label: {name}"
        print("PASS test_name_filter")


def test_name_filter_no_match_falls_back():
    with tempfile.TemporaryDirectory() as tmp:
        content = "1.0\t2.0\talpha\n3.0\t4.0\tbeta\n"
        path = _write_labels(tmp, content)
        node = AudacityLabelReader()
        # No match → falls back to all labels, index 0
        start, _, name, _ = node.read_labels(path, label_name_filter="NOMATCH")
        assert abs(start - 1.0) < 0.001
        print("PASS test_name_filter_no_match_falls_back")


def test_missing_file():
    node = AudacityLabelReader()
    start, end, name, meta_json = node.read_labels("nonexistent_file.txt")
    meta = json.loads(meta_json)
    assert "error" in meta, "expected error key in metadata"
    assert start == 0.0
    assert end == 0.0
    print("PASS test_missing_file")


def test_empty_file():
    with tempfile.TemporaryDirectory() as tmp:
        path = _write_labels(tmp, "")
        node = AudacityLabelReader()
        start, end, name, meta_json = node.read_labels(path)
        meta = json.loads(meta_json)
        assert "error" in meta
        print("PASS test_empty_file")


def test_point_label():
    """Audacity point labels have the same start and end time."""
    with tempfile.TemporaryDirectory() as tmp:
        path = _write_labels(tmp, "5.0\t5.0\tcue_point\n")
        node = AudacityLabelReader()
        start, end, name, _ = node.read_labels(path)
        assert abs(start - 5.0) < 0.001
        assert abs(end - 5.0) < 0.001
        assert name == "cue_point"
        print("PASS test_point_label")


def test_index_clamp():
    """Index beyond range should clamp to last label without crashing."""
    with tempfile.TemporaryDirectory() as tmp:
        path = _write_labels(tmp, "1.0\t2.0\ta\n3.0\t4.0\tb\n")
        node = AudacityLabelReader()
        _, _, name, _ = node.read_labels(path, label_index=99)
        assert name == "b", f"expected last label, got: {name}"
        print("PASS test_index_clamp")


def test_malformed_lines_skipped():
    """Lines that can't be parsed should be silently skipped."""
    with tempfile.TemporaryDirectory() as tmp:
        content = "not_a_number\t14.0\tlabel\n1.0\t2.0\tgood\n"
        path = _write_labels(tmp, content)
        node = AudacityLabelReader()
        start, end, name, meta_json = node.read_labels(path)
        meta = json.loads(meta_json)
        assert "error" not in meta
        assert name == "good"
        print("PASS test_malformed_lines_skipped")


def test_never_raises():
    """Node must never raise an exception, even on garbage input."""
    node = AudacityLabelReader()
    try:
        result = node.read_labels("\x00\x01\x02invalid\x00")
        assert len(result) == 4
        print("PASS test_never_raises")
    except Exception as e:
        raise AssertionError(f"Node raised an exception: {e}")


if __name__ == "__main__":
    test_single_label()
    test_multiple_labels_index()
    test_name_filter()
    test_name_filter_no_match_falls_back()
    test_missing_file()
    test_empty_file()
    test_point_label()
    test_index_clamp()
    test_malformed_lines_skipped()
    test_never_raises()
    print("\nAll AudacityLabelReader tests passed.")
