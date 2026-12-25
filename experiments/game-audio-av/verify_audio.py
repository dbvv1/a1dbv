#!/usr/bin/env python3
"""Check the encoded capture, not merely MediaStream.getAudioTracks()."""
import array
import json
import math
import subprocess
import sys

if len(sys.argv) != 2:
    raise SystemExit("Usage: python3 verify_audio.py relay-mix.webm")
src = sys.argv[1]
# '-' reads an encoded sample from stdin once so both decoders see identical bytes.
raw = sys.stdin.buffer.read() if src == '-' else None

def output(args):
    return subprocess.check_output(args, input=raw)

probe = json.loads(output(["ffprobe", "-v", "error",
    "-show_streams", "-of", "json", src]))
kinds = [s["codec_type"] for s in probe["streams"]]
if kinds.count("video") != 1 or kinds.count("audio") != 1:
    raise SystemExit(f"FAIL: encoded streams {kinds}")
rate = 8000
pcm = output(["ffmpeg", "-v", "error", "-i", src,
    "-map", "0:a:0", "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"])
samples = array.array("f")
samples.frombytes(pcm)
if sys.byteorder != "little":
    samples.byteswap()
if len(samples) < rate * 4.8:
    raise SystemExit("FAIL: decoded audio too short")
# Start 150ms after recorder starts; sample centre of each 1s phase.
# If startup drifts far enough to cross phase boundaries, do not retune.
def measure(i):
    segment = samples[int((i+.45)*rate):int((i+.75)*rate)]
    n = len(segment)
    def amplitude(hz):
        re = sum(x*math.cos(2*math.pi*hz*k/rate) for k,x in enumerate(segment))
        im = sum(x*math.sin(2*math.pi*hz*k/rate) for k,x in enumerate(segment))
        return 2*math.hypot(re,im)/n
    return dict(env=amplitude(233), event=amplitude(997),
                rms=math.sqrt(sum(x*x for x in segment)/n),
                peak=max(abs(x) for x in segment))
m = [measure(i) for i in range(5)]
print(json.dumps({"streams":kinds,"phases":m}, indent=2))
base=m[0]["env"]
checks={
    "environment_normal":base>.02 and m[0]["event"]<.008,
    "both_routes":m[1]["env"]>.5*base and m[1]["event"]>.04,
    "event_cancelled":m[2]["env"]>.5*base and m[2]["event"]<.008,
    "mute":m[3]["rms"]<.006,
    "resume_no_stale_event":m[4]["env"]>.5*base and m[4]["event"]<.008,
    "decoded_peak":max(abs(x) for x in samples)<.98,
}
print(json.dumps(checks))
raise SystemExit(0 if all(checks.values()) else 1)
