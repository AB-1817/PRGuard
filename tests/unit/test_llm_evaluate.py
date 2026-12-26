import json

from prguard.llm.evaluate import by_source, score

BUGGY = "def f(x):\n    return x - 1"
FIXED = "def f(x):\n    return x + 1"
ROWS = [
    {"source": "mined", "label": 1, "code": BUGGY, "fixed_code": FIXED, "bug_lines": [2]},
    {"source": "mined", "label": 0, "code": FIXED, "fixed_code": None, "bug_lines": []},
]


def reply(has_bug: bool, line: int | None = None, fix: str | None = None) -> str:
    return json.dumps(
        {
            "has_bug": has_bug,
            "bug_type": "other" if has_bug else "none",
            "line": line,
            "severity": "low",
            "explanation": "",
            "fixed_function": fix,
        }
    )


def test_a_perfect_reviewer() -> None:
    result = score(ROWS, [reply(True, 2, FIXED), reply(False)])
    assert result["precision"] == result["recall"] == result["f1"] == 1.0
    assert result["line_exact_over_buggy"] == 1.0 and result["false_alarm_rate"] == 0.0
    assert result["fix_matches_reference_rate"] == 1.0 and result["valid_json_rate"] == 1.0


def test_unreadable_replies_count_as_nothing_reported() -> None:
    result = score(ROWS, ["not json", "{}"])
    assert result["valid_json_rate"] == 0.0 and result["recall"] == 0.0
    assert result["precision"] is None and result["f1"] == 0.0


def test_false_alarms_and_broken_fixes() -> None:
    result = score(ROWS, [reply(True, 1, "def f(:"), reply(True, 1)])
    assert result["precision"] == 0.5 and result["false_alarm_rate"] == 1.0
    assert result["line_exact_over_buggy"] == 0.0 and result["line_within_2_over_buggy"] == 1.0
    assert result["fix_parses_rate"] == 0.0


def test_sources_are_reported_separately() -> None:
    rows = [ROWS[0], ROWS[0] | {"source": "synthetic"}]
    assert set(by_source(rows, [reply(False), reply(False)])) == {"mined", "synthetic"}


def test_a_raw_line_break_inside_a_string_is_accepted_but_counted() -> None:
    raw = reply(True, 2, FIXED).replace('"explanation": ""', '"explanation": "a\nb"')
    result = score(ROWS[:1], [raw])
    assert result["valid_json_rate"] == 1.0 and result["strict_json_rate"] == 0.0
    assert result["recall"] == 1.0


def test_fenced_json_is_counted_apart_and_not_treated_as_usable() -> None:
    result = score(ROWS[:1], [f"```json\n{reply(False)}\n```"])
    assert result["unfenced_json_rate"] == 1.0 and result["unfenced_schema_rate"] == 1.0
    assert result["strict_json_rate"] == 0.0 and result["valid_json_rate"] == 0.0


def test_json_that_breaks_the_schema_is_not_counted_as_following_it() -> None:
    wrong = reply(False).replace('"low"', '"none"')
    assert wrong != reply(False)
    result = score(ROWS[:1], [f"```json\n{wrong}\n```"])
    assert result["unfenced_json_rate"] == 1.0 and result["unfenced_schema_rate"] == 0.0


def test_reported_bug_types_are_counted_only_for_reported_bugs() -> None:
    result = score(ROWS, [reply(True, 2, FIXED), reply(False)])
    assert sum(result["reported_types"].values()) == 1
