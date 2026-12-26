from pathlib import Path

import pytest
from pydantic import ValidationError

from prguard.config import RuntimeConfig, load_config
from prguard.llm.prompts import RESPONSE_SCHEMA, build_messages, parse_finding
from prguard.schemas import BugType, Finding, FunctionSample

REPLY = (
    '{"has_bug": true, "bug_type": "off_by_one", "line": 2, "severity": "high", '
    '"explanation": "x", "fixed_function": "def f():\\n    pass"}'
)


def test_reply_schema_matches_the_finding_model() -> None:
    assert list(RESPONSE_SCHEMA["properties"]) == list(Finding.model_fields)  # type: ignore[arg-type]


def test_clean_finding_drops_fix_fields() -> None:
    finding = parse_finding(REPLY.replace("true", "false"), "def f():\n    pass")
    assert finding.bug_type is BugType.NONE
    assert finding.line is None and finding.fixed_function is None


def test_out_of_range_line_is_dropped() -> None:
    assert parse_finding(REPLY, "def f(): pass").line is None
    assert parse_finding(REPLY, "def f():\n    pass").line == 2


@pytest.mark.parametrize("bad", ["", "{", '{"has_bug": true}', REPLY[:-1] + ', "extra": 1}'])
def test_malformed_replies_are_rejected(bad: str) -> None:
    with pytest.raises(ValidationError):
        parse_finding(bad, "def f(): pass")


def test_label_must_be_binary() -> None:
    fields = dict(
        id="1",
        repo_group="g",
        source="mined",
        file_path="a.py",
        function_name="f",
        code="def f(): pass",
        licence="mit",
    )
    FunctionSample(**fields, label=1)
    with pytest.raises(ValidationError):
        FunctionSample(**fields, label=2)


def test_code_cannot_forge_the_closing_marker() -> None:
    first = build_messages("def f(): pass")[1]["content"]
    second = build_messages("def f(): pass")[1]["content"]
    assert first.splitlines()[0] != second.splitlines()[0]


def test_yaml_config_matches_defaults() -> None:
    path = Path(__file__).parents[2] / "configs" / "runtime.yaml"
    assert load_config(path) == RuntimeConfig()


def test_reported_bug_cannot_have_type_none() -> None:
    finding = parse_finding(REPLY.replace("off_by_one", "none"), "def f():\n    pass")
    assert finding.bug_type is BugType.OTHER


def test_the_prompt_names_every_field_of_the_schema() -> None:
    system = build_messages("def f(): pass")[0]["content"]
    assert all(f'"{name}"' in system for name in Finding.model_fields)
