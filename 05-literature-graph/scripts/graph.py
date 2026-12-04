"""Build a conservative, evidence-checked graph and run directional local queries."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys
import unicodedata
from xml.etree import ElementTree as ET


ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.:\-]*")


def norm(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def alias_key(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def index(rows):
    output = {}
    for row in rows:
        key = row["id"]
        if not ID.fullmatch(key) or key in output:
            raise ValueError(f"Invalid or duplicate id: {key!r}")
        output[key] = row
    return output


def check_evidence(items, sources):
    found, rejected = [], []
    for item in items:
        src = sources.get(item["source"])
        quote = norm(item["quote"])
        if src and src.get("work") and src.get("locator") and quote and quote in norm(src["text"]):
            found.append({**item, "work": src["work"], "locator": src["locator"]})
        else:
            rejected.append(item["source"])
    return found, rejected


def build(data):
    sources, node_rows, edge_rows = (index(data[key]) for key in ("sources", "entities", "relations"))
    nodes, edges, review = {}, {}, []
    aliases = defaultdict(set)
    for key, node in node_rows.items():
        found, bad = check_evidence(node.get("evidence", []), sources)
        if not found or bad or not node.get("type") or not node.get("label"):
            review.append({"id": key, "kind": "node", "reason": "node-evidence-or-label", "locations": bad})
            continue
        nodes[key] = {**node, "evidence": found}
        for label in [node["label"], *node.get("aliases", [])]:
            aliases[alias_key(label)].add(key)

    def resolve(value):
        if value in nodes:
            return [value]
        if value in node_rows:
            return []
        return sorted(aliases.get(alias_key(value), ()))

    for key, edge in edge_rows.items():
        found, bad = check_evidence(edge.get("evidence", []), sources)
        endpoints = [resolve(edge.get(name, "")) for name in ("subject", "object")]
        if (edge.get("status") != "supported" or any(len(x) != 1 for x in endpoints)
            or not found or bad or not edge.get("predicate") or not edge.get("scope")
            or edge.get("polarity") not in ("affirmed", "negated", "uncertain")):
            review.append({"id": key, "kind": "edge", "reason": "relation-needs-review",
                           "endpoint_candidates": endpoints, "unverified_evidence": bad})
            continue
        edges[key] = {**edge, "subject": endpoints[0][0], "object": endpoints[1][0], "evidence": found}

    queries = []
    for query in data.get("queries", []):
        target = resolve(query["node"]) if query.get("node") else []
        direction = query.get("direction", "both")
        if direction not in ("in", "out", "both"):
            raise ValueError(f"{query.get('id')}: direction must be in, out, or both")
        if query.get("node") and len(target) != 1:
            queries.append({**query, "status": "unresolved-node", "candidates": target, "edges": []})
            continue
        hits = []
        for edge in edges.values():
            if edge["polarity"] != "affirmed" and not query.get("include_other_polarities"):
                continue
            if query.get("predicate") and query["predicate"] != edge["predicate"]:
                continue
            if target:
                valid = (
                    direction in ("in", "both") and edge["object"] == target[0]
                    or direction in ("out", "both") and edge["subject"] == target[0]
                )
                if not valid:
                    continue
            hits.append(edge)
        queries.append({**query, "status": "matched" if hits else "no-matching-supported-edge", "edges": hits})

    return {"nodes": list(nodes.values()), "edges": list(edges.values()),
            "review": review, "queries": queries,
            "ambiguous_aliases": {key: sorted(values) for key, values in aliases.items() if len(values) > 1}}


def graphml(result):
    root = ET.Element("graphml", xmlns="http://graphml.graphdrawing.org/xmlns")
    for name, domain in (("label", "node"), ("type", "node"), ("evidence", "all"),
                         ("predicate", "edge"), ("scope", "edge"), ("polarity", "edge")):
        ET.SubElement(root, "key", id=name, attrib={"for": domain, "attr.name": name, "attr.type": "string"})
    graph = ET.SubElement(root, "graph", id="literature", edgedefault="directed")
    for node in result["nodes"]:
        item = ET.SubElement(graph, "node", id="n-" + node["id"])
        for key in ("label", "type", "evidence"):
            ET.SubElement(item, "data", key=key).text = (
                json.dumps(node[key], ensure_ascii=False) if key == "evidence" else node[key]
            )
    for edge in result["edges"]:
        item = ET.SubElement(graph, "edge", id="e-" + edge["id"],
                             source="n-" + edge["subject"], target="n-" + edge["object"])
        for key in ("predicate", "scope", "polarity", "evidence"):
            ET.SubElement(item, "data", key=key).text = (
                json.dumps(edge[key], ensure_ascii=False) if key == "evidence" else edge[key]
            )
    return ET.ElementTree(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--graphml", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = build(json.loads(args.input.read_text(encoding="utf-8-sig")))
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        graphml(result).write(args.graphml, encoding="utf-8", xml_declaration=True)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 2 if result["review"] else 0


if __name__ == "__main__":
    sys.exit(main())
