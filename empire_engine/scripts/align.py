#!/usr/bin/env python3
"""Sentence timings from a voiceover: python3 align.py vo.mp3 script.txt [--out timing.json]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from techcm.timing import main
main()
