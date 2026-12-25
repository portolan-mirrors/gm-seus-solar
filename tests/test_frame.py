#!/usr/bin/env python3
"""The thumbnail frame: world-width frames stay 3:2, tall ones keep their data.

tools/thumbnail.py's frame() trims the height of a frame clamped to the
world's width back to 3:2, and always widens a tall frame to 3:2, so the
browser's 3:2 card never crops a collection.

No network, no chiitiler. Run: python3 tests/test_frame.py
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("thumbnail", ROOT / "tools" / "thumbnail.py")
thumb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(thumb)


def aspect(b):
    w, s, e, n = b
    return (thumb.mx(e) - thumb.mx(w)) / (thumb.my(n) - thumb.my(s))


failed = []
# render() clamps latitude to 60 S..78 N before it calls frame().
world = thumb.frame(-180, -60, 180, 78)
if world[1] > -60 or world[3] < 78:
    failed.append(f"world frame {world} crops 60 S..78 N")
if abs(aspect(world) - 1.5) > 1e-6:
    failed.append(f"world frame is {aspect(world):.3f}:1, not 3:2")
if abs(world[0] + 180) > 1e-6 or abs(world[2] - 180) > 1e-6:
    failed.append(f"world frame does not span every longitude: {world}")

# Great Britain: tall in Web Mercator.
tall_in = (-7.5, 49.9, 1.8, 60.8)
tall = thumb.frame(*tall_in)
if tall[1] > tall_in[1] or tall[3] < tall_in[3] or tall[0] > tall_in[0] or tall[2] < tall_in[2]:
    failed.append(f"tall frame {tall} crops the bbox {tall_in}")
if abs(aspect(tall) - 1.5) > 1e-6:
    failed.append(f"tall frame is {aspect(tall):.3f}:1, not 3:2")

if failed:
    print("\n".join("FAIL: " + f for f in failed))
    sys.exit(1)
print("OK: world and tall frames are 3:2 and keep their bbox")
