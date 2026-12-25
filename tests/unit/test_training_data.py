import json

import pytest

from prguard.llm.prompts import parse_finding
from prguard.llm.training_data import (
    IGNORE,
    balance,
    clean_message,
    encode_example,
    example,
)

BUGGY = "def f(x):\n    return x - 1"
FIXED = "def f(x):\n    return x + 1"


def row(label: int, n: int = 0, **changes: object) -> dict:
    base = {
        "id": f"{label}-{n}",
        "source": "mined",
        "label": label,
        "code": BUGGY if label else FIXED,
        "fixed_code": FIXED if label else None,
        "bug_type": None,
        "bug_lines": [2] if label else [],
        "message": "fix: wrong sign (#12)",
    }
    return base | changes


def test_targets_are_valid_replies() -> None:
    for label in (0, 1):
        item = example(row(label), seed=1)
        finding = parse_finding(item["target"], row(label)["code"])
        assert finding.has_bug == bool(label)
    assert json.loads(example(row(1), seed=1)["target"])["line"] == 2


def test_building_is_reproducible() -> None:
    assert example(row(1), seed=1) == example(row(1), seed=1)


def test_clean_share() -> None:
    rows = [row(1, n) for n in range(11)] + [row(0, n) for n in range(100)]
    assert sum(r["label"] == 0 for r in balance(rows, 0.45, 1)) == 9


def test_steering_comment_keeps_the_bug_and_the_line_numbers() -> None:
    item = example(row(1), seed=1, steering_share=1.0)
    target = json.loads(item["target"])
    user = item["messages"][1]["content"]
    assert target["has_bug"] and target["line"] == 2
    comment = target["fixed_function"].split("\n")[0].removeprefix("def f(x):  ")
    assert comment.startswith("#") and comment in user
    assert "#" not in example(row(0), seed=1, steering_share=1.0)["messages"][1]["content"]


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("fix: wrong sign (#12)", "Wrong sign."),
        ("[BUG] handle empty list, fixes #3\n\nlong text", "Handle empty list."),
        ("Fix crash http://example.com/1", "Fix crash."),
        ("#12", "This function has a bug."),
    ],
)
def test_commit_messages_are_cleaned(message: str, expected: str) -> None:
    assert clean_message(message) == expected


class CharTokenizer:
    eos_token_id = 0

    def apply_chat_template(self, messages: list, **_: object) -> str:
        return "".join(m["content"] for m in messages)

    def __call__(self, text: str, **_: object) -> dict:
        return {"input_ids": [ord(c) for c in text]}


def test_loss_covers_the_reply_only() -> None:
    messages = [{"role": "user", "content": "prompt"}]
    result = encode_example(CharTokenizer(), messages, "reply", 100)
    assert result is not None
    reply = [t for t in result["labels"] if t != IGNORE]
    assert "".join(map(chr, reply[:-1])) == "reply" and reply[-1] == 0
    assert result["labels"][:6] == [IGNORE] * 6
    assert encode_example(CharTokenizer(), messages, "reply", 8) is None


def test_real_tokenizer_labels_decode_to_the_target() -> None:
    transformers = pytest.importorskip("transformers")
    try:
        tokenizer = transformers.AutoTokenizer.from_pretrained(
            "Qwen/Qwen2.5-Coder-1.5B-Instruct",
            revision="2e1fd397ee46e1388853d2af2c993145b0f1098a",
            local_files_only=True,
        )
    except OSError:
        pytest.skip("the tokenizer has not been downloaded")
    item = example(row(1), seed=1)
    result = encode_example(tokenizer, item["messages"], item["target"], 2048)
    assert result is not None
    reply = [t for t in result["labels"] if t != IGNORE]
    assert tokenizer.decode(reply[:-1]) == item["target"]
    assert reply[-1] == tokenizer.eos_token_id
