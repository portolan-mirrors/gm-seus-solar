#!/usr/bin/env python3
"""Layout, item-mirror, licence, provenance and style gates for every collection.

1. The root links exactly the collections in tools/gmseus.py, in its order.
2. Every collection here is single-file: one GeoParquet exposed as a
   collection-level `data` asset with no items (PORTO-CORE-017). They carry their data at collection level, so they
   are exempt from the item mirror. A collection with item links MUST publish
   `items.parquet` with role `collection-mirror` (PORTO-FMT-040,
   PORTO-FMT-041); the test fails if one is missing, so a later change that
   adds items cannot skip it.
3. The root and every collection carry CC-BY-4.0, the licence link and the
   cite-as link to the pinned Zenodo DOI; every collection carries the
   dataset and article citations.
4. Each collection's source asset and via link name the Zenodo ZIP and record
   tools/upstream.json pins, with Zenodo's size and MD5, and the member the
   build converted (tools/build_report.json).
5. Each collection has a PMTiles link and a PMTiles `visual` asset with the
   same layers, exactly one default style, a thumbnail; every style's sources
   point at the collection's PMTiles, every source-layer is one of its
   layers, every `match` label exists in the data (the legend rule), and
   every `step` class has rows (the build counted them).
6. Every data, source, style, thumbnail, metadata and archive asset has
   file:size and file:checksum (PTL-AST-003); for files in git both must match
   the file. With LAYOUT_DATA_DIR=<publish dir> the data files are checked too.

    python3 tests/test_layout.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import gmseus  # noqa: E402

CAT = ROOT / "catalog"
failures: list[str] = []


def fail(msg: str) -> None:
    failures.append(msg)
    print(f"FAIL  {msg}")


def load(p: Path) -> dict:
    return json.loads(p.read_text())


report = load(ROOT / "tools" / "build_report.json")
up = load(ROOT / "tools" / "upstream.json")
DATA_DIR = Path(os.environ["LAYOUT_DATA_DIR"]).resolve() if os.environ.get("LAYOUT_DATA_DIR") else None
root = load(CAT / "catalog.json")
children = [(CAT / link["href"]).resolve() for link in root["links"] if link["rel"] == "child"]
expected = [(CAT / c / "collection.json").resolve() for c in gmseus.COLLECTION_IDS]
if children != expected:
    fail(f"root child links {children} are not exactly {expected}")
if report.get("record_id") != up["record_id"] or report["zip"]["md5"] != up["zip"]["md5"]:
    fail(f"build report record {report.get('record_id')} / md5 {report['zip']['md5']} is not "
         f"the pinned {up['record_id']} / {up['zip']['md5']}")
if not (CAT / "_assets" / "icon.png").is_file():
    fail("catalog/_assets/icon.png is missing")


def links(obj: dict) -> set[tuple[str, str]]:
    return {(link["rel"], link["href"]) for link in obj["links"]}


def check_licence(obj: dict, where: str) -> None:
    if obj.get("license") != gmseus.LICENSE_ID:
        fail(f"{where}: license {obj.get('license')!r}, expected {gmseus.LICENSE_ID}")
    if ("license", gmseus.LICENSE_URL) not in links(obj):
        fail(f"{where}: no license link to {gmseus.LICENSE_URL}")
    if ("cite-as", f"https://doi.org/{up['doi']}") not in links(obj):
        fail(f"{where}: no cite-as link to the pinned DOI {up['doi']}")


check_licence(root, "catalog.json")
if up["license"] != gmseus.LICENSE_ZENODO:
    fail(f"tools/upstream.json licence {up['license']!r} is not {gmseus.LICENSE_ZENODO}")


def multihash(path: Path) -> str:
    return "1220" + hashlib.sha256(path.read_bytes()).hexdigest()


LIVE_DATA_ROLES = {"data", "visual", "collection-mirror"}
SAFE_PART = re.compile(r"[A-Za-z0-9._-]+")


def check_files(assets: dict, where: str, base: Path, data: bool = False) -> None:
    """Every file asset declares file:size and file:checksum; for a file in
    git (style, thumbnail) both must match the file on disk. With data=True,
    `base` is a local build and every current data file must exist there."""
    for key, a in assets.items():
        roles = set(a.get("roles", []))
        for f in ("file:size", "file:checksum"):
            if f not in a:
                fail(f"{where}: asset {key} has no {f}")
        if roles & {"source", "metadata"}:
            if len(roles) != 1:
                fail(f"{where}: asset {key} combines the {roles} roles with others")
            continue  # remote files: checked against the build report below
        href = a.get("href", "")
        parts = href.split("/")
        if parts[0] != "." or len(parts) < 2 or not all(
                SAFE_PART.fullmatch(p) and p not in (".", "..") for p in parts[1:]):
            fail(f"{where}: asset {key} href {href!r} is not a ./ path inside its folder")
            continue
        local = base / href
        if data:
            if not (roles & LIVE_DATA_ROLES):
                continue
            if not local.is_file():
                fail(f"{where}: asset {key} ({href}) is missing from the local build")
                continue
        if local.is_file() and "file:checksum" in a:
            if a.get("file:size") != local.stat().st_size or a["file:checksum"] != multihash(local):
                fail(f"{where}: asset {key} file:size/file:checksum do not match {href}")


def colour_expr(layer: dict):
    paint = layer.get("paint", {})
    return next((paint[k] for k in ("circle-color", "line-color", "fill-color") if k in paint), None)


def walk(expr):
    if isinstance(expr, list):
        yield expr
        for x in expr[1:]:
            yield from walk(x)


import make_catalog  # noqa: E402

for cid in gmseus.COLLECTION_IDS:
    path = CAT / cid / "collection.json"
    coll = load(path)
    rep = report["collections"][cid]
    spec = gmseus.LAYERS[cid]
    if coll["id"] != cid:
        fail(f"{path}: id {coll['id']!r}")
    check_licence(coll, cid)
    if (coll.get("sci:citation") != gmseus.citation_dataset(up) or coll.get("sci:doi") != up["doi"]
            or coll.get("sci:publications") != [{"doi": gmseus.PAPER_DOI,
                                                  "citation": gmseus.CITATION_PAPER}]):
        fail(f"{cid}: sci:citation / sci:doi / sci:publications differ from tools/gmseus.py")
    if coll.get("gmseus:zenodo_record") != up["record_id"] or coll.get("gmseus:member") != rep["member"]:
        fail(f"{cid}: gmseus:zenodo_record / gmseus:member differ from upstream.json / the build")
    if rep["member"] != up["members"][cid]["name"]:
        fail(f"{cid}: the build converted {rep['member']}, upstream.json pins "
             f"{up['members'][cid]['name']}")
    assets = coll["assets"]
    check_files(assets, cid, path.parent)
    if DATA_DIR:
        check_files(assets, f"{cid} (data)", DATA_DIR / cid, data=True)

    src = assets.get("source", {})
    if (src.get("href") != up["zip"]["url"] or src.get("file:size") != up["zip"]["size"]
            or src.get("file:checksum") != make_catalog.md5_multihash(up["zip"]["md5"])):
        fail(f"{cid}: source asset is not the pinned {up['zip']['url']} with Zenodo's size and MD5")
    if up["members"][cid]["name"] not in src.get("description", ""):
        fail(f"{cid}: source asset does not name the member converted")
    if ("via", f"{gmseus.ZENODO}/records/{up['record_id']}") not in links(coll):
        fail(f"{cid}: no via link to the pinned Zenodo record")
    readme = next(f for f in up["files"] if f["key"] == "README.txt")
    doc = assets.get("documentation", {})
    if (doc.get("href") != readme["url"] or doc.get("file:size") != readme["size"]
            or doc.get("file:checksum") != make_catalog.md5_multihash(readme["md5"])):
        fail(f"{cid}: documentation asset is not the pinned README.txt")

    items = [link for link in coll["links"] if link["rel"] == "item"]
    data = [k for k, a in assets.items() if "data" in a.get("roles", [])]
    if items:
        mirror = [a for a in assets.values() if "collection-mirror" in a.get("roles", [])
                  and a["href"] == "./items.parquet"]
        if not mirror:
            fail(f"{cid}: has {len(items)} items but no items.parquet collection-mirror asset")
    elif data != ["data"]:
        fail(f"{cid}: single-file collection needs exactly one collection-level data asset, has {data}")
    if assets.get("data", {}).get("table:row_count") != rep["rows"]:
        fail(f"{cid}: data table:row_count is not the build's {rep['rows']}")
    if coll.get("table:row_count") != rep["rows"]:
        fail(f"{cid}: collection table:row_count is not the build's {rep['rows']}")
    names = [c["name"] for c in coll["table:columns"]]
    if names != [c for c, _t in rep["columns"]]:
        fail(f"{cid}: table:columns are not the built file's columns")

    pm = [link for link in coll["links"] if link["rel"] == "pmtiles"]
    styles = {k: a for k, a in assets.items() if "style" in a.get("roles", [])}
    pm_asset = assets.get("pmtiles", {})
    if (pm_asset.get("type") != "application/vnd.pmtiles" or "visual" not in pm_asset.get("roles", [])
            or pm_asset.get("pmtiles:layers") != rep["tile_layers"]):
        fail(f"{cid}: needs a PMTiles visual asset with the built layers {rep['tile_layers']}")
    if "thumbnail" not in assets:
        fail(f"{cid}: no thumbnail asset")
    if len(pm) != 1 or not pm[0].get("pmtiles:layers"):
        fail(f"{cid}: needs one pmtiles link with pmtiles:layers")
        continue
    layers = set(pm[0]["pmtiles:layers"])
    defaults = [k for k, a in styles.items() if "default" in a["roles"]]
    if defaults != [f"style-{spec['default']}"]:
        fail(f"{cid}: default styles {defaults}, expected style-{spec['default']}")
    if sorted(styles) != sorted(f"style-{s}" for s in spec["styles"]):
        fail(f"{cid}: styles {sorted(styles)} differ from tools/gmseus.py")
    for key, a in styles.items():
        style = load(path.parent / a["href"])
        for name, s in style["sources"].items():
            if s.get("url") != f"pmtiles://../{cid}.pmtiles":
                fail(f"{cid}/{key}: source {name} url {s.get('url')}")
        sid = key.removeprefix("style-")
        if sid in gmseus.STEPS:
            counts = rep.get("step_counts", {}).get(sid)
            if not counts or not all(counts["classes"]):
                fail(f"{cid}/{key}: the build found an empty class or did not count: {counts}")
        for layer in style["layers"]:
            if layer.get("source-layer") not in layers:
                fail(f"{cid}/{key}: layer {layer['id']} reads {layer.get('source-layer')!r}, "
                     f"not one of {sorted(layers)}")
            for expr in walk(colour_expr(layer)):
                if expr[0] != "match":
                    continue
                column = expr[1][1][1] if expr[1][0] == "coalesce" else expr[1][1]
                present = {str(v) for v, _n in rep["match"][column] if v is not None}
                for lb in sorted(set(expr[2:-1:2]) - present):
                    fail(f"{cid}/{key}: legend lists {lb!r}, which the data does not have")
    print(f"ok    {cid}")

if failures:
    raise SystemExit(1)
print("layout, item-mirror, licence, provenance and style gates passed")
