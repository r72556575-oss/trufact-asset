---
name: editorial-3d-paper-shorts
description: End-to-end 3D-enhanced archival paper-cutout & evidence-board documentary Shorts director and code renderer (9:16 1080x1920, 30fps, Hindi/Hinglish). Combines tactile vintage desk, kraft-linen spreads, Polaroid cards, and museum cutouts with true 3D perspective camera motion, multi-plane parallax depth, dynamic Z-height shadows, volumetric lighting, and -14 LUFS voiceover + synced SFX (zero BGM).
---

# Editorial 3D Paper-Cutout Documentary Shorts

Owner skill uploaded 2026-12-10 (Editorial_3d_Paper_Shorts_Skill.md). Implemented in ref_video_paper3d.py (on top of ref_video3d.py).

## Core Visual & 3D Depth Standards

1. Zero repeated templates: alternate macro desk hooks, kraft-linen spreads (once per video), evidence-board Polaroids, magnifying-glass Z-zooms, torn-paper splits, kinetic blackout typography, minimalist sunburst finale.
2. True 3D perspective and card thickness: every card/Polaroid/cutout goes through a 3D rotation (pitch, yaw, roll) + perspective focal length 1400 px; paper cards get a 2-4 px warm cream cardstock bevel edge.
3. Multi-plane parallax and depth of field: z = 0 desk, 25..60 pinned papers, 90..150 floating hero cutouts, 220 foreground dust; subtle camera drift; Gaussian blur 0.0 at focal plane, 1.5-4.0 on out-of-focus props.
4. Dynamic z-height shadows and desk-lamp lighting: shadow offset = z*0.28, blur = max(3, z*0.25); warm directional lamp spotlight + drifting dust motes (alpha 0.12-0.25).
5. Tactile hybrid rhythm: textures and cutout wobble on twos (12 fps); camera pans, card flips, zooms, particles at full 30 fps.
6. Strict 9:16 safe zones: primary subjects, headlines and labels inside x 80..920, y 220..1580.
7. Audio: voiceover + crisp beat-synced SFX only (paper rustle, card slap, stamp thud, mechanical ticks, whoosh); NEVER background music, hum or synth drones.

## Workflow

1. Topic and fact verification: verify dates, names, facts; never invent statistics.
2. Script 95-130 words for 40-58 s (under 60 s): 3-second hook mid-action with a shocking contrast or paradox (never "Hello dosto"); spell numbers and years in Hindi words; <short pause> between beats.
3. Voiceover + isolated vintage cutout assets: hi-IN voice; ffmpeg silencedetect (noise=-32dB:d=0.18) to map scene boundaries to real pauses; 3-4 cohesive vintage sepia editorial cutout illustrations on a pure flat #FFFFFF background (zero cast shadows, no frame); clean matting (flood-fill corners and edge midpoints; clear enclosed pure-white components, min(B,G,R) > 244, area > 350); premultiply RGB by alpha.
4. Mandatory contact-sheet QC: render 9 keyframes in a 3x3 contact_sheet.png; check matting, text overlaps, safe zones, 3D depth and variety.
5. Parallel 3D render, SFX mix, delivery: 1080x1920, 30 fps, H.264 + AAC, mix voiceover + SFX (sfx volume 0.38) and loudnorm I=-14 TP=-1.5 LRA=11; verify with ffprobe (< 60 s).

## 3D perspective helper (reference pattern)

Project a BGRA card through R = Rz @ Ry @ Rx with perspective scale s = focal / max(200, focal - z), then warp with a perspective transform (cv2.warpPerspective in the skill; PIL Image.PERSPECTIVE in ref_video_paper3d.warp3d).
