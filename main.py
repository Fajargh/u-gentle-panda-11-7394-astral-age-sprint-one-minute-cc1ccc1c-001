"""Entry program for 'Astral Age Sprint: One Minute of Star Magic'.

make.fun runs this program (Python 3.13, standard library only) in a sandbox
with no network. It copies the entry's judge sheet -- keyframes.jpg, the
8-still sheet made from video.mp4 -- to /output/entry.png and prints that
path. The video itself is made by make_video.py on the author's machine.
"""

import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(here, "keyframes.jpg")
    if not os.path.exists(src):
        raise SystemExit("keyframes.jpg is missing; run make_video.py first")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    out = os.path.join(out_dir, "entry.png")
    os.makedirs(out_dir, exist_ok=True)
    shutil.copyfile(src, out)
    print(out)


if __name__ == "__main__":
    main()
