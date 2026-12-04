"""Prepare and verify aligned scientific translations with immutable anchors."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
import unicodedata


PROTECTED = re.compile(
    r"\$\$[\s\S]*?\$\$|(?<!\\)\$(?!\$)[^$\n]+\$|\\\([\s\S]+?\\\)|"
    r"\\\[[\s\S]+?\\\]|\\(?:auto|text|paren)?cite\w*\{[^{}]+\}|"
    r"\[[0-9][0-9,;\s–—\-]*\]|"
    r"\b(?:Fig(?:ure)?\.?|Table|Eq(?:uation)?\.?|Section|Appendix)\s+(?:[A-Za-z]?[0-9]+(?:\.[0-9]+)*(?:[A-Za-z])?)|"
    r"(?:图|表|公式|附录)\s*\d+(?:\.\d+)*|"
    r"(?<![A-Za-z0-9_])(?:[+−-]?\d+(?:[.,]\d+)*(?:[eE][+−-]?\d+)?)(?:\s*(?:%|‰|°C|°F))?",
    flags=re.I,
)
PLACEHOLDER = re.compile(r"⟦Q\d{4,}⟧")


def norm(text):
    return unicodedata.normalize("NFKC", text).casefold()


def terms_in(token, text):
    if re.fullmatch(r"[a-zA-Z0-9 .-]+", token):
        return bool(re.search(r"(?<![a-zA-Z0-9])" + re.escape(norm(token)) + r"(?![a-zA-Z0-9])", norm(text)))
    return norm(token) in norm(text)


def rows(data, field):
    output = {}
    for entry in data.get("paragraphs", []):
        key = entry["id"]
        if not isinstance(key, str) or not key or key in output:
            raise ValueError(f"Invalid or duplicate paragraph id: {key!r}")
        if not isinstance(entry.get(field), str):
            raise ValueError(f"{key}: expected string {field}")
        output[key] = entry
    if not output:
        raise ValueError(f"Expected a nonempty paragraphs array with {field}")
    return output


def prepare(data):
    output = []
    for entry in rows(data, "source").values():
        source = entry["source"]
        if PLACEHOLDER.search(source):
            raise ValueError(f"{entry['id']}: source contains a reserved placeholder")
        tokens = {}

        def mask(match):
            key = f"⟦Q{len(tokens) + 1:04d}⟧"
            tokens[key] = match[0]
            return key

        prepared = PROTECTED.sub(mask, source)
        glossary = [
            term for term in data.get("glossary", [])
            if term.get("source") and term.get("target") and terms_in(term["source"], source)
            and (not term.get("scope") or entry["id"] in term["scope"])
        ]
        output.append({**entry, "masked": prepared, "protected": tokens, "glossary": glossary})
    return {"paragraphs": output}


def verify(data, draft):
    sources, translations = rows(data, "source"), rows(draft, "translation")
    extra = sorted(translations.keys() - sources.keys())
    output = []
    for key, entry in sources.items():
        draft_text = translations.get(key, {}).get("translation", "")
        expected = Counter(entry["protected"].keys())
        actual = Counter(PLACEHOLDER.findall(draft_text))
        bad_terms = [
            term["target"] for term in entry.get("glossary", [])
            if not any(terms_in(value, draft_text) for value in [term["target"], *term.get("alternates", [])])
        ]
        raw = PLACEHOLDER.sub("", draft_text)
        unprotected = PROTECTED.findall(raw)
        missing, unexpected = list((expected - actual).elements()), list((actual - expected).elements())
        if not draft_text.strip():
            status = "missing-translation"
        elif missing or unexpected:
            status = "invalid-protected-tokens"
        elif bad_terms or unprotected:
            status = "needs-review"
        else:
            status = "checked"
        restored = None if missing or unexpected or not draft_text.strip() else PLACEHOLDER.sub(
            lambda match: entry["protected"][match[0]], draft_text
        )
        output.append({
            "id": key, "source": entry["source"], "anchor": entry.get("anchor"),
            "translation": restored, "status": status, "missing_tokens": missing,
            "unexpected_tokens": unexpected, "missing_terms": bad_terms,
            "unprotected_markers_for_review": unprotected,
        })
    return {"status": "checked" if not extra and all(r["status"] == "checked" for r in output)
            else "needs-review", "unknown_paragraphs": extra, "paragraphs": output}


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    prep = subparsers.add_parser("prepare")
    prep.add_argument("source")
    prep.add_argument("output")
    check = subparsers.add_parser("verify")
    check.add_argument("source")
    check.add_argument("translation")
    check.add_argument("output")
    args = parser.parse_args()
    try:
        data = read(args.source)
        answer = prepare(data) if args.command == "prepare" else verify(data, read(args.translation))
        Path(args.output).write_text(json.dumps(answer, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return 2 if answer.get("status") == "needs-review" else 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
