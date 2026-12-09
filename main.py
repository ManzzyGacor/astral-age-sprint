"""Astral Age Sprint entrypoint (Python 3.13, standard library only).

Copies keyframes.jpg (the sheet of 8 stills made from video.mp4 with the
exact ffmpeg commands in RULES.txt) to /output/entry.png and prints that
path. The judge sees this sheet, not the video itself.
"""
import os
import shutil

out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
shutil.copyfile(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "keyframes.jpg"),
    out,
)
print(out)
