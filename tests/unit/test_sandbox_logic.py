import pytest

from prguard.sandbox.apply import DoesNotApply, apply_fix
from prguard.sandbox.docker import SuiteRun, parse_junit
from prguard.sandbox.verify import decide
from prguard.schemas import VerificationStatus as Status

SOURCE = "import os\n\nclass C:\n    @property\n    def f(self):\n        return 1\n\nx = 2\n"
FIX = "@property\ndef f(self):\n    return 2"


def test_fix_is_indented_back_into_the_class() -> None:
    assert apply_fix(SOURCE, 4, 6, FIX) == SOURCE.replace("return 1", "return 2")


@pytest.mark.parametrize(
    "bad",
    [
        "def f(self):\n    return 2",  # drops the decorator
        "@property\ndef g(self):\n    return 2",  # renames
        "@property\ndef f(self):\n    return 2\n\nimport evil",  # adds code
        "@property\ndef f(self):\n    return (",  # syntax error
        "x = 1",
        "",
    ],
)
def test_a_fix_cannot_do_more_than_replace_the_function(bad: str) -> None:
    with pytest.raises(DoesNotApply):
        apply_fix(SOURCE, 4, 6, bad)


def run_of(**outcomes: str) -> SuiteRun:
    return SuiteRun(outcomes)


@pytest.mark.parametrize(
    ("before", "after", "status"),
    [
        (run_of(a="failed", b="passed"), run_of(a="passed", b="passed"), Status.VERIFIED),
        (run_of(a="passed"), run_of(a="passed"), Status.TESTS_PASS),
        (run_of(a="passed", b="skipped"), run_of(a="passed", b="skipped"), Status.TESTS_PASS),
        (run_of(a="failed", b="passed"), run_of(a="passed", b="failed"), Status.FAILED),
        (run_of(a="passed"), run_of(), Status.FAILED),  # the passing test disappeared
        (run_of(a="passed"), SuiteRun(None, "time limit reached"), Status.FAILED),
        (run_of(a="failed", b="passed"), run_of(a="failed", b="passed"), Status.UNTESTED),
        (run_of(a="skipped"), run_of(a="skipped"), Status.UNTESTED),
        (SuiteRun(None, "no tests were found"), run_of(), Status.UNTESTED),
    ],
)
def test_status(before: SuiteRun, after: SuiteRun, status: Status) -> None:
    assert decide(before, after).status is status


def test_junit_report() -> None:
    report = (
        "<testsuites><testsuite>"
        '<testcase classname="t" name="a"/>'
        '<testcase classname="t" name="b"><failure/></testcase>'
        '<testcase classname="t" name="c"><error/></testcase>'
        '<testcase classname="t" name="d"><skipped/></testcase>'
        "</testsuite></testsuites>"
    )
    assert parse_junit(report) == {
        "t::a": "passed",
        "t::b": "failed",
        "t::c": "error",
        "t::d": "skipped",
    }


def test_junit_report_with_entities_is_refused() -> None:
    with pytest.raises(ValueError):
        parse_junit('<!DOCTYPE x [<!ENTITY a "b">]><testsuites/>')
