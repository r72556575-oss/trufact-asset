#!/usr/bin/env python3
"""Humanize raw AI-generated TTS audio into a warm creator-storyteller or podcast voice."""

import argparse
import os
import subprocess
import sys


def build_filtergraph(preset: str, lufs: float | None, warmth: str) -> str:
    if preset == "podcast":
        target_lufs = lufs if lufs is not None else -16.0
        warmth_gain = "3.5" if warmth == "rich" else "2.5"
        filters = [
            "highpass=f=75",
            f"equalizer=f=160:width_type=o:width=1.2:g={warmth_gain}",
            "equalizer=f=420:width_type=o:width=1.0:g=-1.5",
            "equalizer=f=2800:width_type=o:width=1.2:g=1.2",
            "equalizer=f=6800:width_type=o:width=1.0:g=-3.0",
            "lowpass=f=13500",
            "aecho=0.85:0.9:12|24:0.05|0.025",
            "acompressor=threshold=-20dB:ratio=2.8:attack=12:release=140:makeup=2",
            f"loudnorm=I={target_lufs}:TP=-1.5:LRA=9",
        ]
    else:
        # Default 'creator' preset: tight, crisp, warm close-mic YouTube storyteller sound
        target_lufs = lufs if lufs is not None else -14.0
        warmth_gain = "3.0" if warmth == "rich" else "2.0"
        filters = [
            "highpass=f=80",
            f"equalizer=f=155:width_type=o:width=1.1:g={warmth_gain}",
            "equalizer=f=420:width_type=o:width=1.0:g=-1.8",
            "equalizer=f=2800:width_type=o:width=1.2:g=2.0",
            "equalizer=f=6800:width_type=o:width=1.0:g=-2.8",
            "lowpass=f=14500",
            "aecho=0.88:0.9:8|16:0.03|0.015",
            "acompressor=threshold=-18dB:ratio=3.2:attack=8:release=110:makeup=2.5",
            f"loudnorm=I={target_lufs}:TP=-1.0:LRA=7",
        ]
    return ",".join(filters)


def humanize_audio(
    input_path: str,
    output_path: str,
    preset: str = "creator",
    lufs: float | None = None,
    warmth: str = "normal",
) -> None:
    if not os.path.isfile(input_path):
        raise FileNotFoundError(f"Input audio not found: {input_path}")

    out_dir = os.path.dirname(os.path.abspath(output_path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    filtergraph = build_filtergraph(preset=preset, lufs=lufs, warmth=warmth)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        input_path,
        "-af",
        filtergraph,
        "-ar",
        "44100",
        "-ac",
        "1",
        output_path,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed:\n{proc.stderr}")

    probe_cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration,size",
        "-of",
        "default=noprint_wrappers=1",
        output_path,
    ]
    probe = subprocess.run(probe_cmd, capture_output=True, text=True)
    print(f"Humanized audio ({preset} preset) written to: {output_path}")
    if probe.returncode == 0 and probe.stdout.strip():
        print(probe.stdout.strip())


def main() -> int:
    parser = argparse.ArgumentParser(description="Humanize AI TTS audio into a warm creator-storyteller or podcast voice.")
    parser.add_argument("input_audio", help="Path to raw AI-generated audio file (WAV/MP3).")
    parser.add_argument("output_audio", help="Path to write the edited human-sounding audio file.")
    parser.add_argument("--preset", choices=["creator", "podcast"], default="creator", help="Voice processing preset (default: creator).")
    parser.add_argument("--lufs", type=float, default=None, help="Target loudness in LUFS (default: -14 for creator, -16 for podcast).")
    parser.add_argument("--warmth", choices=["normal", "rich"], default="normal", help="Low-mid mic warmth preset.")
    args = parser.parse_args()

    try:
        humanize_audio(args.input_audio, args.output_audio, preset=args.preset, lufs=args.lufs, warmth=args.warmth)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
