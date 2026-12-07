#!/usr/bin/env python3
"""Build video.mp4 for 'Astral Age Sprint: One Minute of Star Magic'.

Assembles 8 generated stills (shots/shot-N.png, 9:16) into a vertical
1080x1920 MP4 with a slow Ken Burns zoom, crossfades between shots, and an
original synth-pad score generated with ffmpeg itself (layered sine/triangle
tones forming slow chords -- no borrowed music).

Run: python3 make_video.py
Outputs: video.mp4, keyframes.jpg (the judge's 8-still sheet).
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS_DIR = os.path.join(HERE, "shots")
SEG_SECONDS = 6.0
XFADE_SECONDS = 0.8
FPS = 30
WIDTH, HEIGHT = 1080, 1920

# Chord progression for the original synth pad (frequencies in Hz).
# Am -> F -> C -> G, one chord per ~10.6 s, each note a sine oscillator.
CHORDS = [
    [110.00, 130.81, 164.81, 220.00],   # Am  (A2 C3 E3 A3)
    [87.31, 110.00, 130.81, 174.61],   # F   (F2 A2 C3 F3)
    [130.81, 164.81, 196.00, 261.63],  # C   (C3 E3 G3 C4)
    [98.00, 123.47, 146.83, 196.00],   # G   (G2 B2 D3 G3)
]


def run(cmd, **kw):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, **kw)


def shot_paths():
    paths = []
    for i in range(1, 9):
        p = os.path.join(SHOTS_DIR, f"shot-{i}.png")
        if not os.path.exists(p):
            raise SystemExit(f"missing shot: {p}")
        paths.append(p)
    return paths


def build_segments(paths):
    """One 6 s zoompan segment per shot, 1080x1920 @ 30 fps."""
    segs = []
    for i, p in enumerate(paths):
        out = os.path.join(HERE, f"seg-{i}.mp4")
        run([
            "ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", p,
            "-vf",
            f"scale={WIDTH}:{HEIGHT},"
            f"zoompan=z='min(zoom+0.00045,1.08)':d={int(SEG_SECONDS * FPS)}"
            f":s={WIDTH}x{HEIGHT}:fps={FPS}",
            "-t", str(SEG_SECONDS), "-c:v", "libx264", "-pix_fmt", "yuv420p",
            out,
        ])
        segs.append(out)
    return segs


def xfade_video(segs):
    """Crossfade the 8 segments into one silent video track."""
    inputs = []
    for s in segs:
        inputs += ["-i", s]
    filters = []
    label = "0:v"
    total = SEG_SECONDS
    for k in range(1, len(segs)):
        out_label = f"x{k}"
        offset = SEG_SECONDS * k - XFADE_SECONDS * k
        filters.append(
            f"[{label}][{k}:v]xfade=transition=fade"
            f":duration={XFADE_SECONDS}:offset={offset}[{out_label}]"
        )
        label = out_label
        total = SEG_SECONDS * (k + 1) - XFADE_SECONDS * k
    filters.append(f"[{label}]format=yuv420p[vout]")
    run([
        "ffmpeg", "-v", "error", "-y", *inputs,
        "-filter_complex", ";".join(filters),
        "-map", "[vout]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        os.path.join(HERE, "video-silent.mp4"),
    ])
    return total


def synth_pad(duration):
    """Render the original synth-pad score to pad.wav (44.1 kHz stereo)."""
    chord_len = duration / len(CHORDS)
    parts = []
    labels = []
    for ci, chord in enumerate(CHORDS):
        for ni, freq in enumerate(chord):
            lab = f"n{ci}_{ni}"
            # Gentle swell in/out per chord so changes breathe.
            parts.append(
                f"sine=frequency={freq}:duration={chord_len:.3f},"
                f"volume=0.055,"
                f"afade=t=in:st=0:d=2.0,"
                f"afade=t=out:st={chord_len - 2.0:.3f}:d=2.0,"
                f"adelay={int(ci * chord_len * 1000)}:all=1[{lab}]"
            )
            labels.append(f"[{lab}]")
    # A slow shimmering fifth above the root, very quiet, whole length.
    parts.append(
        f"sine=frequency=660:duration={duration:.3f},volume=0.012,"
        f"afade=t=in:st=0:d=4.0,afade=t=out:st={duration - 4.0:.3f}:d=4.0[sh]"
    )
    labels.append("[sh]")
    filt = ";".join(parts) + ";" + "".join(labels) + (
        f"amix=inputs={len(labels)}:normalize=0,"
        f"afade=t=in:st=0:d=3.0,afade=t=out:st={duration - 3.0:.3f}:d=3.0,"
        f"volume=0.9,aresample=44100,aformat=channel_layouts=stereo[aout]"
    )
    run([
        "ffmpeg", "-v", "error", "-y",
        "-filter_complex", filt,
        "-map", "[aout]", "-t", f"{duration:.3f}",
        os.path.join(HERE, "pad.wav"),
    ])


def mux(duration):
    run([
        "ffmpeg", "-v", "error", "-y",
        "-i", os.path.join(HERE, "video-silent.mp4"),
        "-i", os.path.join(HERE, "pad.wav"),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        "-t", f"{duration:.3f}",
        os.path.join(HERE, "video.mp4"),
    ])


def make_keyframes():
    """The sheet, made with exactly the kit's commands."""
    video = os.path.join(HERE, "video.mp4")
    d = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", video],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    for i in range(8):
        t = subprocess.run(
            ["awk", "-v", f"i={i}", "-v", f"d={d}",
             "BEGIN { printf \"%.3f\", (i + 0.5) * d / 8 }"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        run([
            "ffmpeg", "-v", "error", "-y", "-ss", t, "-i", video,
            "-frames:v", "1",
            "-vf",
            "scale=248:441:force_original_aspect_ratio=decrease,"
            "pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
            os.path.join(HERE, f"still-{i}.png"),
        ])
    run([
        "ffmpeg", "-v", "error", "-y",
        "-i", os.path.join(HERE, "still-%d.png"),
        "-vf", "tile=4x2:padding=4:color=black",
        "-frames:v", "1", "-q:v", "3",
        os.path.join(HERE, "keyframes.jpg"),
    ])
    for i in range(8):
        os.remove(os.path.join(HERE, f"still-{i}.png"))


def main():
    paths = shot_paths()
    segs = build_segments(paths)
    duration = xfade_video(segs)
    synth_pad(duration)
    mux(duration)
    make_keyframes()
    for s in segs:
        os.remove(s)
    os.remove(os.path.join(HERE, "video-silent.mp4"))
    os.remove(os.path.join(HERE, "pad.wav"))
    print(f"done: video.mp4 ({duration:.1f} s)")


if __name__ == "__main__":
    main()
