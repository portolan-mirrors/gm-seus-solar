#!/usr/bin/env python3
"""Unit gates for the conversion facts and the ranged download. No network,
no data files.

1. tools/gmseus.py is consistent: every layer names known styles and a
   default among them; every classed style has ascending breaks, one colour
   and one label per class; every match style has a palette; an unknown
   category value has no colour of its own unless the palette has `_other`.
2. tools/remote_zip.py, against an in-memory ZIP served through a fake
   urlopen that honours Range headers: members() lists every member with its
   sizes and CRC-32; extract() inflates one member byte for byte, sends the
   generic User-Agent, waits on 429 as Retry-After says, and refuses (and
   removes) a member whose CRC-32 differs; a 404 is not retried; a server
   that ignores Range is refused.
3. build_data.gpkg_table() reads the one feature table and refuses another CRS.

    python3 tests/test_build.py
"""
from __future__ import annotations

import contextlib
import io
import re
import sqlite3
import sys
import tempfile
import urllib.error
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import gmseus  # noqa: E402
import remote_zip  # noqa: E402

failures: list[str] = []


def expect(cond: bool, msg: str) -> None:
    if not cond:
        failures.append(msg)
        print(f"FAIL  {msg}", file=sys.stderr)


# 1. facts
expect(list(gmseus.LAYERS) == gmseus.COLLECTION_IDS, "COLLECTION_IDS is not the layers")
for cid, spec in gmseus.LAYERS.items():
    for sid in spec["styles"]:
        expect(sid in gmseus.STEPS or sid in gmseus.MATCHES, f"{cid}: unknown style {sid}")
    expect(spec["default"] in spec["styles"], f"{cid}: default {spec['default']} not a style")
    expect(spec["key"] in gmseus.COLUMNS[cid], f"{cid}: key {spec['key']} has no description")
    for c in gmseus.TILE_COLUMNS[cid]:
        expect(c in gmseus.COLUMNS[cid], f"{cid}: tile column {c} is not a known column")
    expect(spec["member"].startswith("GMSEUS/GPKG/") and spec["member"].endswith(".gpkg"),
           f"{cid}: member pattern {spec['member']}")
for sid, st in gmseus.STEPS.items():
    b = st["breaks"]
    expect(b == sorted(b) and len(set(b)) == len(b), f"{sid}: breaks not ascending")
    expect(len(st["colours"]) == len(b) + 1 == len(st["labels"]),
           f"{sid}: {len(st['colours'])} colours, {len(st['labels'])} labels, {len(b)} breaks")
    expect(st["expr"][1] == ["get", st["column"]] and st["sql"] == st["column"],
           f"{sid}: the MapLibre expression and the SQL read different columns")
for sid, m in gmseus.MATCHES.items():
    expect(any(k == m["column"] or k.startswith(m["column"] + "@") for k in gmseus.PALETTES),
           f"{sid}: no palette for {m['column']}")
expect(gmseus.colour_for("mount", "not_a_mount") is None,
       "an unknown mount value must have no colour (the build guard depends on it)")
expect(gmseus.colour_for("pnlSource", "NEW_SOURCE") == gmseus.GREY,
       "pnlSource falls back to grey through _other")
for cid, f in gmseus.THUMB_FRAMES.items():
    w, s, e, n = f["bbox"]
    expect(cid in gmseus.LAYERS and w < e and s < n, f"thumbnail frame {cid}: {f}")

import build_data  # noqa: E402

expect(build_data.tippecanoe_args("arrays")[:2] == ["-Z0", "-z14"]
       and "-r1" in build_data.tippecanoe_args("arrays"),
       "arrays tiles must start at z0 and keep every centroid (-r1)")
expect(build_data.tippecanoe_args("panels")[:2] == ["-Z0", "-z14"], "panels tiles must start at z0")

# 2. remote_zip against an in-memory archive
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
    z.writestr("GMSEUS/", b"")
    z.writestr("GMSEUS/GPKG/a.gpkg", b"arrays" * 5000)
    z.writestr("GMSEUS/GPKG/b.gpkg", bytes(range(256)) * 300)
blob = buf.getvalue()
URL = "https://zenodo.example/GMSEUS.zip"


class Resp(io.BytesIO):
    def __init__(self, data: bytes, status: int):
        super().__init__(data)
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


calls: list[dict] = []
sleeps: list[float] = []
script: list = []
corrupt = [False]
ignore_range = [False]


def fake_urlopen(req, timeout=None):
    h = dict(req.header_items())
    calls.append(h)
    if script:
        step = script.pop(0)
        if isinstance(step, Exception):
            raise step
    if ignore_range[0]:
        return Resp(blob, 200)
    m = re.fullmatch(r"bytes=(\d+)-(\d*)", h["Range"])
    a, b = int(m.group(1)), int(m.group(2) or len(blob) - 1)
    data = blob[a:b + 1]
    if corrupt[0] and len(data) > 40:
        data = data[:35] + bytes([data[35] ^ 1]) + data[36:]
    return Resp(data, 206)


