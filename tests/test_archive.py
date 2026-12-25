#!/usr/bin/env python3
"""Gates for the two steps that protect earlier versions: the create-only
upload (tools/upload_data.py create_only_all) never replaces an object, and
tools/archive.py copies only a served file that matches the checksum
tools/archives.json recorded, skips archives already in place, and fails on
an archive key that holds something else. Offline: S3 and HTTP are stubs.

    python3 tests/test_archive.py
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

failures: list[str] = []


def expect(cond: bool, msg: str) -> None:
    if not cond:
        failures.append(msg)
        print(f"FAIL  {msg}")


try:
    from botocore.exceptions import ClientError
except ImportError:
    print("skip  botocore is not installed")
    raise SystemExit(0)

import archive  # noqa: E402
import upload_data  # noqa: E402


class Body:
    def __init__(self, data: bytes):
        self.data = data

    def iter_chunks(self, n: int):
        yield self.data


class S3:
    """put_object honours IfNoneMatch='*' like S3; `error` forces another code."""

    def __init__(self, objects: dict, error: str | None = None):
        self.objects, self.error, self.puts = objects, error, []

    def put_object(self, Bucket, Key, Body, ContentType, IfNoneMatch=None):
        self.puts.append((Key, IfNoneMatch))
        if self.error:
            raise ClientError({"Error": {"Code": self.error}}, "PutObject")
        if IfNoneMatch == "*" and Key in self.objects:
            raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
        self.objects[Key] = Body.read()

    def get_object(self, Bucket, Key):
        return {"Body": Body(self.objects[Key])}

    def head_object(self, Bucket, Key):
        if Key not in self.objects:
            raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
        return {"ContentLength": len(self.objects[Key])}


def session(s3: S3):
    return types.SimpleNamespace(client=lambda name: s3)


quiet = contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    f = tmp / "a.parquet"
    f.write_bytes(b"version one")
    up = types.SimpleNamespace(local=f, key="c/versions/x/a.parquet",
                               content_type="application/vnd.apache.parquet")

    def run(s3: S3) -> list[str]:
        with quiet[0], quiet[1]:
            return upload_data.create_only_all(session(s3), "bucket", [up])

    s3 = S3({})
    expect(run(s3) == [] and s3.objects[up.key] == b"version one", "a new key must be written")
    expect(s3.puts == [(up.key, "*")], "the write must carry IfNoneMatch='*'")
    expect(run(S3({up.key: b"version one"})) == [], "an existing key with the same bytes passes")
    other = S3({up.key: b"something else"})
    expect(run(other) == [up.key] and other.objects[up.key] == b"something else",
           "an existing key with other bytes must fail and stay unchanged")
    expect(run(S3({}, error="AccessDenied")) == [up.key], "another client error must fail")

    # tools/archive.py, with the bucket and the HTTPS download stubbed.
    old = b"old parquet bytes"
    entry = {"collection": "c", "key": "data", "label": "v3.0", "version": "Version 3.0",
             "record_id": "1", "from": "c/c.parquet", "to": "c/versions/v3.0/c.parquet",
             "file:size": len(old), "file:checksum": "1220" + hashlib.sha256(old).hexdigest()}
    arch = tmp / "archives.json"
    arch.write_text(json.dumps({"entries": [entry]}))
    served = {"https://pub.example/p/c/c.parquet": old}

    def fake_download(url: str, dest: Path) -> str:
        body = served[url]
        dest.write_bytes(body)
        return "1220" + hashlib.sha256(body).hexdigest()

    def main(s3: S3, argv: list[str]) -> int:
        saved = (archive.ARCHIVES, archive.download, archive.load_config, archive.aws_session,
                 sys.argv)
        archive.ARCHIVES, archive.download = arch, fake_download
        archive.load_config = lambda: {"write_prefix": "s3://bucket/p",
                                       "public_base": "https://pub.example/p"}
        archive.aws_session = lambda config: session(s3)
        sys.argv = ["archive.py", *argv, "--tmp", str(tmp)]
        try:
            with quiet[0], quiet[1]:
                return archive.main()
        finally:
            (archive.ARCHIVES, archive.download, archive.load_config, archive.aws_session,
             sys.argv) = saved

    s3 = S3({})
    expect(main(s3, []) == 0 and not s3.puts, "a dry run must write nothing")
    expect(main(s3, ["--confirm"]) == 0 and s3.objects.get("p/c/versions/v3.0/c.parquet") == old,
           "the served file must be archived under the prefix")
    s3.puts.clear()
    expect(main(s3, ["--confirm"]) == 0 and not s3.puts, "an archive in place must be skipped")
    expect(main(S3({"p/c/versions/v3.0/c.parquet": b"x"}), ["--confirm"]) == 1,
           "an archive key holding other bytes must fail")
    served["https://pub.example/p/c/c.parquet"] = b"changed bytes!!!!"
    s3 = S3({})
    expect(main(s3, ["--confirm"]) == 1 and not s3.objects,
           "a served file that differs from the record must stop the run")
    expect(not list(tmp.glob("gm-seus-solar-archive-*")), "the temporary copies must be removed")

if failures:
    raise SystemExit(1)
print("archive gates passed")
