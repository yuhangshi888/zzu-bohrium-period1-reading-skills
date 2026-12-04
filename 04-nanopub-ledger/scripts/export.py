"""Export quote-checked, scoped scientific claims as local Nanopublication drafts."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys
import unicodedata
from uuid import NAMESPACE_URL, uuid5


PREFIXES = """@prefix np: <http://www.nanopub.org/nschema#> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix prov: <http://www.w3.org/ns/prov#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix ex: <urn:zzu:nanopub:> .
"""
SAFE_URI = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:[^\s<>\x00-\x1f\x7f{}|`^\\\"]+$")


def norm(value):
    return " ".join(unicodedata.normalize("NFC", value).split())


def literal(value):
    return json.dumps(str(value), ensure_ascii=False)


def iri(value):
    if not isinstance(value, str) or not SAFE_URI.fullmatch(value):
        raise ValueError(f"Invalid absolute IRI: {value!r}")
    return f"<{value}>"


def block(name, triples):
    return f"{iri(name)} {{\n" + "".join(f"  {a} {b} {c} .\n" for a, b, c in triples) + "}\n"


def index(rows):
    indexed = {}
    for item in rows:
        key = item["id"]
        if not isinstance(key, str) or not key.strip() or key in indexed:
            raise ValueError(f"Missing or duplicate id: {key!r}")
        indexed[key] = item
    return indexed


def process(claim, sources):
    missing = [name for name in ("statement", "scope") if not isinstance(claim.get(name), str)
               or not claim[name].strip()]
    if missing:
        return None, ["missing-" + field for field in missing], None
    if claim.get("status") != "supported":
        return None, ["claim-" + str(claim.get("status", "unclassified"))], None
    evidence, issues = [], []
    for item in claim.get("evidence", []):
        source = sources.get(item.get("source"))
        quote = norm(item.get("quote", ""))
        if not source or not source.get("locator") or not source.get("work") or not quote:
            issues.append("missing-evidence:" + str(item.get("source")))
        elif quote not in norm(source.get("text", "")):
            issues.append("quote-not-found:" + str(item.get("source")))
        else:
            evidence.append((quote, source))
    if not evidence:
        issues.append("no-verified-evidence")
    if issues:
        return None, issues, None
    canonical = json.dumps([claim, evidence], sort_keys=True, ensure_ascii=False)
    base = "urn:uuid:" + str(uuid5(NAMESPACE_URL, canonical))
    head, assertion, provenance, info = (base + "#" + part for part in ("head", "assertion", "provenance", "pubinfo"))
    assertion_node = iri(base + "#claim")
    head_rows = [(iri(base), "a", "np:Nanopublication")]
    head_rows += [(iri(base), "np:" + pred, iri(name)) for pred, name in (
        ("hasAssertion", assertion), ("hasProvenance", provenance), ("hasPublicationInfo", info)
    )]
    statement_rows = [(assertion_node, "a", "ex:ScopedClaim"),
                      (assertion_node, "rdf:value", literal(claim["statement"])),
                      (assertion_node, "ex:scope", literal(claim["scope"]))]
    for name in ("subject", "predicate", "object", "kind"):
        if claim.get(name):
            statement_rows.append((assertion_node, "ex:" + name + "Text", literal(claim[name])))
    provenance_rows = []
    for number, (quote, source) in enumerate(evidence, 1):
        excerpt = iri(base + f"#evidence{number}")
        provenance_rows.extend([
            (iri(assertion), "prov:wasDerivedFrom", excerpt),
            (excerpt, "rdf:value", literal(quote)),
            (excerpt, "dct:isPartOf", iri(source["uri"]) if source.get("uri") else literal(source["work"])),
            (excerpt, "ex:locator", literal(source["locator"])),
        ])
        for field in ("work", "authors", "year", "version"):
            if source.get(field):
                value = source[field]
                if isinstance(value, list):
                    value = "; ".join(map(str, value))
                provenance_rows.append((excerpt, "ex:" + field, literal(value)))
    publication_rows = [(iri(base), "dct:identifier", literal(claim["id"]))]
    if claim.get("creator_uri"):
        publication_rows.append((iri(base), "dct:creator", iri(claim["creator_uri"])))
    if claim.get("created"):
        date = datetime.fromisoformat(claim["created"].replace("Z", "+00:00"))
        if date.tzinfo is None:
            raise ValueError("created requires timezone")
        publication_rows.append((iri(base), "dct:created", literal(date.isoformat()) + "^^xsd:dateTime"))
    if claim.get("license_uri"):
        publication_rows.append((iri(base), "dct:license", iri(claim["license_uri"])))
    graphs = (block(head, head_rows), block(assertion, statement_rows),
              block(provenance, provenance_rows), block(info, publication_rows))
    return "\n".join(graphs), [], base


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8-sig"))
        sources, claims = index(data["sources"]), index(data["claims"])
        outputs, audit = [], []
        for key, claim in claims.items():
            try:
                trig, issues, identifier = process(claim, sources)
            except (ValueError, TypeError) as error:
                trig, issues, identifier = None, [str(error)], None
            if trig:
                outputs.append(trig)
            audit.append({"id": key, "uri": identifier, "status": "exported" if trig else "needs-review",
                          "issues": issues})
        args.out.write_text(PREFIXES + "\n" + "\n".join(outputs), encoding="utf-8")
        args.audit.write_text(json.dumps({"exported": len(outputs), "total": len(audit), "claims": audit},
                                        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0 if len(outputs) == len(audit) else 2


if __name__ == "__main__":
    sys.exit(main())
