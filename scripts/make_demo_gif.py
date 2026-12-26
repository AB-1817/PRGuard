"""Draw site/demo.gif from the recorded reviews in site/data/reviews.json. Nothing is invented.

Usage: uv run --no-sync --with pillow python scripts/make_demo_gif.py [--font FILE.ttf]
"""

import argparse
import json
import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parents[1]
WIDTH, HEIGHT, LINE, LEFT = 900, 520, 23, 28
BACKGROUND, TEXT, MUTED = "#0d1117", "#e6edf3", "#8b949e"
COLOURS = {"+": "#3fb950", "-": "#f85149", "@": "#58a6ff"}
STATUS = {"verified": "#3fb950", "tests_pass": "#d29922", "failed": "#f85149"}
MISSED = {"missing-none-check"}  # its test fails, so there was a bug to report
Lines = list[tuple[str, str]]


def outcome(review: dict[str, Any]) -> Lines:
    if not review["findings"]:
        return [("PRGuard: no problem reported", MUTED)]
    item = review["findings"][0]
    finding, status = item["finding"], item["verification_status"]
    lines = [(f"PRGuard: {finding['bug_type']}, line {finding['line']}", TEXT)]
    lines += [(part, MUTED) for part in textwrap.wrap(finding["explanation"], 76)[:3]]
    lines.append(
        (f"suggested fix: {status} ({item['verification_reason']})", STATUS.get(status, MUTED))
    )
    return lines


def frame(font: Any, number: int, entry: dict[str, Any], note: str, with_outcome: bool) -> Any:
    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    draw = ImageDraw.Draw(image)
    lines: Lines = [(f"{number}. {entry['title']}", TEXT), ("", TEXT)]
    for text in entry["diff"].split("\n")[2:]:
        lines.append((text, COLOURS.get(text[:1], TEXT)))
    lines.append(("", TEXT))
    if with_outcome:
        lines += outcome(entry["review"])
        if entry["name"] in MISSED:
            lines.append(("wrong: this change has a bug, and it was missed", "#f85149"))
        lines.append((f"{entry['review']['runtime_seconds']:.0f} s on a laptop CPU", MUTED))
    else:
        lines.append(("reviewing ...", MUTED))
    for row, (text, colour) in enumerate(lines):
        draw.text((LEFT, 22 + row * LINE), text, font=font, fill=colour)
    draw.text((LEFT, HEIGHT - 36), note, font=font, fill=MUTED)
    return image


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", default="consola.ttf", help="a monospaced TrueType font")
    args = parser.parse_args()
    font = ImageFont.truetype(args.font, 17)
    data = json.loads((ROOT / "site" / "data" / "reviews.json").read_text(encoding="utf-8"))
    note = f"Recorded results, {data['recorded']}. Original model, placeholder detector."
    frames, times = [], []
    for number, entry in enumerate(data["reviews"], 1):
        frames += [frame(font, number, entry, note, False), frame(font, number, entry, note, True)]
        times += [2000, 5500]
    path = ROOT / "site" / "demo.gif"
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=times, loop=0)
    print(f"{path}: {len(frames)} frames, {path.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