saved = remote_zip.urllib.request.urlopen, remote_zip.time.sleep
remote_zip.urllib.request.urlopen = fake_urlopen
remote_zip.time.sleep = sleeps.append
quiet = contextlib.redirect_stdout(io.StringIO())
try:
    with tempfile.TemporaryDirectory() as t, quiet:
        tmp = Path(t)
        ms = remote_zip.members(URL, len(blob))
        expect(set(ms) == {"GMSEUS/", "GMSEUS/GPKG/a.gpkg", "GMSEUS/GPKG/b.gpkg"},
               f"members listed {sorted(ms)}")
        expect(ms["GMSEUS/GPKG/a.gpkg"]["usize"] == 30000, f"usize {ms['GMSEUS/GPKG/a.gpkg']}")
        # A 429 with Retry-After first, then the member.
        sleeps.clear()
        calls.clear()
        script[:] = [urllib.error.HTTPError(URL, 429, "Too Many", {"Retry-After": "7"}, None)]
        remote_zip.extract(URL, len(blob), ms["GMSEUS/GPKG/b.gpkg"], tmp / "b.gpkg")
        expect((tmp / "b.gpkg").read_bytes() == bytes(range(256)) * 300,
               "extract did not reproduce the member")
        expect(7 in sleeps, f"extract waited {sleeps}, expected Retry-After 7")
        expect(all(c.get("User-agent") == remote_zip.USER_AGENT for c in calls),
               f"request headers {calls}")
        # A corrupted body fails the CRC check and leaves nothing behind.
        corrupt[0] = True
        try:
            remote_zip.extract(URL, len(blob), ms["GMSEUS/GPKG/a.gpkg"], tmp / "a.gpkg")
            expect(False, "extract accepted a member with the wrong CRC-32")
        except (SystemExit, Exception):
            pass
        corrupt[0] = False
        expect(not (tmp / "a.gpkg").exists() and not (tmp / "a.gpkg.part").exists(),
               "a bad member must leave nothing behind")
        # A 404 is not retried.
        calls.clear()
        script[:] = [urllib.error.HTTPError(URL, 404, "Not Found", {}, None)]
        try:
            remote_zip.members(URL, len(blob))
            expect(False, "a 404 was swallowed")
        except urllib.error.HTTPError:
            expect(len(calls) == 1, f"a 404 was retried: {len(calls)} calls")
        # A server that ignores Range (200 with the whole file) is refused.
        ignore_range[0] = True
        try:
            remote_zip.members(URL, len(blob))
            expect(False, "a 200 answer to a Range request was accepted")
        except SystemExit:
            pass
        ignore_range[0] = False
finally:
    remote_zip.urllib.request.urlopen, remote_zip.time.sleep = saved

# 3. gpkg_table on minimal GeoPackage catalogues.
with tempfile.TemporaryDirectory() as t:
    for srs, ok in ((6350, True), (4326, False)):
        g = Path(t) / f"t{srs}.gpkg"
        db = sqlite3.connect(g)
        db.executescript(f"""
            CREATE TABLE gpkg_contents (table_name TEXT, data_type TEXT, identifier TEXT,
                description TEXT, last_change TEXT, min_x, min_y, max_x, max_y, srs_id INTEGER);
            CREATE TABLE gpkg_geometry_columns (table_name TEXT, column_name TEXT,
                geometry_type_name TEXT, srs_id INTEGER, z, m);
            CREATE TABLE gpkg_spatial_ref_sys (srs_name TEXT, srs_id INTEGER, organization TEXT,
                organization_coordsys_id INTEGER, definition TEXT, description TEXT);
            INSERT INTO gpkg_spatial_ref_sys VALUES ('x', {srs}, 'EPSG', {srs}, '', '');
            CREATE TABLE Arrays (fid INTEGER PRIMARY KEY, geom BLOB);
            INSERT INTO Arrays (geom) VALUES (NULL), (NULL);
            INSERT INTO gpkg_contents VALUES ('Arrays', 'features', 'x', '',
                '2026-07-20T00:00:00Z', 0, 0, 1, 1, {srs});
            INSERT INTO gpkg_geometry_columns VALUES ('Arrays', 'geom', 'GEOMETRY', {srs}, 0, 0);
        """)
        db.commit()
        db.close()
        try:
            info = build_data.gpkg_table(g)
            expect(ok and info["rows"] == 2 and info["geometry_column"] == "geom",
                   f"gpkg_table read {info} for EPSG:{srs}")
        except SystemExit:
            expect(not ok, f"gpkg_table refused EPSG:{srs}")

# set_center rewrites only the centre fields of a PMTiles v3 header.
with tempfile.TemporaryDirectory() as t:
    import struct
    head = bytearray(b"PMTiles\x03" + bytes(range(8, 127)))
    tail = bytes(range(200)) * 3
    pm = Path(t) / "x.pmtiles"
    pm.write_bytes(bytes(head) + tail)
    build_data.set_center(pm, -98.5, 39.0, 3)
    out = pm.read_bytes()
    lon, lat = (struct.unpack("<i", out[i:i + 4])[0] / 1e7 for i in (119, 123))
    expect(out[118] == 3 and lon == -98.5 and lat == 39.0,
           f"set_center wrote zoom {out[118]}, lon {lon}, lat {lat}")
    expect(out[:118] == head[:118] and out[127:] == tail and len(out) == len(head) + len(tail),
           "set_center changed bytes outside the centre fields")
    bad = Path(t) / "y.pmtiles"
    bad.write_bytes(b"NotPMTiles" + bytes(200))
    before = bad.read_bytes()
    try:
        with quiet:
            build_data.set_center(bad, 0, 0, 1)
        expect(False, "set_center accepted a file without the PMTiles v3 magic")
    except SystemExit:
        expect(bad.read_bytes() == before, "set_center modified a refused file")

if failures:
    raise SystemExit(1)
print("build gates passed")
