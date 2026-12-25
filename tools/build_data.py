#!/usr/bin/env python3
"""Build one GeoParquet and one PMTiles per GM-SEUS layer from the GeoPackages
inside GMSEUS.zip of the Zenodo version tools/upstream.json pins.

    python3 tools/build_data.py --work ../gm-seus-solar-work [--fresh]

GMSEUS.zip is about 3.7 GB; the two GeoPackages this mirror converts are
about 0.6 GB of it compressed. tools/remote_zip.py reads the archive's
central directory and streams only those two members from Zenodo with Range
requests (one request at a time, at most one a second), checking each
member's size and CRC-32 against the directory. They are kept in
<work>/src/<record>/ and reused while size and CRC-32 match (--fresh fetches
them again).

Per layer (tools/gmseus.py LAYERS names the collection):

1. Read the GeoPackage table with DuckDB's GDAL reader (ST_Read). Every
   attribute is copied unchanged, with its GeoPackage type, including the
   -9999 missing code; the GeoPackage row id `fid` is dropped (`arrayID` or
   `panelID` is the key) and `geom` becomes `geometry`.
2. Reproject the geometry from EPSG:6350 (NAD83(2011) / Conus Albers, as
   published) to OGC:CRS84, and write GeoParquet 1.1 with a bbox covering
   column, rows in Hilbert order then by key, ZSTD.
3. Tile a column subset with tippecanoe into PMTiles. The arrays PMTiles has
   a second layer, `arrays-centroids` (each array's latitude/longitude
   columns as a point), so a national view shows arrays that are smaller
   than a pixel.

Guards stop the build: a ZIP member pattern matching no file or several, a
GeoPackage with more than one table or another CRS, a column with no
description in tools/gmseus.py, a geometry type outside the expected ones, a
row count that differs from the GeoPackage's, a key that is null or
repeated, or a styled category value with no colour.

Outputs are built in a private staging directory and promoted into
<work>/publish/<collection>/ only after every layer built, with
tools/build_report.json (counts, content hashes, bbox, columns, value
distributions, missing-code counts, totals by state), which
tools/make_catalog.py and tools/sync.py read.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gmseus  # noqa: E402
import remote_zip  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "tools" / "build_report.json"
UPSTREAM = ROOT / "tools" / "upstream.json"
INCOMPLETE = ".promotion-incomplete"
LOCK = ".build.lock"
SRC_CRS = "EPSG:6350"


def crc32(path: Path) -> int:
    c = 0
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            c = zlib.crc32(chunk, c)
    return c


def lit(value) -> str:
    """A SQL string literal."""
    return "'" + str(value).replace("'", "''") + "'"


def ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def check(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(f"guard failed: {msg}")


def fetch(work: Path, upstream: dict, fresh: bool = False) -> dict[str, Path]:
    """The pinned GeoPackages, one per layer, CRC-checked against the ZIP."""
    z = upstream["zip"]
    out = {}
    for cid in gmseus.COLLECTION_IDS:
        m = upstream["members"][cid]
        dest = work / "src" / str(upstream["record_id"]) / Path(m["name"]).name
        if (dest.exists() and not fresh and dest.stat().st_size == m["usize"]
                and crc32(dest) == m["crc"]):
            out[cid] = dest
            continue
        print(f"fetch {m['name']} from {z['url']} ({m['csize']:,} bytes compressed)", flush=True)
        listing = remote_zip.members(z["url"], z["size"])
        info = listing.get(m["name"])
        check(info is not None and info["crc"] == m["crc"],
              f"{m['name']} is not in the ZIP as tools/upstream.json records it")
        remote_zip.extract(z["url"], z["size"], info, dest)
        out[cid] = dest
    return out


def gpkg_table(src: Path) -> dict:
    """The one feature table of a GeoPackage: name, geometry column, srs,
    last_change and row count."""
    con = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "SELECT c.table_name, c.last_change, c.srs_id, g.column_name, s.organization, "
            "s.organization_coordsys_id FROM gpkg_contents c JOIN gpkg_geometry_columns g "
            "USING (table_name) JOIN gpkg_spatial_ref_sys s ON s.srs_id = c.srs_id").fetchall()
        check(len(rows) == 1, f"{src.name}: {len(rows)} feature tables, expected one")
        name, last_change, _srs, gcol, org, code = rows[0]
        check(f"{org}:{code}" == SRC_CRS, f"{src.name}: CRS {org}:{code}, expected {SRC_CRS}")
        n = con.execute(f"SELECT count(*) FROM {ident(name)}").fetchone()[0]
        return {"table": name, "last_change": last_change, "geometry_column": gcol, "rows": n}
    finally:
        con.close()


def connect(memory: str, threads: int):
    import duckdb
    con = duckdb.connect()
    con.execute(f"SET memory_limit={lit(memory)}")
    con.execute(f"SET threads={int(threads)}")
    con.execute("SET preserve_insertion_order = false")
    con.execute("INSTALL spatial; LOAD spatial")
    con.execute("SET geometry_always_xy = true")
    return con


def table_hash(con, path: Path) -> str:
    """Order-independent hash of a built Parquet file's rows, geometry
    normalized (automated-catalog-updates skill). tools/sync.py compares it."""
    inner = (f"SELECT * EXCLUDE (bbox) REPLACE (ST_AsWKB(ST_Normalize(geometry)) AS geometry) "
             f"FROM read_parquet({lit(path)})")
    return con.execute(f"SELECT sum(hash(t)::HUGEINT)::VARCHAR || ':' || count(*) "
                       f"FROM ({inner}) t").fetchone()[0]


GTYPE = {"POINT": "Point", "LINESTRING": "LineString", "POLYGON": "Polygon",
         "MULTIPOINT": "MultiPoint", "MULTILINESTRING": "MultiLineString",
         "MULTIPOLYGON": "MultiPolygon"}


def write_geoparquet(con, dest: Path, rows: int, key: str) -> tuple[list[float], list[str]]:
    """Write table `layer` as GeoParquet 1.1, Hilbert order, bbox covering."""
    ext = con.execute("""SELECT min(ST_XMin(geometry)), min(ST_YMin(geometry)),
                                max(ST_XMax(geometry)), max(ST_YMax(geometry)) FROM layer""").fetchone()
    types = [t for (t,) in con.execute(
        "SELECT DISTINCT ST_GeometryType(geometry)::VARCHAR FROM layer").fetchall()]
    gtypes = sorted(GTYPE[t] for t in types)
    geo = {"version": "1.1.0", "primary_column": "geometry",
           "columns": {"geometry": {
               "encoding": "WKB", "geometry_types": gtypes,
               "bbox": [float(v) for v in ext],
               "covering": {"bbox": {k: ["bbox", k] for k in ("xmin", "ymin", "xmax", "ymax")}}}}}
    # No "crs" key: GeoParquet's default, OGC:CRS84, which the build
    # reprojected to.
    group = max(2048, min(100_000, rows // 8 or 2048))
    con.execute(f"""
        COPY (
          SELECT * EXCLUDE (geometry), ST_AsWKB(geometry) AS geometry,
                 struct_pack(xmin := ST_XMin(geometry), ymin := ST_YMin(geometry),
                             xmax := ST_XMax(geometry), ymax := ST_YMax(geometry)) AS bbox
          FROM layer
          ORDER BY ST_Hilbert(geometry, ST_Extent(ST_MakeEnvelope(-180, -90, 180, 90))), {ident(key)}
        ) TO {lit(dest)} (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE {group},
                          GEOPARQUET_VERSION 'NONE', KV_METADATA {{geo: {lit(json.dumps(geo))}}})""")
    return [round(float(v), 6) for v in ext], gtypes


def tippecanoe_args(cid: str) -> list[str]:
    """Arrays: 18.5k polygons, every one at every zoom. Panel-rows: 3.4
    million small polygons; at low zooms tippecanoe drops the densest to keep
    tiles small, and at zoom 14 (deeper where it must extend) every
    panel-row is present. Clients overzoom past the maximum zoom."""
    if cid == "arrays":
        # -r1: keep every centroid at every zoom (the default drop rate thins
        # points below the base zoom).
        return ["-Z0", "-z14", "-r1", "--no-feature-limit", "--no-tile-size-limit"]
    return ["-Z0", "-z14", "--drop-densest-as-needed", "--extend-zooms-if-still-dropping",
            "--maximum-tile-bytes=1500000"]


# The PMTiles header's centre: tippecanoe puts it at the densest tile at the
# maximum zoom (14 here); a viewer opening the archive should see the
# conterminous US. Same approach as portolan-mirrors/grip4.
TILE_CENTER = (-98.5, 39.0, 3)


def set_center(path: Path, lon: float, lat: float, zoom: int) -> None:
    """Rewrite the centre zoom and position of a PMTiles v3 header in place."""
    import struct

    with path.open("r+b") as f:
        h = bytearray(f.read(127))
        check(h[:7] == b"PMTiles" and h[7] == 3, f"{path} is not a PMTiles v3 archive")
        h[118] = zoom
        h[119:123] = struct.pack("<i", round(lon * 1e7))
        h[123:127] = struct.pack("<i", round(lat * 1e7))
        f.seek(0)
        f.write(h)


def tile(con, src: Path, dest: Path, cid: str, threads: int) -> tuple[list[str], list[str]]:
    cols = gmseus.TILE_COLUMNS[cid]
    tmp = dest.parent / ".tiles"
    tmp.mkdir(exist_ok=True)
    fgb = tmp / f"{cid}.fgb"
    con.execute(f"""
        COPY (SELECT {', '.join(ident(c) for c in cols)}, geometry
              FROM read_parquet({lit(src)}))
        TO {lit(fgb)} (FORMAT gdal, DRIVER 'FlatGeobuf', SRS 'EPSG:4326')""")
    inputs = ["-L", json.dumps({"file": str(fgb), "layer": cid})]
    layers = [cid]
    if cid == "arrays":
        pts = tmp / "arrays-centroids.fgb"
        con.execute(f"""
            COPY (SELECT {', '.join(ident(c) for c in cols)},
                         ST_Point(longitude, latitude) AS geometry
                  FROM read_parquet({lit(src)}))
            TO {lit(pts)} (FORMAT gdal, DRIVER 'FlatGeobuf', SRS 'EPSG:4326')""")
        # The styles draw the points only below zoom 10; by then the polygons
        # are visible. 18.5k points cost little at every zoom.
        inputs += ["-L", json.dumps({"file": str(pts), "layer": "arrays-centroids"})]
        layers.append("arrays-centroids")
    try:
        args = ["tippecanoe", "-o", str(dest), "--force", "-q", *tippecanoe_args(cid), *inputs]
        subprocess.run(args, check=True,
                       env={**os.environ, "TIPPECANOE_MAX_THREADS": str(threads)})
        set_center(dest, *TILE_CENTER)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return cols, layers


def distribution(con, col: str, table: str = "layer", limit: int | None = None) -> list[list]:
    q = (f"SELECT {ident(col)}, count(*) FROM {table} GROUP BY 1 ORDER BY 2 DESC, 1 NULLS LAST"
         + (f" LIMIT {limit}" if limit else ""))
    return [[v, n] for v, n in con.execute(q).fetchall()]


def missing_counts(con) -> dict[str, dict]:
    """Per column: rows that are null, and rows holding the -9999 code."""
    cols = [(c, t) for c, t, *_ in con.execute("DESCRIBE layer").fetchall() if c != "geometry"]
    parts = []
    for c, t in cols:
        q = ident(c)
        miss = (f"count(*) FILTER (WHERE {q} = {gmseus.MISSING})"
                if t in ("BIGINT", "INTEGER", "DOUBLE") else
                f"count(*) FILTER (WHERE {q} IN ('-9999', '-9999.0'))")
        parts += [f"count(*) FILTER (WHERE {q} IS NULL)", miss]
    row = con.execute(f"SELECT {', '.join(parts)} FROM layer").fetchone()
    return {c: {"null": row[2 * i], "code": row[2 * i + 1]} for i, (c, _t) in enumerate(cols)}


NUMERIC = {"arrays": ["capMWDC", "capMWAC", "totArea", "numRow", "instYr", "tilt", "GCR1",
                      "avgAzimuth", "effInit"],
           "panels": ["rowArea", "rowWidth", "rowLength", "rowAzimuth", "rowSpace"]}


def numeric(con, col: str) -> dict:
    """Range and quantiles of the real values (not null, not -9999)."""
    q = ident(col)
    lo, hi, qs, n = con.execute(
        f"SELECT min({q}), max({q}), quantile_cont({q}, [0.1, 0.5, 0.9]), count({q}) "
        f"FROM layer WHERE {q} IS NOT NULL AND {q} <> {gmseus.MISSING}").fetchone()
    return {"min": lo, "max": hi, "quantiles": qs, "count": n}


def build_one(con, src: Path, cid: str, info: dict, out: Path, threads: int) -> dict:
    spec = gmseus.LAYERS[cid]
    key = spec["key"]
    g = ident(info["geometry_column"])
    # ST_Read can return a feature twice when the GeoPackage's fids have
    # gaps (portolan-mirrors/ogim): read with the fid, prove that rows sharing
    # a fid are identical, keep one of each, and check the count against
    # SQLite's below.
    con.execute(f"CREATE OR REPLACE TABLE raw AS SELECT * FROM ST_Read({lit(src)}, "
                f"layer={lit(info['table'])})")
    n_read, n_fid = con.execute("SELECT count(*), count(DISTINCT fid) FROM raw").fetchone()
    if n_read != n_fid:
        n_rows = con.execute(f"SELECT count(*) FROM (SELECT DISTINCT * EXCLUDE ({g}), "
                             f"ST_AsWKB({g}) FROM raw)").fetchone()[0]
        check(n_rows == n_fid, f"{cid}: the reader returned {n_read} rows for {n_fid} fids, and "
                               f"rows sharing a fid differ ({n_rows} distinct rows)")
    con.execute(f"CREATE OR REPLACE TABLE layer AS SELECT * EXCLUDE ({g}, fid), "
                f"ST_Transform({g}::GEOMETRY, {lit(SRC_CRS)}, 'OGC:CRS84') AS geometry "
                "FROM (SELECT DISTINCT ON (fid) * FROM raw ORDER BY fid)")
    # The source area, in the published CRS (equal-area), before reprojecting:
    # the README's totArea is measured there.
    # One row per fid, like `layer`.
    src_area = con.execute(
        f"SELECT sum(ST_Area({g})) FROM (SELECT DISTINCT ON (fid) * FROM raw)").fetchone()[0]
    # Validity of the published (reprojected) geometry: reprojection can
    # make a borderline outline invalid, and readers see this one.
    invalid = con.execute(
        "SELECT count(*) FILTER (WHERE NOT ST_IsValid(geometry)) FROM layer").fetchone()[0]
    con.execute("DROP TABLE raw")
    cols = con.execute("DESCRIBE layer").fetchall()
    names = [r[0] for r in cols]
    unknown = [c for c in names if c not in gmseus.COLUMNS[cid] and c != "geometry"]
    check(not unknown, f"{cid}: columns {unknown} have no description in tools/gmseus.py")
    gone = [c for c in gmseus.COLUMNS[cid] if c not in names]
    check(not gone, f"{cid}: documented columns {gone} are not in the GeoPackage")
    n, empty, ids, nulls = con.execute(
        f"SELECT count(*), count(*) FILTER (WHERE geometry IS NULL OR ST_IsEmpty(geometry)), "
        f"count(DISTINCT {ident(key)}), count(*) FILTER (WHERE {ident(key)} IS NULL) "
        "FROM layer").fetchone()
    check(n == info["rows"], f"{cid}: {n} rows read, the GeoPackage table has {info['rows']}")
    check(nulls == 0 and ids == n, f"{cid}: {key} is null in {nulls} rows or repeats "
                                   f"({ids} distinct in {n} rows)")
    d = out / cid
    d.mkdir(parents=True, exist_ok=True)
    pq = d / f"{cid}.parquet"
    bbox, gtypes = write_geoparquet(con, pq, n, key)
    check(set(gtypes) <= set(spec["geometry_types"]),
          f"{cid}: geometry types {gtypes}, expected within {spec['geometry_types']}")
    report: dict = {
        "table": info["table"],
        "member": info["member"],
        "rows": n,
        "reader_duplicates": n_read - n_fid,
        "empty_geometries": empty,
        "invalid_geometries": invalid,
        "bbox": bbox,
        "geometry_types": gtypes,
        "row_hash": table_hash(con, pq),
        "columns": [[r[0], r[1]] for r in con.execute(
            f"DESCRIBE SELECT * FROM read_parquet({lit(pq)})").fetchall()],
        "gpkg_last_change": info["last_change"],
        "source_area_m2": round(src_area),
        "distributions": {c: distribution(con, c, limit=60) for c in spec["profile"]},
        "missing": missing_counts(con),
        "numeric": {c: numeric(con, c) for c in NUMERIC[cid]},
    }
    if cid == "arrays":
        report["totals"] = dict(zip(
            ("totArea_m2", "capMWDC", "capMWAC", "numRow", "with_rows"),
            con.execute("SELECT sum(totArea), round(sum(capMWDC), 3), "
                        "round(sum(capMWAC) FILTER (WHERE capMWAC >= 0), 3), sum(numRow), "
                        "count(*) FILTER (WHERE numRow > 0) FROM layer").fetchone()))
        report["by_state"] = [list(r) for r in con.execute(
            "SELECT STATEFP, count(*), sum(totArea), round(sum(capMWDC), 1) FROM layer "
            "GROUP BY 1 ORDER BY 3 DESC").fetchall()]
        unknown_states = sorted({s for s, *_ in report["by_state"]} - set(gmseus.STATE_FIPS))
        check(not unknown_states, f"arrays: STATEFP values {unknown_states} are not in "
                                  "tools/gmseus.py STATE_FIPS")
        report["years"] = list(con.execute(
            "SELECT min(instYr) FILTER (WHERE instYr > 0), max(instYr) FROM layer").fetchone())
        report["latlon_offset_max_deg"] = con.execute(
            "SELECT max(ST_Distance(ST_Point(longitude, latitude), ST_Centroid(geometry))) "
            "FROM layer").fetchone()[0]
        report["storage_yes_with_mw"] = con.execute(
            "SELECT count(*) FILTER (WHERE storage = 'Yes'), "
            "count(*) FILTER (WHERE storage = 'Yes' AND storMW >= 0) FROM layer").fetchone()
    else:
        report["totals"] = dict(zip(
            ("rowArea_m2", "arrays", "azimuth_360_plus"),
            con.execute("SELECT round(sum(rowArea)), count(DISTINCT arrayID), "
                        "count(*) FILTER (WHERE rowAzimuth >= 360) FROM layer").fetchone()))
    for sid in spec["styles"]:
        if sid in gmseus.STEPS:
            st = gmseus.STEPS[sid]
            cases = " ".join(f"WHEN v < {b} THEN {i}" for i, b in enumerate(st["breaks"]))
            rows = dict(con.execute(
                f"SELECT CASE WHEN {st['missing']} THEN -1 {cases} ELSE {len(st['breaks'])} END "
                f"AS k, count(*) FROM (SELECT *, {st['sql']} AS v FROM layer) GROUP BY 1").fetchall())
            counts = {"missing": rows.get(-1, 0),
                      "classes": [rows.get(i, 0) for i in range(len(st["breaks"]) + 1)]}
            check(all(counts["classes"]), f"{cid}: style {sid} has an empty class: {counts}; "
                                          "change its breaks in tools/gmseus.py STEPS")
            report.setdefault("step_counts", {})[sid] = counts
        else:
            col = gmseus.MATCHES[sid]["column"]
            dist = distribution(con, col)
            report.setdefault("match", {})[col] = dist
            missing = sorted(str(v) for v, _n in dist
                             if v is not None and gmseus.colour_for(col, v, cid) is None)
            check(not missing, f"{cid}: {col} values {missing} have no colour in "
                               "tools/gmseus.py PALETTES")
    gpio = subprocess.run(["gpio", "check", "all", str(pq)], capture_output=True, text=True)
    if gpio.returncode != 0:
        print(gpio.stdout, gpio.stderr, sep="\n", file=sys.stderr)
        raise SystemExit(f"guard failed: {cid}: gpio check all failed on the GeoParquet")
    report["tile_columns"], report["tile_layers"] = tile(con, pq, d / f"{cid}.pmtiles", cid,
                                                         threads)
    report["tippecanoe"] = tippecanoe_args(cid)
    con.execute("DROP TABLE layer")
    return report


def link_panels(con, staging: Path, report: dict) -> None:
    """Panel-rows whose arrayID is not an array, and the installation years
    of the arrays that have panel-rows (the panels' temporal extent)."""
    a = lit(staging / "arrays" / "arrays.parquet")
    p = lit(staging / "panels" / "panels.parquet")
    orphans, orphan_arrays, no_id = con.execute(
        f"SELECT count(*) FILTER (WHERE p.arrayID IS NOT NULL AND a.arrayID IS NULL), "
        f"count(DISTINCT p.arrayID) FILTER (WHERE a.arrayID IS NULL), "
        f"count(*) FILTER (WHERE p.arrayID IS NULL) "
        f"FROM read_parquet({p}) p LEFT JOIN (SELECT arrayID FROM read_parquet({a})) a "
        f"ON a.arrayID = p.arrayID").fetchone()
    y0, y1 = con.execute(
        f"SELECT min(instYr) FILTER (WHERE instYr > 0), max(instYr) FROM read_parquet({a}) "
        f"WHERE arrayID IN (SELECT DISTINCT arrayID FROM read_parquet({p}))").fetchone()
    report["collections"]["panels"].update(
        {"orphan_rows": orphans, "orphan_array_ids": orphan_arrays, "null_array_id": no_id,
         "years": [y0, y1]})


@contextlib.contextmanager
def locked(work: Path):
    """One build at a time, for its whole run. tools/upload_data.py holds the
    same lock shared, so it never reads a tree being promoted."""
    work.mkdir(parents=True, exist_ok=True)
    with (work / LOCK).open("a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def run(work: Path, upstream: dict, fresh: bool = False, report_path: Path = REPORT,
        memory: str = "24GB", threads: int = 16, drop_source: bool = False) -> dict:
    """Fetch and build every layer of the version `upstream` records, then
    promote them and write the report. The caller holds locked(work)."""
    srcs = fetch(work, upstream, fresh)
    publish = work / "publish"
    con = connect(memory, threads)
    staging = Path(tempfile.mkdtemp(prefix=".build-", dir=work))
    report: dict = {"record_id": upstream["record_id"], "version": upstream["version"],
                    "zip": {"key": upstream["zip"]["key"], "md5": upstream["zip"]["md5"]},
                    "sources": {}, "collections": {}}
    try:
        for cid in gmseus.COLLECTION_IDS:
            info = gpkg_table(srcs[cid])
            info["member"] = upstream["members"][cid]["name"]
            m = upstream["members"][cid]
            report["sources"][cid] = {"member": m["name"], "size": m["usize"],
                                      "crc32": f"{m['crc']:08x}"}
            print(f"== {cid} from {info['member']} ({info['rows']:,} rows)", flush=True)
            t0 = time.time()
            report["collections"][cid] = build_one(con, srcs[cid], cid, info, staging, threads)
            print(f"   ok {cid} in {time.time() - t0:.0f} s", flush=True)
        link_panels(con, staging, report)
        con.close()
        if drop_source:
            for s in srcs.values():
                s.unlink()
        fd, tmp_name = tempfile.mkstemp(prefix=".build_report-", suffix=".json",
                                        dir=report_path.parent)
        tmp_report = Path(tmp_name)
        try:
            with open(fd, "w") as fh:
                fh.write(json.dumps(report, indent=1, sort_keys=True, default=str) + "\n")
            publish.mkdir(parents=True, exist_ok=True)
            (publish / INCOMPLETE).write_text("promotion in progress\n")
            for cid in gmseus.COLLECTION_IDS:
                for f in sorted((staging / cid).rglob("*")):
                    if f.is_file():
                        dest = publish / cid / f.relative_to(staging / cid)
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        f.replace(dest)
            tmp_report.replace(report_path)
            (publish / INCOMPLETE).unlink()
        finally:
            tmp_report.unlink(missing_ok=True)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", type=Path, required=True, help="work dir (holds src/ and publish/)")
    ap.add_argument("--fresh", action="store_true", help="fetch the GeoPackages again")
    ap.add_argument("--memory", default="24GB", help="DuckDB memory limit")
    ap.add_argument("--threads", type=int, default=16)
    args = ap.parse_args()
    upstream = json.loads(UPSTREAM.read_text())
    work = args.work.resolve()
    with locked(work):
        run(work, upstream, args.fresh, memory=args.memory, threads=args.threads)
    print(f"wrote {REPORT}")


if __name__ == "__main__":
    main()
