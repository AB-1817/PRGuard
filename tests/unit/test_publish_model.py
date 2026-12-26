import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[2] / "scripts"))

from publish_model import card  # noqa: E402

TEXT = "# Cards\n\n## PRGuard bug detector\n- **Task:** a\n\n## PRGuard review model\n- TBD\n"


def test_card_holds_only_its_own_section() -> None:
    text = card("detector", TEXT)
    assert "license: apache-2.0" in text and "- **Task:** a" in text
    assert "review model" not in text


def test_unfinished_card_is_refused() -> None:
    with pytest.raises(SystemExit, match="TBD"):
        card("reviewer", TEXT)
