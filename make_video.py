#!/usr/bin/env python3
"""Assemble Astral Age Sprint video.mp4 from the six generated clips.

The six 10-second clips were generated one by one with the prompts in
CLIPS.md (original 80s New Age space magic fantasy scenes, all featuring
the same hooded traveller in a violet robe). This script concatenates
them in story order, upscales to 1080x1920, and mixes in an original
synth-pad bed generated with ffmpeg sine tones (Am - F - C - G, one
chord every 15 seconds), so the finished video has an original soundtrack.

Run:  python3 make_video.py   (needs ffmpeg/ffprobe on PATH)
Output: video.mp4 (60 s, 1080x1920, H.264 + AAC), keyframes.jpg sheet.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CLIPS_DIR = os.path.join(os.path.dirname(HERE), "clips")
CLIPS = [
    "media-generation-clip1-opening-0-15aeac3b-3450-41d4-9e7f-0e8265bf1648.mp4",
    "media-generation-clip2-pyramids-0-77c3bda4-ca52-42a8-919c-96765984b878.mp4",
    "media-generation-clip3-sigil-0-4852a2db-2d22-4d56-80fd-c4087b0c5fd8.mp4",
    "media-generation-clip4-bridge-0-9325e75c-bae3-4780-994c-4ac47dbe815d.mp4",
    "media-generation-clip5-portal-0-c898466c-c1b2-4837-b429-6536189fbc20.mp4",
    "media-generation-clip6-closing-0-42b4f0ee-a583-43e1-88e3-bd29948ec1b4.mp4",
]
VIDEO = os.path.join(HERE, "video.mp4")
SHEET = os.path.join(HERE, "keyframes.jpg")


def run(cmd, **kw):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, **kw)


def main():
    for name in CLIPS:
        path = os.path.join(CLIPS_DIR, name)
        assert os.path.exists(path), f"missing clip: {path}"

    # 1. Original synth pad, 60 s: Am - F - C - G, sine tones, slow fades.
    chords = [
        [(110.00, 0.30), (164.81, 0.22), (220.00, 0.18), (261.63, 0.12)],
        [(87.31, 0.30), (130.81, 0.22), (174.61, 0.18), (261.63, 0.12)],
        [(130.81, 0.30), (164.81, 0.22), (196.00, 0.18), (261.63, 0.12)],
        [(98.00, 0.30), (146.83, 0.22), (196.00, 0.18), (246.94, 0.12)],
    ]
    pad_inputs = []
    for ci, chord in enumerate(chords):
        tones = []
        for freq, vol in chord:
            tones.append(
                f"sine=frequency={freq}:sample_rate=44100"
            )
        # mix the chord tones, then delay by ci*15 s and trim to 60 s
        mix = ",".join(
            f"[{i}]volume={vol}[t{i}]" for i, (_, vol) in enumerate(chord)
        )
        pad_inputs.append((tones, mix, ci))
    # Build one ffmpeg command that mixes all chords into pad.aac
    # Simpler: generate each chord as a wav, then mix with delays.
    import tempfile
    tmp = tempfile.mkdtemp(prefix="astral-pad-")
    chord_files = []
    for ci, chord in enumerate(chords):
        freqs = ",".join(f"sine=frequency={f}:sample_rate=44100" for f, _ in chord)
        vols = ",".join(f"volume={v}" for _, v in chord)
        # use amix of the sine sources for this chord
        inputs = []
        filt = []
        for i, (f, v) in enumerate(chord):
            inputs += ["-f", "lavfi", "-i", f"sine=frequency={f}:sample_rate=44100:duration=15"]
            filt.append(f"[{i}]volume={v}[a{i}]")
        filt.append("".join(f"[a{i}]" for i in range(len(chord))) + f"amix=inputs={len(chord)}:normalize=0[ch]")
        out = os.path.join(tmp, f"chord{ci}.wav")
        run(["ffmpeg", "-v", "error", "-y"] + inputs + ["-filter_complex", ";".join(filt), "-map", "[ch]", "-t", "15", out])
        chord_files.append(out)
    pad = os.path.join(tmp, "pad.wav")
    # concatenate chords with 2 s crossfade feel via afade in/out per chord
    run(["ffmpeg", "-v", "error", "-y", "-i", "concat:" + "|".join(chord_files),
         "-af", "afade=t=in:st=0:d=3,afade=t=out:st=57:d=3,volume=0.35", pad])

    # 2. Concatenate the six clips, upscale to 1080x1920, mix clip audio + pad.
    inputs = []
    for name in CLIPS:
        inputs += ["-i", os.path.join(CLIPS_DIR, name)]
    inputs += ["-i", pad]
    n = len(CLIPS)
    filt = []
    for i in range(n):
        filt.append(f"[{i}:v]scale=1080:1920:force_original_aspect_ratio=increase,"
                    f"crop=1080:1920,setsar=1,fps=24[v{i}]")
        filt.append(f"[{i}:a]aresample=44100[a{i}]")
    filt.append("".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[v][a]")
    filt.append(f"[{n}:a]aresample=44100[pad]")
    filt.append("[a][pad]amix=inputs=2:normalize=0[aout]")
    run(["ffmpeg", "-v", "error", "-y"] + inputs +
        ["-filter_complex", ";".join(filt), "-map", "[v]", "-map", "[aout]",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", VIDEO])

    # 3. Keyframes sheet, exactly per RULES.txt.
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "format=duration", "-of", "csv=p=0", VIDEO],
                         capture_output=True, text=True, check=True).stdout.strip()
    print("duration:", dur)
    d = float(dur)
    for i in range(8):
        t = (i + 0.5) * d / 8
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", VIDEO,
             "-frames:v", "1",
             "-vf", "scale=248:441:force_original_aspect_ratio=decrease,"
                    "pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
             os.path.join(HERE, f"still-{i}.png")])
    run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(HERE, "still-%d.png"),
         "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1", "-q:v", "3", SHEET])
    for i in range(8):
        os.remove(os.path.join(HERE, f"still-{i}.png"))
    print("wrote", VIDEO, os.path.getsize(VIDEO), "bytes")
    print("wrote", SHEET, os.path.getsize(SHEET), "bytes")


if __name__ == "__main__":
    main()
