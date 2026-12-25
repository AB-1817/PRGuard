"""Render a ReviewResult as Markdown.

Model output and file names are untrusted, so they only ever appear inside code spans or
fenced blocks, where Markdown, HTML, links and @mentions are not interpreted.
"""

import re
import textwrap

from prguard.schemas import ReviewResult


def _longest_backtick_run(text: str) -> int:
    return max((len(run) for run in re.findall(r"`+", text)), default=0)


def code_block(text: str, language: str = "") -> str:
    fence = "`" * max(3, _longest_backtick_run(text) + 1)
    return f"{fence}{language}\n{text}\n{fence}"


def code_span(text: str) -> str:
    text = " ".join(text.split())
    ticks = "`" * (_longest_backtick_run(text) + 1)
    return f"{ticks} {text} {ticks}"


def wrap(text: str, width: int = 90) -> str:
    """Break long lines, because GitHub does not wrap text inside a code block."""
    return "\n".join(textwrap.fill(line, width) for line in text.splitlines())


def render(result: ReviewResult) -> str:
    m = result.metrics
    speed = m.completion_tokens / m.llm_seconds if m.llm_seconds else 0.0
    out = [
        "## PRGuard review",
        "",
        "AI-generated. It can be wrong. Check before using.",
        "",
        f"Reviewed {sum(s.selected for s in result.detector_scores)} of "
        f"{len(result.detector_scores)} changed functions."
        + (" **This review is partial.**" if result.truncated else ""),
    ]
    if not result.findings:
        out += ["", "No bugs reported."]
    for item in result.findings:
        finding = item.finding
        line = item.start_line + finding.line - 1 if finding.line else item.start_line
        out += [
            "",
            f"### {code_span(f'{item.file_path}:{line}')} in {code_span(item.function_name)}",
            f"Type: `{finding.bug_type}`, severity: `{finding.severity}`, "
            f"status: `{item.verification_status}`",
            code_span(item.verification_reason or "no tests were run"),
            "",
            code_block(wrap(finding.explanation)),
        ]
        if finding.fixed_function:
            out += ["", "Suggested fix:", "", code_block(finding.fixed_function, "python")]
    if result.errors:
        out += ["", "### Problems", "", code_block("\n".join(result.errors))]
    out += [
        "",
        "### Run",
        "",
        "| Total s | Model load s | LLM s | LLM calls | Output tokens/s | Peak memory MB |",
        "|---|---|---|---|---|---|",
        f"| {result.runtime_seconds} | {m.model_load_seconds} | {m.llm_seconds} | "
        f"{m.llm_calls} | {speed:.1f} | {m.peak_memory_mb} |",
        "",
        "Tokens/s is output tokens over all LLM time, including prompt processing.",
    ]
    return "\n".join(out) + "\n"
