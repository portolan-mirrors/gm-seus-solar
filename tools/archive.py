#!/usr/bin/env python3
"""Copy the files a sync replaces to their archive keys, before the new files
are uploaded.

    python3 tools/archive.py            # dry run: what would be archived
    python3 tools/archive.py --confirm  # copy; needs AWS credentials

tools/sync.py records each outgoing GeoParquet and PMTiles in
tools/archives.json: the key it is served at now (`from`), its archive key
(`to`, under `<collection>/versions/<label>/`) and the size and checksum
collection.json records for it. For each entry whose archive key does not
exist yet, this script downloads the served file over HTTPS into a temporary
file (one at a time, so the disk holds at most one file), checks it against
that checksum, and writes it to the archive key create-only
(tools/upload_data.py create_only_all). A served file that does not match
stops the run: something wrote to the bucket that git does not record.

An archive key that exists passes when its size matches; archives are never
replaced. Run it again after a failure: done entries are skipped.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from publish import ROOT, Upload, aws_session, load_config, split_s3_uri  # noqa: E402
from upload_data import create_only_all  # noqa: E402

ARCHIVES = ROOT / "tools" / "archives.json"
UA = "portolan-mirror-archive/1.0 (+https://github.com/portolan-mirrors/gm-seus-solar)"


def download(url: str, dest: Path) -> str:
    """Download `url` to `dest` and return its sha256 multihash."""
    h = hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=600) as r, dest.open("wb") as f:
        while True:
            chunk = r.read(1 << 22)
            if not chunk:
                break
            h.update(chunk)
            f.write(chunk)
    return "1220" + h.hexdigest()


def existing_size(s3, bucket: str, key: str) -> int | None:
    from botocore.exceptions import ClientError
    try:
        return s3.head_object(Bucket=bucket, Key=key)["ContentLength"]
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
            return None
        raise


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--confirm", action="store_true")
    ap.add_argument("--tmp", type=Path, default=None, help="directory for the temporary copy")
    args = ap.parse_args()
    entries = json.loads(ARCHIVES.read_text()).get("entries", []) if ARCHIVES.exists() else []
    if not entries:
        print("tools/archives.json lists no archive; nothing to do")
        return 0
    config = load_config()
    bucket, prefix = split_s3_uri(config["write_prefix"])
    public = config["public_base"].rstrip("/")
    if not args.confirm:
        for e in entries:
            print(f"  would archive  {e['from']} -> {e['to']} ({e['file:size']:,} bytes)")
        print("\ndry run. re-run with --confirm to archive.")
        return 0
    session = aws_session(config)
    s3 = session.client("s3")
    failed = []
    for e in entries:
        key = f"{prefix.rstrip('/')}/{e['to']}" if prefix else e["to"]
        size = existing_size(s3, bucket, key)
        if size is not None:
            if size == e["file:size"]:
                print(f"  archived already  {e['to']}")
                continue
            print(f"  FAILED  {e['to']} exists with {size} bytes, not {e['file:size']}",
                  file=sys.stderr)
            failed.append(e["to"])
            continue
        tmpdir = Path(tempfile.mkdtemp(prefix="gm-seus-solar-archive-", dir=args.tmp))
        try:
            local = tmpdir / Path(e["from"]).name
            got = download(f"{public}/{e['from']}", local)
            if got != e["file:checksum"] or local.stat().st_size != e["file:size"]:
                print(f"  FAILED  {e['from']}: the bucket serves {got} "
                      f"({local.stat().st_size} bytes); collection.json recorded "
                      f"{e['file:checksum']}. Something else wrote to the bucket. Stop and "
                      "recover by hand.", file=sys.stderr)
                return 1
            ctype = ("application/vnd.apache.parquet" if local.suffix == ".parquet"
                     else "application/vnd.pmtiles")
            failed += create_only_all(session, bucket, [Upload(local=local, key=key,
                                                               content_type=ctype)])
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
    if failed:
        print(f"{len(failed)} archive(s) failed", file=sys.stderr)
        return 1
    print(f"{len(entries)} archive(s) in place")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
