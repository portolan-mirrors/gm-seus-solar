#!/usr/bin/env python3
"""Offline checks of the sync's change detection (tools/sync.py).

No network: a Zenodo record and a ZIP listing are faked from the shapes the
API and tools/remote_zip.py return.

1. describe() picks GMSEUS.zip, strips the md5: prefix and builds the
   download URL for that record; find_members() matches exactly one
   GeoPackage per layer, whatever version the file names carry.
2. compare() sees nothing for the recorded version, a new version for a new
   record id or a new MD5, and flags a licence change, a missing ZIP and a
   foreign concept record (each stops the run with exit 2).
3. tools/upstream.json is in the shape the probe writes, names the concept
   record of tools/gmseus.py, and pins the ZIP and both members.
4. Every archive entry in tools/archives.json has a create-only target under
   its collection's versions/ folder.
5. rebuild() and sync_once(), against a temporary tree with the build, the
   probe, the ZIP listing and the generator subprocesses stubbed: a changed
   collection archives its GeoParquet and PMTiles; a version with the same
   rows records it as seen, and the next probe finds nothing new; a ZIP
   without the two GeoPackages stops with exit 2; a failure part-way
   restores every generated file.

    python3 tests/test_sync.py
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import gmseus  # noqa: E402
import sync  # noqa: E402

failures: list[str] = []


def fail(msg: str) -> None:
    failures.append(msg)
    print(f"FAIL  {msg}")


def record(rid: int, md5: str, lic: str = gmseus.LICENSE_ZENODO, zip_key="GMSEUS.zip",
           concept=gmseus.CONCEPT_ID):
    files = [{"key": zip_key, "size": 10, "checksum": f"md5:{md5}"},
             {"key": "README.txt", "size": 1, "checksum": "md5:00"}]
    return {"id": rid, "conceptrecid": concept, "doi": f"10.5281/zenodo.{rid}",
            "metadata": {"version": f"v{rid}", "title": "GM-SEUS", "publication_date": "2026-07-19",
                         "license": {"id": lic}},
            "files": files}


MEMBERS = {"arrays": {"name": "GMSEUS/GPKG/GMSEUS_Arrays_Final_2025_v2_1.gpkg", "usize": 1,
                      "csize": 1, "crc": 1},
           "panels": {"name": "GMSEUS/GPKG/GMSEUS_Panels_Final_2025_v2_0.gpkg", "usize": 1,
                      "csize": 1, "crc": 2}}
names = ["GMSEUS/", "GMSEUS/GPKG/GMSEUS_Arrays_Final_2025_v2_1.gpkg",
         "GMSEUS/GPKG/GMSEUS_NAIP_Arrays_2025_v2_0.gpkg",
         "GMSEUS/GPKG/GMSEUS_Panels_Final_2025_v2_0.gpkg",
         "GMSEUS/SHP/GMSEUS_Panels_Final_2025_v2_0.shp"]
got = sync.find_members(names)
if got != {"arrays": names[1], "panels": names[3]}:
    fail(f"find_members picked {got}")
if sync.find_members(names + ["GMSEUS/GPKG/GMSEUS_Panels_Final_2026_v3_0.gpkg"])["panels"]:
    fail("find_members must refuse two panel-rows GeoPackages")
if sync.find_members(names[:2])["panels"]:
    fail("find_members must refuse a ZIP with no panel-rows GeoPackage")

old = {**sync.describe(record(1, "aa")), "members": MEMBERS}
if (old["zip"] or {}).get("md5") != "aa":
    fail(f"describe picked {old['zip']}")
if old["zip"]["url"] != f"{gmseus.ZENODO_API}/1/files/GMSEUS.zip/content":
    fail(f"describe built {old['zip']['url']}")

same = sync.compare(old, sync.describe(record(1, "aa")))
if any(same.values()):
    fail(f"the recorded version compares as changed: {same}")
newer = sync.compare(old, sync.describe(record(2, "bb")))
if not (newer["record"] and newer["file"]):
    fail(f"a new version is not seen: {newer}")
lic = sync.compare(old, sync.describe(record(1, "aa", lic="cc-by-nc-4.0")))
if not lic["license"]:
    fail("a licence change is not seen")
nozip = sync.compare(old, sync.describe(record(2, "bb", zip_key="GMSEUS_v3.zip")))
if not nozip["layout"]:
    fail("a record without GMSEUS.zip is not seen")
foreign = sync.compare(old, sync.describe(record(3, "cc", concept="999")))
if not foreign["concept"]:
    fail("a record of another concept is not seen")

up = json.loads((ROOT / "tools" / "upstream.json").read_text())
for key in ("concept_id", "record_id", "doi", "version", "published", "license", "files",
            "zip", "members", "checked", "synced", "data_synced"):
    if key not in up:
        fail(f"tools/upstream.json has no {key}")
if up.get("concept_id") != gmseus.CONCEPT_ID:
    fail(f"tools/upstream.json concept {up.get('concept_id')} is not {gmseus.CONCEPT_ID}")
if up.get("license") != gmseus.LICENSE_ZENODO:
    fail(f"tools/upstream.json licence {up.get('license')}")
z = up.get("zip") or {}
if z.get("key") != gmseus.ZIP_KEY or len(str(z.get("md5", ""))) != 32:
    fail(f"tools/upstream.json pins {z}")
if sorted((up.get("members") or {})) != sorted(gmseus.COLLECTION_IDS):
    fail(f"tools/upstream.json members {up.get('members')}")

arch = ROOT / "tools" / "archives.json"
for e in (json.loads(arch.read_text()).get("entries", []) if arch.exists() else []):
    if not e["to"].startswith(f"{e['collection']}/versions/{e['label']}/"):
        fail(f"archive entry {e['to']} is not under {e['collection']}/versions/")

# 5. rebuild() and sync_once() on a temporary tree.
def coll_json(cid: str) -> dict:
    assets = {"data": {"href": f"./{cid}.parquet", "file:size": 1, "file:checksum": "1220aa"},
              "pmtiles": {"href": f"./{cid}.pmtiles", "file:size": 2, "file:checksum": "1220bb"}}
    return {"id": cid, "assets": assets}


def report(changed: str | None) -> dict:
    return {"record_id": 2, "zip": {"md5": "bb"}, "collections": {
        c: {"row_hash": "new" if c == changed else "same"} for c in gmseus.COLLECTION_IDS}}


old_up = {**old, "checked": "t0", "synced": "t0", "data_synced": "2026-01-01T00:00:00Z"}
new_rec = sync.describe(record(2, "bb"))
saved = (sync.UPSTREAM, sync.REPORT, sync.CATALOG, sync.ARCHIVES, sync.probe,
         sync.list_members, sync.build_data.run, sync.subprocess.run)
quiet = contextlib.redirect_stdout(io.StringIO())


def tree(tmp: Path) -> None:
    if tmp.exists():
        shutil.rmtree(tmp)
    (tmp / "catalog").mkdir(parents=True)
    for cid in gmseus.COLLECTION_IDS:
        d = tmp / "catalog" / cid
        d.mkdir()
        (d / "collection.json").write_text(json.dumps(coll_json(cid)))
        (d / "README.md").write_text("old")
        (d / "AGENTS.md").write_text("old")
    (tmp / "upstream.json").write_text(json.dumps(old_up))
    (tmp / "report.json").write_text(json.dumps({"collections": {
        c: {"row_hash": "same"} for c in gmseus.COLLECTION_IDS}}))
    sync.UPSTREAM, sync.REPORT = tmp / "upstream.json", tmp / "report.json"
    sync.CATALOG, sync.ARCHIVES = tmp / "catalog", tmp / "archives.json"


def fake_run(changed, fail_on=None):
    def build(work, candidate, **kw):
        for cid in gmseus.COLLECTION_IDS:
            (work / "publish" / cid).mkdir(parents=True, exist_ok=True)
            (work / "publish" / cid / f"{cid}.parquet").write_bytes(b"x")
        return report(changed)

    def run(cmd, check=False, **kw):
        if fail_on and fail_on in " ".join(map(str, cmd)):
            # The generator writes, then fails: everything must come back.
            for cid in gmseus.COLLECTION_IDS:
                (sync.CATALOG / cid / "AGENTS.md").write_text("new")
            raise sync.subprocess.CalledProcessError(1, cmd)
        return types.SimpleNamespace(returncode=0)
    sync.build_data.run, sync.subprocess.run = build, run


args = types.SimpleNamespace(work=None, force=False, dry_run=False, probe_only=False,
                             memory="1GB", threads=1, drop_source=False)
try:
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t) / "tree"
        sync.probe = lambda: new_rec
        sync.list_members = lambda rec: MEMBERS
        args.work = Path(t) / "work"
        for changed, n in (("arrays", 2), ("panels", 2)):
            tree(tmp)
            fake_run(changed)
            with quiet:
                rc = sync.sync_once(args)
            entries = json.loads(sync.ARCHIVES.read_text())["entries"]
            if rc != 0 or len(entries) != n or {e["collection"] for e in entries} != {changed}:
                fail(f"{changed} changed: rc {rc}, archive entries {entries}")
            if json.loads(sync.UPSTREAM.read_text())["record_id"] != 2:
                fail(f"{changed} changed: upstream.json does not record the new version")
        # Same rows: recorded as seen; the next probe finds nothing to do.
        tree(tmp)
        fake_run(None)
        with quiet:
            rc = sync.sync_once(args)
        kept = json.loads(sync.UPSTREAM.read_text())
        if rc != 0 or kept["record_id"] != 1 or kept.get("latest_seen", {}).get("record_id") != 2:
            fail(f"same rows: rc {rc}, upstream.json {kept}")
        again = sync.compare(kept, new_rec)
        if again["record"] or again["file"]:
            fail(f"a version already found identical compares as new: {again}")
        # Forcing a rebuild of that seen version lists its ZIP afresh: the
        # recorded members belong to the recorded record only.
        renamed = {c: {**m, "name": m["name"].replace("v2_", "v3_"), "crc": 9}
                   for c, m in MEMBERS.items()}
        sync.list_members = lambda rec: renamed
        seen_cands: list = []

        def capture(work, candidate, **kw):
            seen_cands.append(candidate)
            return report(None)
        sync.build_data.run = capture
        args.force = True
        with quiet:
            sync.sync_once(args)
        args.force = False
        sync.list_members = lambda rec: MEMBERS
        if not seen_cands or seen_cands[0]["members"] != renamed:
            fail("a forced rebuild of a seen version reused the recorded record's members")
        # A new ZIP without the two GeoPackages stops for a person.
        tree(tmp)
        fake_run("arrays")
        sync.list_members = lambda rec: None
        with quiet, contextlib.redirect_stderr(io.StringIO()):
            rc = sync.sync_once(args)
        if rc != 2 or json.loads(sync.UPSTREAM.read_text())["record_id"] != 1:
            fail(f"a ZIP without the GeoPackages: rc {rc}")
        sync.list_members = lambda rec: MEMBERS
        # A failure in the generator restores every generated file.
        tree(tmp)
        fake_run("arrays", fail_on="make_catalog")
        before = {p: p.read_bytes() for p in tmp.rglob("*") if p.is_file()}
        try:
            with quiet, contextlib.redirect_stderr(io.StringIO()):
                sync.sync_once(args)
            fail("a failing generator did not fail the sync")
        except sync.subprocess.CalledProcessError:
            pass
        after = {p: p.read_bytes() for p in tmp.rglob("*") if p.is_file()}
        if after != before:
            changed_files = sorted(str(p.relative_to(tmp)) for p in set(after) | set(before)
                                   if after.get(p) != before.get(p))
            fail(f"after a failure these files differ: {changed_files[:5]}")
finally:
    (sync.UPSTREAM, sync.REPORT, sync.CATALOG, sync.ARCHIVES, sync.probe,
     sync.list_members, sync.build_data.run, sync.subprocess.run) = saved

if failures:
    raise SystemExit(1)
print("sync change-detection and rebuild checks passed")
