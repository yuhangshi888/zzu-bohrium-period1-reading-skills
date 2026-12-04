"""Assemble evidence-linked scientific notes and validate source references."""

import argparse
import json
from pathlib import Path
import re
import sys
import unicodedata


KINDS = {"question", "data", "method", "result", "limitation", "conclusion"}
STATUS = {"reported", "inferred", "missing", "conflicting"}


def text(value):
    return " ".join(unicodedata.normalize("NFC", value).split())


def index(rows, fields):
    result = {}
    for row in rows:
        key = row["id"]
        if not isinstance(key, str) or not key or key in result:
            raise ValueError(f"Duplicate or missing id: {key!r}")
        for name in fields:
            if not isinstance(row.get(name), str) or not row[name].strip():
                raise ValueError(f"{key}: missing {name}")
        result[key] = row
    return result


def check_note(note, sources):
    issues, evidence = [], []
    if note["kind"] not in KINDS or note["status"] not in STATUS:
        issues.append("invalid-kind-or-status")
    if note["status"] in {"reported", "inferred", "conflicting"} and not note.get("evidence"):
        issues.append("evidence-required")
    if note["status"] == "conflicting" and len({item["source"] for item in note.get("evidence", [])}) < 2:
        issues.append("conflicting-status-needs-distinct-source-passages")
    for item in note.get("evidence", []):
        quote = text(item["quote"])
        source = sources.get(item["source"])
        if not source or not quote or quote not in text(source["text"]):
            issues.append(f"unverified-quote:{item['source']}")
            continue
        evidence.append({**item, "work": source["work"], "section": source["section"],
                         "locator": source["locator"]})
    missing = []
    for token in note.get("reported_tokens", []):
        pattern = r"(?<!\w)" + re.escape(text(token)) + r"(?!\w)"
        if not any(re.search(pattern, text(item["quote"])) for item in evidence):
            missing.append(token)
    if missing:
        issues.append("reported-token-not-found")
    return {**note, "linked_evidence": evidence, "unverified_tokens": missing,
            "audit": "needs-review" if issues else "checked", "issues": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--search", default="")
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8-sig"))
        sources = index(data["sources"], ("work", "section", "locator", "text"))
        notes = index(data["notes"], ("kind", "statement", "scope", "status"))
        checked = [check_note(note, sources) for note in notes.values()]
        selected = []
        terms = text(args.search).casefold().split()
        for note in checked:
            searchable = " ".join([note["statement"], note["scope"], note["kind"],
                                   *(e["quote"] for e in note["linked_evidence"])]).casefold()
            if all(term in searchable for term in terms):
                selected.append(note)
        result = {"status": "needs-review" if any(n["issues"] for n in checked) else "checked",
                  "total_notes": len(checked), "matched_notes": len(selected),
                  "notes": selected, "search": args.search}
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 2 if result["status"] == "needs-review" else 0


if __name__ == "__main__":
    sys.exit(main())
