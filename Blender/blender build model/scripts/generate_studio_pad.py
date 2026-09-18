"""Generate a ~23s royalty-free ambient pad for the Han demo (stdlib only)."""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "audio" / "studio_pad.wav"
SR = 44100
DURATION = 23.0
FADE = 1.0


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    n = int(SR * DURATION)
    freqs = (110.0, 164.81, 220.0, 329.63, 392.0)
    amps = (0.12, 0.08, 0.10, 0.06, 0.04)
    samples: list[int] = []
    for i in range(n):
        t = i / SR
        lfo = 0.72 + 0.28 * math.sin(2.0 * math.pi * 0.07 * t)
        s = 0.0
        for f, a in zip(freqs, amps):
            s += a * math.sin(2.0 * math.pi * f * t)
            s += 0.35 * a * math.sin(2.0 * math.pi * (f * 1.003) * t)
        s *= lfo
        if t < FADE:
            s *= t / FADE
        elif t > DURATION - FADE:
            s *= (DURATION - t) / FADE
        s = math.tanh(s * 1.4) * 0.55
        samples.append(int(max(-1.0, min(1.0, s)) * 32767))
    with wave.open(str(OUT), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", v) for v in samples))
    print("WROTE", OUT, "samples", n)


if __name__ == "__main__":
    main()
