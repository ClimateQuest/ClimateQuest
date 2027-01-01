"""tests/js/coverage.py: mapping V8's character offsets back to lines."""

import json

from tests.js import coverage


def test_offsets_after_emoji_are_counted_in_utf16_units(tmp_path, monkeypatch):
    monkeypatch.setattr(coverage, "DATA_DIR", tmp_path)
    source = "f('😢');\n  g();"
    never_ran = {"ranges": [{"startOffset": 11, "endOffset": 15, "count": 0}]}  # "g();" in UTF-16 units
    coverage.record([("x.js", source, [never_ran])], [])
    [data] = tmp_path.glob("*.json")
    assert json.loads(data.read_text(encoding="utf-8"))[0]["lines"] == [["f('😢');", []], ["g();", [0, 1, 2, 3]]]
