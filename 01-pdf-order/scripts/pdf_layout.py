"""Recover geometric reading order from PDF text, with page-level audit signals."""

import argparse
from collections import Counter
import json
import re
from pathlib import Path
from statistics import median
import sys


def group_rows(words):
    if not words:
        return []
    tolerance = min(5, max(2, .35 * median(w["bottom"] - w["top"] for w in words)))
    rows = []
    for word in sorted(words, key=lambda w: ((w["top"] + w["bottom"]) / 2, w["x0"])):
        center = (word["top"] + word["bottom"]) / 2
        if not rows or center - rows[-1][0] > tolerance:
            rows.append((center, []))
        rows[-1][1].append(word)
    return [sorted(row, key=lambda w: w["x0"]) for _, row in rows]


def split_row(row, x, width):
    left = [w for w in row if w["x1"] <= x]
    right = [w for w in row if w["x0"] >= x]
    crosses = len(left) + len(right) != len(row)
    gap = right[0]["x0"] - left[-1]["x1"] if left and right else 0
    separated = not crosses and gap >= max(13, width * .024)
    return left, right, separated, crosses


def find_gutter(rows, width, height):
    body = [r for r in rows if r[0]["top"] > .09 * height and r[0]["top"] < .91 * height]
    candidates = []
    for percent in range(36, 65):
        x = width * percent / 100
        parts = [split_row(r, x, width) for r in body]
        pairs = [
            (left, right) for left, right, separated, _ in parts
            if separated and len(left) >= 3 and len(right) >= 3
            and left[-1]["x1"] - left[0]["x0"] >= .12 * width
            and right[-1]["x1"] - right[0]["x0"] >= .12 * width
        ]
        left_only = sum(bool(left) and not right and not crossing and len(left) >= 4
                        for left, right, _, crossing in parts)
        right_only = sum(bool(right) and not left and not crossing and len(right) >= 4
                         for left, right, _, crossing in parts)
        crossing = sum(bool(crosses or (left and right and not separated)) and
                       len(row) >= 6 for row, (left, right, separated, crosses) in zip(body, parts))
        score = 3 * len(pairs) + min(left_only, right_only) - crossing * 2
        gaps = [r[0]["x0"] - l[-1]["x1"] for l, r in pairs]
        stats = {"paired_rows": len(pairs), "left_only_rows": left_only,
                 "right_only_rows": right_only, "crossing_rows": crossing}
        if (len(pairs) >= 2 and len(pairs) >= crossing) or (
            min(left_only, right_only) >= 5 and crossing <= 2
        ):
            candidates.append((score, median(gaps) if gaps else 0, -abs(percent - 50), x, stats))
    if not candidates:
        return None, {"body_rows": len(body)}
    _, _, _, x, stats = max(candidates, key=lambda entry: entry[:3])
    return x, stats


def row_record(line, lane):
    return {"lane": lane, "text": " ".join(w["text"] for w in line),
            "bbox": [round(v, 2) for v in (min(w["x0"] for w in line),
                       min(w["top"] for w in line), max(w["x1"] for w in line),
                       max(w["bottom"] for w in line))]}


def order_lines(rows, gutter, width):
    if gutter is None:
        return [row_record(row, "single") for row in rows]
    output, left_stack, right_stack = [], [], []
    for row in rows:
        left, right, separated, crossing = split_row(row, gutter, width)
        if crossing or (left and right and not separated):
            output.extend(left_stack + right_stack)
            left_stack.clear()
            right_stack.clear()
            output.append(row_record(row, "spanning"))
        else:
            if left:
                left_stack.append(row_record(left, "left"))
            if right:
                right_stack.append(row_record(right, "right"))
    return output + left_stack + right_stack


def margin_key(line, height):
    _, top, _, bottom = line["bbox"]
    if top < height * .065:
        region = "header"
    elif bottom > height * .935:
        region = "footer"
    else:
        return None
    normalized = re.sub(r"\d+", "#", " ".join(line["text"].lower().split()))
    return region, normalized


def parse_pdf(path):
    import pdfplumber

    pages = []
    with pdfplumber.open(path) as document:
        for index, page in enumerate(document.pages, 1):
            words = page.dedupe_chars(tolerance=1).extract_words(x_tolerance=2, y_tolerance=3)
            rows = group_rows(words)
            gutter, stats = find_gutter(rows, page.width, page.height)
            lines = order_lines(rows, gutter, page.width)
            pages.append({"page": index, "width": page.width, "height": page.height,
                          "gutter_x": None if gutter is None else round(gutter, 2),
                          "layout_signals": stats, "word_count": len(words),
                          "review": ["weak-or-missing-text-layer"] if len(words) < 12 else [],
                          "lines": lines})

    repeat = Counter(key for p in pages for key in {
        margin_key(line, p["height"]) for line in p["lines"]
    } if key is not None)
    for page in pages:
        for index, line in enumerate(page["lines"], 1):
            line["id"] = f"p{page['page']}:l{index}"
            margin = margin_key(line, page["height"])
            if margin and repeat[margin] >= 2:
                line["role_hint"] = "repeated-" + margin[0]
    return {"input": path.name, "units": "points, origin top left", "pages": pages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = parse_pdf(args.pdf)
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except ImportError:
        print("pdfplumber unavailable; use the platform-declared coordinate text tool.", file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
