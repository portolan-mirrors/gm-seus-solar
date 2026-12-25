#!/usr/bin/env python3
"""Read members of a ZIP archive on Zenodo with HTTP Range requests.

GMSEUS.zip is about 3.7 GB, and this mirror needs only two of its members
(the final arrays and panel-rows GeoPackages, about 0.6 GB compressed).
Zenodo answers Range requests on /api/records/<id>/files/<key>/content, so
the central directory is read from the end of the file and each wanted member
is streamed and inflated alone, its CRC-32 checked against the directory.

One request at a time, with a pause of at least one second between requests,
a generic User-Agent, and a growing pause on HTTP 429 or 403 (Retry-After
when Zenodo sends one), as the fragile-host rule asks.

    python3 tools/remote_zip.py <url> <size>              # list members
    python3 tools/remote_zip.py <url> <size> <member> <dest>
"""
from __future__ import annotations

import struct
import sys
import time
import urllib.error
import urllib.request
import zlib
from pathlib import Path

USER_AGENT = "portolan-mirror-sync/1.0 (+https://github.com/portolan-mirrors/gm-seus-solar)"
TAIL = 1 << 20  # the central directory of GMSEUS.zip is about 7 KB
_last = [0.0]


def _get(url: str, start: int, end: int | None = None, timeout: int = 600):
    """One Range GET (end inclusive), at most one request per second, retried
    on 429/403 and on network errors. Returns the open response."""
    rng = f"bytes={start}-" + ("" if end is None else str(end))
    for attempt in range(6):
        wait = 1.0 - (time.monotonic() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.monotonic()
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Range": rng})
        try:
            r = urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as exc:
            if exc.code not in (403, 429) or attempt == 5:
                raise
            ra = exc.headers.get("Retry-After")
            pause = int(ra) if ra and ra.isdigit() else 60 * 2 ** attempt
            print(f"Zenodo answered {exc.code}; waiting {pause} s", flush=True)
            time.sleep(pause)
            continue
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            if attempt == 5:
                raise
            print(f"{exc}; retrying in 60 s", flush=True)
            time.sleep(60)
            continue
        if r.status != 206:
            r.close()
            raise SystemExit(f"{url}: expected 206 to a Range request, got {r.status}")
        return r
    raise AssertionError("unreachable")


def members(url: str, size: int) -> dict[str, dict]:
    """The central directory: name -> method, sizes, CRC-32, header offset."""
    start = max(0, size - TAIL)
    with _get(url, start, size - 1) as r:
        tail = r.read()
    eocd = tail.rfind(b"PK\x05\x06")
    if eocd < 0:
        raise SystemExit("no end-of-central-directory record in the last MiB")
    n, cd_size, cd_off = struct.unpack("<HII", tail[eocd + 10:eocd + 20])
    if cd_off == 0xFFFFFFFF or n == 0xFFFF:  # ZIP64
        loc = tail.rfind(b"PK\x06\x07", 0, eocd)
        z64 = struct.unpack("<Q", tail[loc + 8:loc + 16])[0] - start
        n, cd_size, cd_off = struct.unpack("<QQQ", tail[z64 + 32:z64 + 56])
    if cd_off < start:
        raise SystemExit("the central directory is larger than the tail read")
    cd = tail[cd_off - start:cd_off - start + cd_size]
    out, p = {}, 0
    for _ in range(n):
        (sig, _vm, _vn, _fl, method, _t, _d, crc, csize, usize, nlen, xlen, clen,
         _disk, _ia, _ea, off) = struct.unpack("<IHHHHHHIIIHHHHHII", cd[p:p + 46])
        if sig != 0x02014B50:
            raise SystemExit("corrupt central directory")
        name = cd[p + 46:p + 46 + nlen].decode("utf-8")
        extra = cd[p + 46 + nlen:p + 46 + nlen + xlen]
        vals = {"usize": usize, "csize": csize, "off": off}
        q = 0
        while q + 4 <= len(extra):  # ZIP64 extended information
            hid, hlen = struct.unpack("<HH", extra[q:q + 4])
            if hid == 1:
                body, k = extra[q + 4:q + 4 + hlen], 0
                for key in ("usize", "csize", "off"):
                    if vals[key] == 0xFFFFFFFF:
                        vals[key] = struct.unpack("<Q", body[k:k + 8])[0]
                        k += 8
            q += 4 + hlen
        out[name] = {"method": method, "crc": crc, **vals}
        p += 46 + nlen + xlen + clen
    return out


def extract(url: str, size: int, info: dict, dest: Path) -> None:
    """Stream one member to dest (via dest.part), inflating it and checking
    its size and CRC-32."""
    with _get(url, info["off"], info["off"] + 29) as r:
        head = r.read()
    if head[:4] != b"PK\x03\x04":
        raise SystemExit("no local file header at the member's offset")
    nlen, xlen = struct.unpack("<HH", head[26:30])
    data0 = info["off"] + 30 + nlen + xlen
    if info["method"] not in (0, 8):
        raise SystemExit(f"compression method {info['method']} is not supported")
    tmp = dest.with_name(dest.name + ".part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    crc, n = 0, 0
    inflate = zlib.decompressobj(-15) if info["method"] == 8 else None
    with _get(url, data0, data0 + info["csize"] - 1) as r, tmp.open("wb") as out:
        while True:
            chunk = r.read(1 << 22)
            if not chunk:
                break
            data = inflate.decompress(chunk) if inflate else chunk
            crc, n = zlib.crc32(data, crc), n + len(data)
            out.write(data)
        if inflate:
            data = inflate.flush()
            crc, n = zlib.crc32(data, crc), n + len(data)
            out.write(data)
    if n != info["usize"] or crc != info["crc"]:
        tmp.unlink()
        raise SystemExit(f"{dest.name}: {n} bytes, crc {crc:08x}; the ZIP lists "
                         f"{info['usize']} bytes, crc {info['crc']:08x}")
    tmp.replace(dest)


def main() -> None:
    url, size = sys.argv[1], int(sys.argv[2])
    ms = members(url, size)
    if len(sys.argv) == 3:
        for name, i in ms.items():
            print(name, i["usize"], i["csize"], f"{i['crc']:08x}")
        return
    extract(url, size, ms[sys.argv[3]], Path(sys.argv[4]))


if __name__ == "__main__":
    main()
