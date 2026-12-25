#!/usr/bin/env python3
"""Positive/negative real WebM fixtures, generated and checked in memory."""
import array
import math
import subprocess
import sys
from pathlib import Path

verifier = Path(__file__).with_name("verify_audio.py")
rate = 16000
for missing in (False, True):
    samples = array.array("h")
    for i in range(int(rate * 5.25)):
        t = i/rate - .15
        v = .06*math.sin(t*233*2*math.pi) if 0 <= t < 5 and not 3 <= t < 4 else 0
        if not missing and 1 <= t < 2:
            v += .11*math.sin(t*997*2*math.pi)
        samples.append(round(v*32767))
    if sys.byteorder != "little":
        samples.byteswap()
    video = subprocess.run(["ffmpeg", "-loglevel", "error",
        "-f", "s16le", "-ar", str(rate), "-ac", "1", "-i", "-",
        "-f", "lavfi", "-i", "color=c=black:s=96x54:r=10:d=5.25",
        "-c:v", "libvpx", "-c:a", "libopus", "-shortest", "-f", "webm", "pipe:1"],
        input=samples.tobytes(), stdout=subprocess.PIPE, check=True).stdout
    result = subprocess.run([sys.executable, str(verifier), "-"],
        input=video, stdout=subprocess.PIPE, check=False)
    print("missing event =", missing, "bytes =", len(video), "exit =", result.returncode)
    print(result.stdout.decode())
    if result.returncode != (1 if missing else 0):
        raise SystemExit("unexpected verifier result")
