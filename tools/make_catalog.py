#!/usr/bin/env python3
"""Write the STAC metadata, styles and READMEs under catalog/.

    python3 tools/make_catalog.py [--data-dir ../gm-seus-solar-work/publish]

Inputs:
  tools/gmseus.py           facts about GM-SEUS, the layers, columns and styles
  tools/upstream.json       the Zenodo version mirrored, and the last check
  tools/build_report.json   what the last build measured
  tools/archives.json       earlier versions tools/sync.py archived
  <data-dir>/<id>/...       the built files, for file:size and file:checksum.
                            Without --data-dir the sizes and checksums already
                            in the JSON are kept.

Generated, never hand-edited: catalog.json, every collection.json, every
styles/*.json, every README.md and every collection's AGENTS.md. The root
catalog/AGENTS.md is hand-written and this script never touches it. Running
it twice changes nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gmseus  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / "catalog"
SLUG = "gm-seus-solar"
PUBLIC = f"https://data.source.coop/portolan-mirrors/{SLUG}"
HOSTING = f"https://source.coop/portolan-mirrors/{SLUG}"
REPO = f"https://github.com/portolan-mirrors/{SLUG}"
BROWSER = "https://browser.portolan-sdi.org/#/external/"
CONTACT = "nissim@radiant.earth"
ISSUE = "https://github.com/portolan-sdi/portolan-data/issues/206"
SCHEMA = "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"
FILE_EXT = "https://stac-extensions.github.io/file/v2.1.0/schema.json"
TABLE_EXT = "https://stac-extensions.github.io/table/v1.2.0/schema.json"
WEBMAP_EXT = "https://stac-extensions.github.io/web-map-links/v1.3.0/schema.json"
SCI_EXT = "https://stac-extensions.github.io/scientific/v1.0.0/schema.json"
ROOT_TITLE = "GM-SEUS: ground-mounted solar energy in the United States (arrays and panel-rows)"
CITE_TITLE = ("Stid et al. (2025), A harmonized dataset of ground-mounted solar energy in the "
              "US with enhanced metadata, Scientific Data")
BASEMAP_CREDIT = ("Esri World Light Gray Base basemap: Esri, HERE, Garmin, (c) OpenStreetMap "
                  "contributors, and the GIS user community")
ZIP_TYPE = "application/zip"
COMMON_KEYWORDS = ["solar", "photovoltaic", "energy infrastructure", "land use", "GM-SEUS",
                   "United States"]

PROVIDERS = [
    {"name": "Stid et al., Michigan State University (GM-SEUS)",
     "description": ("Compile GM-SEUS from existing solar datasets, machine learning and "
                     "object-based image analysis, and publish each version on Zenodo under "
                     "CC BY 4.0."),
     "roles": ["producer", "licensor"],
     "url": gmseus.CODE_URL},
    {"name": "Portolan Mirrors",
     "description": ("Converts the final arrays and panel-rows GeoPackages of GM-SEUS to "
                     "GeoParquet and PMTiles, writes the documentation, styles and thumbnails, "
                     "and hosts the mirror on Source Cooperative."),
     "roles": ["processor", "host"],
     "url": REPO,
     "email": CONTACT},
]

TYPE_MAP = {"VARCHAR": "string", "INTEGER": "int32", "BIGINT": "int64", "DOUBLE": "float64",
            "FLOAT": "float32", "BOOLEAN": "boolean", "BLOB": "binary", "GEOMETRY": "binary"}


def multihash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return "1220" + h.hexdigest()


def md5_multihash(md5: str) -> str:
    """Zenodo's MD5 as a multihash: code 0xd5 (md5) as the varint d5 01, then
    the length 0x10 (16 bytes)."""
    return "d50110" + md5


def file_info(path: Path) -> dict:
    return {"file:size": path.stat().st_size, "file:checksum": multihash(path)}


def browser(url: str) -> str:
    return BROWSER + url.removeprefix("https://")


def nav_links(json_url: str, title: str) -> list[dict]:
    return [
        {"rel": "alternate", "href": browser(json_url), "type": "text/html",
         "title": f"{title} in the Portolan data browser"},
        {"rel": "vcs", "href": REPO, "type": "text/html", "title": "Source repository"},
        {"rel": "issues", "href": REPO + "/issues", "type": "text/html", "title": "Issue tracker"},
        {"rel": "about", "href": HOSTING, "type": "text/html",
         "title": "Hosting page on Source Cooperative"},
    ]


def nav_line(json_url: str) -> str:
    return (f"[Open in data browser]({browser(json_url)}) · [Source repository]({REPO}) · "
            f"[Report a problem]({REPO}/issues) · [Hosting repository]({HOSTING})")


def dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, ensure_ascii=False) + "\n"
    if not path.exists() or path.read_text() != text:
        path.write_text(text)


def write_text(path: Path, text: str) -> None:
    if not path.exists() or path.read_text() != text:
        path.write_text(text)


def record_url(up: dict) -> str:
    return f"{gmseus.ZENODO}/records/{up['record_id']}"


def kept(old_assets: dict, key: str) -> dict:
    a = old_assets.get(key, {})
    if "file:checksum" not in a:
        raise SystemExit(f"no previous checksum for {key}; pass --data-dir")
    return {k: a[k] for k in ("file:size", "file:checksum")}


def versions(cid: str, archives: dict) -> dict:
    """Earlier versions recorded by tools/sync.py in tools/archives.json."""
    out = {}
    media = {"data": "application/vnd.apache.parquet", "pmtiles": "application/vnd.pmtiles"}
    for e in archives.get("entries", []):
        if e["collection"] != cid:
            continue
        name = f"version-{e['label']}" + ("" if e["key"] == "data" else "-pmtiles")
        out[name] = {
            "href": "./" + e["to"].removeprefix(f"{cid}/"), "type": media[e["key"]],
            "title": f"Earlier version: built from GM-SEUS {e['version']} (Zenodo record "
                     f"{e['record_id']}), replaced by a later sync",
            "description": "The file served before a sync replaced it. Never overwritten.",
            "roles": ["archive"], "file:size": e["file:size"],
            "file:checksum": e["file:checksum"]}
    return dict(sorted(out.items()))


def thumb_asset(cdir: Path, title: str) -> dict:
    if not (cdir / "thumbnail.png").exists():
        return {}
    frame = gmseus.THUMB_FRAMES.get(cdir.name)
    where = (f"framed on {frame['label']}" if frame else "framed to the collection's extent")
    return {"thumbnail": {"href": "./thumbnail.png", "type": "image/png",
                          "title": f"{title}: default style over a light basemap",
                          "description": "Rendered by tools/thumbnail.py from the PMTiles, "
                                         f"{where}, drawn over the "
                                         f"{BASEMAP_CREDIT} (Esri's terms, not CC BY 4.0).",
                          "roles": ["thumbnail"], **file_info(cdir / "thumbnail.png")}}


# --- styles --------------------------------------------------------------------
def step_expr(st: dict) -> list:
    """Grey where the value is missing (-9999 or null), else one colour per class."""
    classes = ["step", st["expr"], st["colours"][0]]
    for b, c in zip(st["breaks"], st["colours"][1:]):
        classes += [b, c]
    return ["case", ["<", st["expr"], 0], gmseus.GREY, classes]


def match_values(cid: str, col: str, rep: dict) -> list[str]:
    """The values of `col` in this collection that have their own colour."""
    pal = gmseus.PALETTES.get(f"{col}@{cid}") or gmseus.PALETTES[col]
    return [v for v, _n in rep["collections"][cid]["match"][col]
            if v is not None and v in pal and v != "_other"]


def colour_of(cid: str, sid: str, rep: dict) -> tuple[list, str, str]:
    spec = gmseus.LAYERS[cid]
    if sid in gmseus.STEPS:
        st = gmseus.STEPS[sid]
        return step_expr(st), st["text"], f"{spec['title']} {st['title']}"
    m = gmseus.MATCHES[sid]
    col = m["column"]
    pal = gmseus.PALETTES.get(f"{col}@{cid}") or gmseus.PALETTES[col]
    colour = ["case", ["has", col], ["match", ["get", col]], gmseus.GREY]
    inner = colour[2]
    for v in match_values(cid, col, rep):
        inner += [v, pal[v]]
    inner.append(pal.get("_other") or gmseus.GREY)
    return colour, m["text"], f"{spec['title']} {m['title']}"


def style_doc(cid: str, sid: str, rep: dict) -> tuple[str, str, dict]:
    colour, text, title = colour_of(cid, sid, rep)
    layers = [
        # The fill stays the first layer: the data browser builds its legend
        # from it.
        {"id": cid, "type": "fill", "source": cid, "source-layer": cid,
         "paint": {"fill-color": colour, "fill-opacity": 0.7}},
        # An outline in the same colours keeps polygons smaller than a pixel
        # visible at low zoom.
        {"id": f"{cid}-outline", "type": "line", "source": cid, "source-layer": cid,
         "paint": {"line-color": colour, "line-opacity": 0.9,
                   "line-width": ["interpolate", ["linear"], ["zoom"], 0, 1.2, 10, 0.8,
                                  14, 0.4]}},
    ]
    if cid == "arrays":
        # Below zoom 10 most arrays are smaller than a pixel: each one's
        # centroid as a dot, sized by its land area.
        layers.append({
            "id": "arrays-centroids", "type": "circle", "source": cid,
            "source-layer": "arrays-centroids", "maxzoom": 10,
            "paint": {"circle-color": colour, "circle-opacity": 0.85,
                      "circle-radius": ["interpolate", ["linear"], ["zoom"],
                                        0, ["step", ["get", "totArea"], 1.6, 100000, 2.4,
                                            1000000, 3.4],
                                        9, ["step", ["get", "totArea"], 3, 100000, 4.5,
                                            1000000, 6.5]],
                      "circle-stroke-color": "#ffffff",
                      "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 0, 0, 8,
                                              0.5]}})
    style = {"version": 8, "name": title,
             "metadata": {"portolan:collection": cid, "description": text},
             "sources": {cid: {"type": "vector", "url": f"pmtiles://../{cid}.pmtiles",
                               "attribution": f"{gmseus.ATTRIBUTION}, CC BY 4.0"}},
             "layers": layers}
    return title, text, style


def col_type(t: str) -> str:
    if t.startswith("STRUCT"):
        return "struct"
    return TYPE_MAP[t.split("(")[0]]


def table_columns(cid: str, r: dict) -> list[dict]:
    out = []
    for name, t in r["columns"]:
        if name == "geometry":
            desc = (f"README: \"{gmseus.GEOMETRY_TEXT[cid]}\". {', '.join(r['geometry_types'])}, "
                    "WKB, reprojected by this mirror from the published EPSG:6350 (NAD83(2011) "
                    "/ Conus Albers) to OGC:CRS84 (longitude, latitude).")
        elif name == "bbox":
            desc = ("Added by this mirror. The feature's bounding box (GeoParquet 1.1 covering), "
                    "for fast spatial filters.")
        elif gmseus.COLUMNS[cid].get(name):
            desc = gmseus.COLUMNS[cid][name]
            if not desc.startswith(("README", "Not in the README")):
                desc = f"README: \"{desc}\""
            code = r["missing"].get(name, {}).get("code", 0)
            if code:
                desc += f" -9999 marks a missing value ({code:,} rows)."
        else:
            raise SystemExit(f"{cid}: column {name} has no description in tools/gmseus.py")
        out.append({"name": name, "type": col_type(t), "description": desc})
    return out


def common_links(cid: str, title: str, up: dict) -> list[dict]:
    url = f"{PUBLIC}/{cid}/collection.json"
    return [
        {"rel": "root", "href": "../catalog.json", "type": "application/json", "title": ROOT_TITLE},
        {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": ROOT_TITLE},
        {"rel": "self", "href": url, "type": "application/json", "title": title},
        {"rel": "describedby", "href": "./README.md", "type": "text/markdown",
         "title": "Collection README"},
        {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown",
         "title": "Collection agent guide"},
        {"rel": "via", "href": record_url(up), "type": "text/html",
         "title": f"GM-SEUS {up['version']} on Zenodo (original source)"},
        {"rel": "license", "href": gmseus.LICENSE_URL, "type": "text/html",
         "title": gmseus.LICENSE_NAME},
        {"rel": "cite-as", "href": f"https://doi.org/{up['doi']}", "type": "text/html",
         "title": f"GM-SEUS {up['version']} dataset DOI (Zenodo)"},
        {"rel": "describedby", "href": gmseus.PAPER_URL, "type": "text/html", "title": CITE_TITLE},
        {"rel": "related", "href": f"https://doi.org/{gmseus.CONCEPT_DOI}", "type": "text/html",
         "title": "Every GM-SEUS version on Zenodo (concept DOI)"},
        {"rel": "related", "href": gmseus.CODE_URL, "type": "text/html",
         "title": "GM-SEUS processing code (GitHub)"},
        *nav_links(url, title),
    ]


def source_assets(cid: str, up: dict) -> dict:
    z = up["zip"]
    m = up["members"][cid]
    readme = next(f for f in up["files"] if f["key"] == "README.txt")
    return {
        "source": {
            "href": z["url"], "type": ZIP_TYPE,
            "title": f"{z['key']}, GM-SEUS {up['version']} on Zenodo",
            "description": (f"The archive this collection was converted from: its member "
                            f"`{m['name']}` ({m['usize']:,} bytes, CRC-32 {m['crc']:08x}). The "
                            "checksum is Zenodo's MD5 of the whole archive."),
            "roles": ["source"], "file:size": z["size"],
            "file:checksum": md5_multihash(z["md5"])},
        "documentation": {
            "href": readme["url"], "type": "text/plain",
            "title": f"GM-SEUS {up['version']} README.txt (Zenodo)",
            "description": ("The authors' README: version notes, the attribute fields of the "
                            "arrays and panel-rows, and the input data sources. The column "
                            "descriptions here quote it."),
            "roles": ["metadata"], "file:size": readme["size"],
            "file:checksum": md5_multihash(readme["md5"])},
    }


def collection(cid: str, rep: dict, up: dict, data_dir: Path | None, archives: dict) -> dict:
    spec = gmseus.LAYERS[cid]
    r = rep["collections"][cid]
    cdir = CAT / cid
    old = (json.loads((cdir / "collection.json").read_text())
           if (cdir / "collection.json").exists() else {})
    old_assets = old.get("assets", {})

    def info(key: str, name: str) -> dict:
        if data_dir is not None:
            return file_info(data_dir / cid / name)
        return kept(old_assets, key)

    title = f"GM-SEUS: {spec['title'][0].lower()}{spec['title'][1:]}"
    desc = (f"The README's description of the layer: \"{spec['what']}\". The GeoPackage "
            f"`{Path(r['member']).name}` of [GM-SEUS {up['version']}]({record_url(up)}) (Stid "
            "et al., Michigan State University) as GeoParquet with PMTiles. Every attribute is "
            "kept as published, including the -9999 missing code; the geometry is reprojected "
            "from EPSG:6350 to OGC:CRS84. CC BY 4.0. Read the [agent guide](AGENTS.md) before "
            "you query.")
    style_assets = {}
    for sid in spec["styles"]:
        stitle, sdesc, style = style_doc(cid, sid, rep)
        path = cdir / "styles" / f"{sid}.json"
        dump(path, style)
        roles = ["style", "default"] if sid == spec["default"] else ["style"]
        style_assets[f"style-{sid}"] = {
            "href": f"./styles/{sid}.json", "type": "application/vnd.mapbox.style+json",
            "title": stitle, "description": sdesc, "roles": roles, **file_info(path)}
    pm_title = f"{title}, PMTiles (layers: {', '.join(r['tile_layers'])})"
    dropping = "--drop-densest-as-needed" in r["tippecanoe"]
    pm_desc = ("Vector tiles, zoom 0 to 14, for the styles below. "
               + ("At low zooms tippecanoe drops the densest panel-rows to keep tiles small; at "
                  "zoom 14 every panel-row is present. " if dropping else
                  "Every array is in every zoom, with its centroid in a second layer "
                  "(`arrays-centroids`) for the national view. ")
               + "Carries " + ", ".join(f"`{c}`" for c in r["tile_columns"]) + ".")
    assets = {
        "data": {"href": f"./{cid}.parquet", "type": "application/vnd.apache.parquet",
                 "title": f"{title}, GeoParquet (every source column)",
                 "description": "Every record and attribute of the GeoPackage, rows in Hilbert "
                                "order, with a bbox covering column.",
                 "roles": ["data"], **info("data", f"{cid}.parquet"),
                 "table:primary_geometry": "geometry", "table:row_count": r["rows"]},
        "pmtiles": {"href": f"./{cid}.pmtiles", "type": "application/vnd.pmtiles",
                    "title": pm_title, "description": pm_desc, "roles": ["visual"],
                    **info("pmtiles", f"{cid}.pmtiles"), "pmtiles:layers": r["tile_layers"]},
        **style_assets,
        **thumb_asset(cdir, title),
        **source_assets(cid, up),
        **versions(cid, archives),
    }
    y0, y1 = r["years"]
    extent = {"spatial": {"bbox": [r["bbox"]]},
              "temporal": {"interval": [[f"{y0}-01-01T00:00:00Z", f"{y1}-12-31T23:59:59Z"]]}}
    links = common_links(cid, title, up) + [
        {"rel": "pmtiles", "href": f"./{cid}.pmtiles", "type": "application/vnd.pmtiles",
         "title": pm_title, "pmtiles:layers": r["tile_layers"]}]
    coll = {
        "type": "Collection",
        "stac_version": "1.1.0",
        "stac_extensions": [SCHEMA, FILE_EXT, TABLE_EXT, WEBMAP_EXT, SCI_EXT],
        "id": cid,
        "title": title,
        "description": desc,
        "license": gmseus.LICENSE_ID,
        "keywords": COMMON_KEYWORDS + [spec["title"].lower()],
        "providers": PROVIDERS,
        "attribution": gmseus.ATTRIBUTION,
        "sci:doi": up["doi"],
        "sci:citation": gmseus.citation_dataset(up),
        "sci:publications": [{"doi": gmseus.PAPER_DOI, "citation": gmseus.CITATION_PAPER}],
        "extent": extent,
        "updated": up["synced"],
        "gmseus:version": up["version"],
        "gmseus:zenodo_record": up["record_id"],
        "gmseus:published": up["published"],
        "gmseus:member": r["member"],
        "assets": assets,
        "links": links,
        "table:columns": table_columns(cid, r),
        "table:row_count": r["rows"],
    }
    dump(cdir / "collection.json", coll)
    return coll


# --- READMEs -------------------------------------------------------------------
def fmt(v, nd=0) -> str:
    return f"{v:,.{nd}f}" if isinstance(v, (int, float)) else str(v)


def dist_line(r: dict, col: str, k: int = 8) -> str:
    allv = [(v, n) for v, n in r["distributions"][col] if v is not None]
    text = "; ".join(f"`{v}` ({n:,})" for v, n in allv[:k])
    if len(allv) > k:
        text += f"; and {len(allv) - k} more values ({sum(n for _v, n in allv[k:]):,} rows)"
    return text


def state_table(rep: dict, limit: int = 10) -> str:
    rows = ["| `STATEFP` | State | Arrays | Array area (km²) | DC capacity (MW) |",
            "|---|---|---|---|---|"]
    for s, n, area, mw in rep["collections"]["arrays"]["by_state"][:limit]:
        rows.append(f"| {s} | {gmseus.STATE_FIPS.get(s, '?')} | {n:,} | {area / 1e6:,.1f} | "
                    f"{mw:,.0f} |")
    return "\n".join(rows)


def styles_section(coll: dict) -> str:
    rows = "\n".join(f"| {a['title']}{' (default)' if 'default' in a['roles'] else ''} | "
                     f"{a['description']} |"
                     for k, a in coll["assets"].items() if k.startswith("style-"))
    return ("## Styles\n\n| Style | What it shows |\n|---|---|\n" + rows + "\n")


def columns_table(coll: dict) -> str:
    rows = ["| Column | Type | Description |", "|---|---|---|"]
    for c in coll["table:columns"]:
        rows.append(f"| `{c['name']}` | {c['type']} | {c['description']} |")
    return "\n".join(rows)


def provenance(cid: str, r: dict, up: dict) -> str:
    m = up["members"][cid]
    return (f"- Source: member `{m['name']}` of [`{up['zip']['key']}`]({up['zip']['url']}), "
            f"[GM-SEUS {up['version']} on Zenodo]({record_url(up)}) (DOI "
            f"[{up['doi']}](https://doi.org/{up['doi']}), published {up['published']}). Zenodo "
            f"MD5 of the archive `{up['zip']['md5']}`; the member's CRC-32 `{m['crc']:08x}`. "
            f"The GeoPackage's `last_change` is {r['gpkg_last_change']}.\n"
            f"- Conversion: [`tools/build_data.py`]({REPO}/blob/main/tools/build_data.py), with "
            "DuckDB's GDAL reader; only the two GeoPackages are read out of the archive, with "
            "HTTP Range requests. Values copied unchanged; the GeoPackage row id `fid` dropped "
            f"(`{gmseus.LAYERS[cid]['key']}` is the key); geometry reprojected from EPSG:6350 to "
            "OGC:CRS84; rows in Hilbert order; PMTiles by tippecanoe.\n"
            f"- Metadata last regenerated: {up['checked']}. A weekly job asks Zenodo for a newer "
            f"GM-SEUS version ([`tools/sync.py`]({REPO}/blob/main/tools/sync.py)).\n")


def what_section(cid: str, rep: dict, up: dict) -> str:
    r = rep["collections"][cid]
    if cid == "arrays":
        t = r["totals"]
        return (f"This version has **{r['rows']:,} arrays** (`table:row_count`) with a total "
                f"`totArea` of {t['totArea_m2'] / 1e6:,.0f} km² and a total `capMWDC` of "
                f"{t['capMWDC'] / 1000:,.0f} GW (reported or estimated). {t['with_rows']:,} "
                f"arrays have panel-rows (`numRow` > 0), {t['numRow']:,} in all. Installation "
                f"years (`instYr`) run from {r['years'][0]} to {r['years'][1]}. All of them lie "
                "in the conterminous United States (the bbox).\n\n"
                f"- Mount technology (`mount`): {dist_line(r, 'mount', 9)}.\n"
                f"- Module technology (`modType`): {dist_line(r, 'modType')}.\n"
                f"- Geometry confidence (`sourceConf`): {dist_line(r, 'sourceConf')}.\n")
    t = r["totals"]
    return (f"This version has **{r['rows']:,} panel-rows** (`table:row_count`) in "
            f"{t['arrays']:,} values of `arrayID`, with a total `rowArea` of "
            f"{t['rowArea_m2'] / 1e6:,.0f} km².\n\n"
            f"- Outline source (`pnlSource`): {dist_line(r, 'pnlSource')}.\n"
            f"- Mount technology (`rowMount`): {dist_line(r, 'rowMount')}.\n"
            f"- Array source (`Source`): {dist_line(r, 'Source')}.\n"
            f"- `version` (the GM-SEUS version that derived each row): "
            f"{dist_line(r, 'version', 4)}. {lag_note(up)}\n")


def member_version(name: str) -> str:
    """`..._2025_v2_0.gpkg` -> `v2_0` (the version token in a member name)."""
    return Path(name).stem.rsplit("_", 2)[-2] + "_" + Path(name).stem.rsplit("_", 1)[-1]


def lag_note(up: dict) -> str:
    """A sentence when the archive pairs arrays and panel-rows of different
    versions (v2.1 ships the v2.0 panel-rows), else nothing."""
    a = member_version(up["members"]["arrays"]["name"])
    p = member_version(up["members"]["panels"]["name"])
    if a == p:
        return ""
    return (f"The {up['version']} archive pairs the `{a}` arrays file with the `{p}` "
            "panel-rows file.")


def sources_table(r: dict) -> str:
    """The array `Source` codes with their names (README) and counts (build)."""
    rows = ["| `Source` | Arrays | Source dataset (README) |", "|---|---|---|"]
    for v, n in r["distributions"]["Source"]:
        if v in gmseus.SOURCE_NAMES:
            name, url = gmseus.SOURCE_NAMES[v]
            what = f"[{name}]({url})"
        else:
            base = next((k for k in gmseus.SOURCE_NAMES if str(v).startswith(k + "_")), None)
            if base:
                what = f"{base}, with GM-SEUS georeferencing or digitizing (suffix not defined)"
            elif str(v).startswith(("GMSEUS", "digMeta")):
                what = "GM-SEUS's own digitizing or georeferencing (code not defined)"
            else:
                what = "Not in this mirror's list of source names; see the authors' README"
        rows.append(f"| `{v}` | {n:,} | {what} |")
    nb = dict(map(tuple, r["distributions"]["newBound"]))
    redrawn = nb.get(1, 0) + nb.get("1", 0)
    return ("## Boundary sources\n\nThe dataset each array is attributed to, counted at build "
            f"time. {redrawn:,} arrays have `newBound = 1`: their outline is GM-SEUS's own "
            "buffer-dissolve-erode of panel-rows, whatever the `Source`. "
            "The v2.1 README: the `Source` attribution records \"the original spatial source "
            "and the georeferencing or digitization method for arrays derived from v1.0 point "
            "data\"; it does not define each compound code.\n\n" + "\n".join(rows) + "\n")


def quickstart(cid: str, data: str) -> str:
    if cid == "arrays":
        return f"""Array area and capacity by state (the answer to "how much land does solar
use where"):

```sql
SELECT STATEFP, count(*) AS arrays,
       round(sum(totArea) / 1e6, 1) AS area_km2,
       round(sum(capMWDC)) AS capacity_mw_dc
FROM read_parquet('{data}')
GROUP BY STATEFP
ORDER BY area_km2 DESC
LIMIT 10;
```"""
    return f"""Panel-rows and panel area by mount type:

```sql
SELECT rowMount, count(*) AS panel_rows, round(sum(rowArea) / 1e6, 1) AS row_area_km2
FROM read_parquet('{data}')
GROUP BY rowMount
ORDER BY panel_rows DESC;
```"""


def limitations(cid: str, r: dict, up: dict) -> str:
    """Short, generated list; the agent guide has the detail and the checks."""
    if cid == "arrays":
        items = ["Numeric columns use -9999 for missing values; the README does not name the code.",
                 "`capMWDC`, `capMWAC`, `instYr` and `tilt` mix reported values with the "
                 "authors' estimates: the README fills their gaps from the matching `...Est` "
                 "column.",
                 "`avgAzimuth` runs past 360."]
        if storage_empty(r):
            items.append("The battery storage values (`storMW`, `storMWh`, `storInstYr`) are "
                         "-9999 in every row.")
    else:
        items = [f"{r['orphan_rows']:,} panel-rows carry an `arrayID` that is not in the arrays "
                 f"layer, and {r['null_array_id']:,} have none.",
                 "`rowAzimuth` runs past 360.",
                 "`Source` holds array-source names; the panel-row outline source is the "
                 "undocumented `pnlSource`.",
                 # The README's count, quoted only for the record it was read from.
                 ("Not every array has panel-rows: of the v2.1 README's 18,502 arrays, "
                  "\"12,446 arrays (95 GW<sub>DC</sub>) include detailed panel-row "
                  "geometries\"." if str(up["record_id"]) == "21445384"
                  else "Not every array has panel-rows.")]
        lag = lag_note(up)
        if lag:
            items.insert(0, lag)
    if r["invalid_geometries"]:
        items.insert(0, f"{r['invalid_geometries']} geometries are not valid (OGC).")
    return ("## Known limitations\n\n" + "\n".join(f"- {i}" for i in items)
            + "\n\nThe [agent guide](AGENTS.md) has the counts, checks and workarounds.\n")


def collection_readme(cid: str, coll: dict, rep: dict, up: dict) -> str:
    r = rep["collections"][cid]
    url = f"{PUBLIC}/{cid}/collection.json"
    data = f"{PUBLIC}/{cid}/{cid}.parquet"
    files = [f"| GeoParquet | [`{cid}.parquet`]({data}) |",
             f"| PMTiles | [`{cid}.pmtiles`]({PUBLIC}/{cid}/{cid}.pmtiles) |",
             f"| Source archive (every layer) | [`{up['zip']['key']}`]({up['zip']['url']}) |",
             f"| The authors' README | [README.txt]({source_assets(cid, up)['documentation']['href']}) |"]
    extra = ""
    if cid == "arrays":
        extra = ("\nThe root [README](../README.md#array-area-by-state) has its result for the ten "
                 "states with the most array area.\n\n" + sources_table(r))
    extra += "\n" + limitations(cid, r, up)
    return f"""# {coll['title']}

{nav_line(url)}

{coll['description']}

## What the data shows

{what_section(cid, rep, up)}
## Quickstart

DuckDB, straight from the bucket. More recipes, and the quirks a query will hit, are in the
[agent guide](AGENTS.md).

{quickstart(cid, data)}
{extra}
## Files

| Asset | File |
|---|---|
{chr(10).join(files)}

{styles_section(coll)}
## Schema

{columns_table(coll)}

## Provenance

{provenance(cid, r, up)}
## License and citation

CC BY 4.0, like the whole catalog: see the root README's
[license and citation](../README.md#license-and-citation).
"""


def fill_table(r: dict) -> str:
    rows = []
    n = r["rows"]
    for c, m in r["missing"].items():
        k = m["null"] + m["code"]
        if not k:
            continue
        rows.append(f"| `{c}` | {m['null']:,} | {m['code']:,} | {100 * k / n:.0f}% |")
    if not rows:
        return ""
    return ("Rows with no value, counted at build time: null, or the -9999 code. Columns not "
            "listed are filled in every row.\n\n"
            "| Column | Null | -9999 | Share missing |\n|---|---|---|---|\n"
            + "\n".join(rows) + "\n")


STORAGE_NUMERIC = ("storMW", "storMWh", "storInstYr")


def storage_empty(r: dict) -> bool:
    """True when every row holds -9999 (not null) in all three numeric storage
    columns: the text and the claim check say exactly that."""
    return all(r["missing"][c]["code"] == r["rows"] for c in STORAGE_NUMERIC)


def storage_trap(r: dict, data: str) -> str:
    sy = r["storage_yes_with_mw"]
    tech = dict(map(tuple, r["distributions"]["storTech"]))
    other = [f"`{v}`" for v, _n in r["distributions"]["storTech"] if v not in (None, "Unknown")]
    tech_text = (f"`storTech` is `Unknown` in {tech.get('Unknown', 0):,} rows"
                 + (f"; the others spell the technologies several ways ({', '.join(other)})."
                    if other else "."))
    if storage_empty(r):
        return (f"- `storage` is `Yes` for {sy[0]:,} arrays, but `storMW`, `storMWh` and "
                f"`storInstYr` are -9999 in every row (measured). {tech_text}\n"
                "<!-- claim-check: SELECT 1 FROM read_parquet('" + data + "') WHERE storMW <> "
                "-9999 OR storMWh <> -9999 OR storInstYr <> -9999 LIMIT 1 -->")
    filled = ", ".join(f"`{c}` in {r['rows'] - r['missing'][c]['code'] - r['missing'][c]['null']:,}"
                       for c in STORAGE_NUMERIC)
    return (f"- `storage` is `Yes` for {sy[0]:,} arrays; rows with a storage value "
            f"(measured): {filled}. {tech_text}")


def agents_md(cid: str, coll: dict, rep: dict, up: dict) -> str:
    r = rep["collections"][cid]
    data = f"{PUBLIC}/{cid}/{cid}.parquet"
    other = f"{PUBLIC}/arrays/arrays.parquet"
    key = gmseus.LAYERS[cid]["key"]
    parts = [f"# Agent guide: {coll['title']}", "",
             f"Data: `{data}`. {', '.join(r['geometry_types'])} in OGC:CRS84. `{key}` is the key "
             "(the build checks that it is unique). The [catalog guide](../AGENTS.md) has the "
             "shared recipes and the traps that apply to both layers.", ""]
    if cid == "arrays":
        parts += ["## Recipe", "",
                  "Capacity installed per year, reported or estimated (`capMWDC`), for the "
                  "arrays with high geometry confidence:", "",
                  f"""```sql
SELECT instYr, count(*) AS arrays, round(sum(capMWDC)) AS mw_dc
FROM read_parquet('{data}')
WHERE sourceConf = 'high'
GROUP BY instYr
ORDER BY instYr DESC
LIMIT 10;
```""", "",
                  "## Traps", "",
                  "- `capMWDC`, `capMWAC`, `instYr`, `tilt` mix reported and estimated values; "
                  "the `...Est` columns hold the estimate alone. Compare the two to tell them "
                  "apart.",
                  storage_trap(r, data),
                  "- `totArea` is in m², measured in the published equal-area CRS (EPSG:6350). "
                  "To measure the geometry yourself, use `ST_Area_Spheroid(geometry)` with "
                  "`SET geometry_always_xy = true`; the totals agree to well under 0.01%.",
                  f"- {r['invalid_geometries']} geometries are not valid (OGC); `ST_MakeValid` "
                  "them before overlays.",
                  "- `STATEFP` and `COUNTYFP` are text with leading zeros (`06` is California).",
                  f"- `avgAzimuth` runs from {fmt(r['numeric']['avgAzimuth']['min'], 2)} to "
                  f"{fmt(r['numeric']['avgAzimuth']['max'])}, like the panel-rows' "
                  "`rowAzimuth`: use `avgAzimuth % 360` for a compass bearing.",
                  "- `latitude`/`longitude` are the NAD83 centroid; they sit within "
                  f"{r['latlon_offset_max_deg']:.5f} degrees of the geometry's centroid "
                  "(measured).",
                  ""]
    else:
        parts += ["## Recipe", "",
                  "Panel-rows with the attributes of their array (inner join: rows whose "
                  "`arrayID` is not in the arrays layer drop out, see the traps):", "",
                  f"""```sql
SELECT a.STATEFP, count(*) AS panel_rows, round(sum(p.rowArea) / 1e6, 2) AS row_area_km2
FROM read_parquet('{data}') p
JOIN read_parquet('{other}') a ON a.arrayID = p.arrayID
GROUP BY a.STATEFP
ORDER BY row_area_km2 DESC
LIMIT 10;
```""", "",
                  "## Traps", "",
                  f"- `arrayID` is a float here (whole numbers) and null in {r['null_array_id']:,} "
                  f"rows. {r['orphan_rows']:,} rows carry one of {r['orphan_array_ids']:,} "
                  f"`arrayID` values that are not in the {up['version']} arrays layer. "
                  + lag_note(up),
                  f"- `rowAzimuth` runs from {fmt(r['numeric']['rowAzimuth']['min'])} to "
                  f"{fmt(r['numeric']['rowAzimuth']['max'])}; {r['totals']['azimuth_360_plus']:,} "
                  "rows are 360 or more. Use `rowAzimuth % 360` for a compass bearing.",
                  "<!-- claim-check: SELECT 1 FROM read_parquet('" + data + "') WHERE rowAzimuth "
                  "< 0 OR rowAzimuth > 540 LIMIT 1 -->",
                  (f"- {r['invalid_geometries']} geometries are not valid (OGC); "
                   "`ST_MakeValid` them before overlays." if r["invalid_geometries"] else None),
                  "- `Source` names the array's source, not the panel-row's; use `pnlSource` "
                  "for where the outline came from.",
                  f"- `rowSpace` is -9999 in {r['missing']['rowSpace']['code']:,} rows.",
                  "- `rowMount` can disagree with the array's `mount`: Catalina Solar "
                  "(`arrayID` 3568, Kern County, California) is `fixed_axis` in the arrays layer and "
                  "every one of its panel-rows is `dual_axis`. Decide which you trust before "
                  "you count trackers.",
                  "<!-- claim-check: /* pinned: zenodo.21445384 */ SELECT 1 FROM (SELECT "
                  "count(*) FILTER (WHERE rowMount <> 'dual_axis') AS other, count(*) AS n FROM "
                  "read_parquet('" + data + "') WHERE arrayID = 3568) WHERE other > 0 OR n = 0 "
                  "UNION ALL SELECT 1 FROM read_parquet('" + other + "') WHERE arrayID = 3568 "
                  "AND mount <> 'fixed_axis' -->",
                  f"- {r['rows']:,} rows: filter on the `bbox` column first (see the catalog "
                  "guide) so DuckDB reads only the row groups it needs.",
                  ""]
    fills = fill_table(r)
    if fills:
        parts += ["## What is filled in", "", fills]
    return "\n".join(p for p in parts if p is not None)


def root(colls: list[dict], rep: dict, up: dict) -> None:
    url = f"{PUBLIC}/catalog.json"
    ver = up["version"]
    a, p = rep["collections"]["arrays"], rep["collections"]["panels"]
    desc = (f"Mirror of [GM-SEUS {ver}]({record_url(up)}), the Ground-Mounted Solar Energy in "
            "the United States dataset by Stid et al. (Michigan State University): "
            f"{a['rows']:,} commercial- and utility-scale solar arrays and {p['rows']:,} "
            "panel-rows, with array metadata (capacity, installation year, mount and module "
            "technology). Two collections, as GeoParquet with PMTiles. CC BY 4.0. Start with "
            "the [agent guide](AGENTS.md).")
    cat = {
        "type": "Catalog",
        "stac_version": "1.1.0",
        "stac_extensions": [SCHEMA],
        "id": SLUG,
        "title": ROOT_TITLE,
        "description": desc,
        "license": gmseus.LICENSE_ID,
        "updated": up["synced"],
        "links": [
            {"rel": "root", "href": "./catalog.json", "type": "application/json", "title": ROOT_TITLE},
            {"rel": "self", "href": url, "type": "application/json", "title": ROOT_TITLE},
            {"rel": "describedby", "href": "./README.md", "type": "text/markdown",
             "title": "Catalog README"},
            {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown",
             "title": "Catalog agent guide"},
            {"rel": "icon", "href": "./_assets/icon.png", "type": "image/png",
             "title": "Rows of solar panels (catalog icon, not a publisher logo)"},
            {"rel": "via", "href": record_url(up), "type": "text/html",
             "title": f"GM-SEUS {ver} on Zenodo (original source)"},
            {"rel": "license", "href": gmseus.LICENSE_URL, "type": "text/html",
             "title": gmseus.LICENSE_NAME},
            {"rel": "cite-as", "href": f"https://doi.org/{up['doi']}", "type": "text/html",
             "title": f"GM-SEUS {ver} dataset DOI (Zenodo)"},
            {"rel": "describedby", "href": gmseus.PAPER_URL, "type": "text/html",
             "title": CITE_TITLE},
            *[{"rel": "child", "href": f"./{c['id']}/collection.json", "type": "application/json",
               "title": c["title"]} for c in colls],
            *nav_links(url, ROOT_TITLE),
        ],
    }
    dump(CAT / "catalog.json", cat)
    rows = []
    for c in colls:
        r = rep["collections"][c["id"]]
        link = browser(f"{PUBLIC}/{c['id']}/collection.json")
        name = c["title"].removeprefix("GM-SEUS: ")
        rows.append(f"| [{name[0].upper() + name[1:]}]({link}) | `{Path(r['member']).name}` | "
                    f"{c['table:row_count']:,} | "
                    f"[README]({c['id']}/README.md) · [agent guide]({c['id']}/AGENTS.md) |")
    arrays_pq = f"{PUBLIC}/arrays/arrays.parquet"
    lag = lag_note(up)
    lag = f"{lag} " if lag else ""
    storage_not_for = (", or battery storage sizes (see Known gaps)" if storage_empty(a) else "")
    storage_gap = ("- **Battery storage values.** The README lists `storMW`, `storMWh` and "
                   "`storInstYr`\n  \"from LBNL USS\", but every row holds -9999 in "
                   f"{ver} (the [arrays agent guide](arrays/AGENTS.md) has the check).\n"
                   if storage_empty(a) else "")
    readme = f"""# {ROOT_TITLE}

{nav_line(url)}

{desc}

## Collections

| Collection | GeoPackage in `{up['zip']['key']}` | Records | Docs |
|---|---|---|---|
{chr(10).join(rows)}

The archive also holds the NAIP-only arrays and panel-rows, the panel-rows without quality
control, the rooftop arrays and two random-forest tables, and the record has a separate
`LabeledImages.zip` of image chips for deep learning. This mirror carries the two layers the
README calls the "Final array dataset" and the "Final panel-row dataset". It leaves out the
rest: the v2.1 README calls the rooftop layer "intended as an exclusionary resource", and
says that as of v2.0 the training tables and labeled images "have not been updated beyond
v1.0".

## Array area by state

The total array footprint (`totArea`, m²: "total land footprint of panel-rows and the space
between them", README) by state, straight from the bucket:

```sql
SELECT STATEFP, count(*) AS arrays,
       round(sum(totArea) / 1e6, 1) AS area_km2,
       round(sum(capMWDC)) AS capacity_mw_dc
FROM read_parquet('{arrays_pq}')
GROUP BY STATEFP
ORDER BY area_km2 DESC
LIMIT 10;
```

Measured at build time (`State` is the Census postal code of `STATEFP`):

{state_table(rep)}

In all, {a['totals']['totArea_m2'] / 1e6:,.0f} km² over {len(a['by_state'])} values of
`STATEFP`.

## Uses and limits

- **What it is for.** The request that started this mirror
  ([portolan-data#206]({ISSUE})): measure the land area of solar, and join arrays to land
  cover and grid data. `totArea`, `capMWDC` and the outlines support that directly.
- **Accuracy, as the authors state it.** The v2.0 README gives the installation-year method,
  "extending range to 2006–2024", an "MAE: 1.84 years" (`instYr` here also holds earlier
  years, from other sources). The v2.1 README: "When restricted to arrays verifiable through
  high-resolution satellite and aerial imagery (hand-delineated spatial data sources and/or
  containing panel-row information ~ low commission error), the dataset contains 15,835
  arrays, representing 179 GW<sub>DC</sub> and 3,032 km<sup>2</sup>". `sourceConf` rates each
  geometry `high`, `medium` or `low`; filter on it when false positives matter.
- **Not for.** Rooftop solar (the README's rooftop layer is not mirrored), or reported
  capacity where `capMWDC` equals the estimate `capMWDCest` (the README: "gaps filled in by
  **capMWDCest**"){storage_not_for}.

## Known gaps

{storage_gap}- **Panel-rows and arrays.** {lag}{p['orphan_rows']:,} panel-rows name one of
  {p['orphan_array_ids']:,} `arrayID` values that are not in the arrays layer, and
  {p['null_array_id']:,} have none.
- **Undocumented or mislabelled panel columns.** The panel-row `Source` holds array-source
  names; the outline source the README describes is in `pnlSource`, which the README does not
  list. `rowAzimuth` runs to 540 degrees.
- **Coverage.** Commercial- and utility-scale ground-mounted solar in the conterminous United
  States; the README calls the rooftop layer "Non-exhaustive" and rooftop systems are not in
  these collections.
- **Estimates fill gaps.** Capacity, installation year, tilt and ground-cover ratio are
  reported where a source gave them and estimated otherwise; the README describes each
  estimate.

## The source

The GM-SEUS team publishes each version on Zenodo under the concept DOI
[{gmseus.CONCEPT_DOI}](https://doi.org/{gmseus.CONCEPT_DOI}). This mirror converts
[{ver}]({record_url(up)}) (published {up['published']}). The README of v2.1: "All input
datasets and solar panel-row delineation results are up-to-date through November 7th, 2025."
The processing code is at [{gmseus.CODE_URL.removeprefix('https://')}]({gmseus.CODE_URL}).

## License and citation

GM-SEUS is licensed [CC BY 4.0]({gmseus.LICENSE_URL}): the Zenodo record's licence field is
`cc-by-4.0`. This catalog's converted files, styles, the data layer of the thumbnails and the
documentation are shared under CC BY 4.0 too. The thumbnails draw the data over the
{BASEMAP_CREDIT}; that basemap is Esri's, under Esri's terms, and not covered by CC BY 4.0.

GM-SEUS compiles boundaries from other datasets, each under its own licence. The authors'
`sourceDataLicenses.xlsx` (in `Documentation.zip` on the record) lists, among others,
OpenStreetMap under the ODbL and TZ-SAM under CC BY-NC 4.0, and marks each as compliant with
GM-SEUS. The `Source` column names the dataset each array is attributed to (arrays with
`newBound = 1` have an outline GM-SEUS re-derived from panel-rows); check that source's terms
for reuse beyond CC BY 4.0.

Cite the dataset and the article:

> {gmseus.citation_dataset(up)}

> {gmseus.CITATION_PAPER}

## Contact

The mirror is maintained in [{REPO.removeprefix('https://github.com/')}]({REPO}) and answers
[portolan-data#206]({ISSUE}). Report a problem in its [issue tracker]({REPO}/issues), or write to
{CONTACT}. Questions about the data itself go to the GM-SEUS authors (the Zenodo record and
the [code repository]({gmseus.CODE_URL})).
"""
    write_text(CAT / "README.md", readme)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data-dir", type=Path)
    args = ap.parse_args()
    rep = json.loads((ROOT / "tools" / "build_report.json").read_text())
    up = json.loads((ROOT / "tools" / "upstream.json").read_text())
    arch_path = ROOT / "tools" / "archives.json"
    archives = json.loads(arch_path.read_text()) if arch_path.exists() else {}
    if rep["zip"]["md5"] != up["zip"]["md5"]:
        raise SystemExit(f"tools/build_report.json was built from md5 {rep['zip']['md5']}, "
                         f"tools/upstream.json records {up['zip']['md5']}; rebuild first")
    colls = [collection(cid, rep, up, args.data_dir, archives) for cid in gmseus.COLLECTION_IDS]
    for c in colls:
        write_text(CAT / c["id"] / "README.md", collection_readme(c["id"], c, rep, up))
        write_text(CAT / c["id"] / "AGENTS.md", agents_md(c["id"], c, rep, up))
    root(colls, rep, up)
    print("catalog written")


if __name__ == "__main__":
    main()
