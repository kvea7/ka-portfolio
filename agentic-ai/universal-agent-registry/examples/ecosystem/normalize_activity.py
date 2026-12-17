"""Generic local CSV adapter: merge typed endpoint IDs and optional catalog classifications.
No network access and no guessing based on display names. CSV files must be authorized,
metadata-only, and already scoped to the snapshot observation window.
"""
import argparse
import csv
from pathlib import Path
from app.ecosystem import Snapshot

MAX_BYTES = 2_000_000
ACTIVITY_FIELDS = {"event_id","source_id","source_name","source_kind","target_id","target_name",
                   "target_kind","relation","basis","reference"}
CATALOG_FIELDS = {"id","kind","approval","sensitivity","boundary"}

def rows(path, fields, limit):
    if Path(path).stat().st_size > MAX_BYTES:
        raise ValueError("Export exceeds 2 MB")
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames or set(reader.fieldnames) != fields or len(reader.fieldnames) != len(fields):
            raise ValueError("CSV header does not match documented schema")
        for i, row in enumerate(reader):
            if i >= limit or None in row or any(v is None for v in row.values()):
                raise ValueError("Too many rows or invalid column count")
            yield row

def normalize(activity, catalog, *, scope, collector, reference, observed_at):
    classification = {}
    if catalog:
        for r in rows(catalog, CATALOG_FIELDS, 500):
            if r["id"] in classification:
                raise ValueError("Duplicate catalog ID")
            classification[r["id"]] = r
    nodes, edges = {}, []
    for row in rows(activity, ACTIVITY_FIELDS, 1500):
        for side in ("source","target"):
            nid, name, kind = (row[f"{side}_{f}"] for f in ("id","name","kind"))
            node = {"id":nid, "name":name, "kind":kind}
            if nid in classification:
                entry = classification[nid]
                if entry["kind"] != kind:
                    raise ValueError("Catalog and activity disagree on asset kind")
                node.update({k:entry[k] or "unknown" for k in ("approval","sensitivity","boundary")})
            if nid in nodes and nodes[nid] != node:
                raise ValueError("Conflicting identity metadata; use stable scoped IDs")
            nodes[nid] = node
        edges.append({"id":row["event_id"],"source":row["source_id"],"target":row["target_id"],
                      "relation":row["relation"],"basis":row["basis"],"reference":row["reference"]})
    return Snapshot(scope=scope,collector=collector,reference=reference,observed_at=observed_at,
                    nodes=list(nodes.values()),edges=edges)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("activity"); p.add_argument("--catalog");p.add_argument("--scope",required=True)
    p.add_argument("--collector",required=True);p.add_argument("--reference",required=True)
    p.add_argument("--observed-at",required=True);p.add_argument("--out",required=True)
    a=p.parse_args()
    snapshot=normalize(a.activity,a.catalog,scope=a.scope,collector=a.collector,reference=a.reference,observed_at=a.observed_at)
    with open(a.out,"x",encoding="utf-8") as file:
        file.write(snapshot.model_dump_json(indent=2)+"\n")

if __name__ == "__main__":
    main()
