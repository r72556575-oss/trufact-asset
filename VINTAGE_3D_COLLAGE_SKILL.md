---
name: vintage-3d-collage-explainer
description: Create vertical 9:16 vintage mixed-media 3D parallax collage explainer videos (Shorts/Reels style) with archival visuals, separated 3D depth layers, smooth character-first camera zoom, kinetic serif typography on textured paper, CRT scanlines, and synced voiceover narration. Use when the user asks to make a documentary-style 3D collage explainer, archival motion-graphics reel, or clone a vintage paper-cutout explainer video on any topic in any language.
---

# Vintage 3D Collage Explainer

Build vertical (9:16, 720x1280 or 1080x1920, 30 fps) archival mixed-media explainer videos with true multi-layer 3D depth, smooth character-first camera push-ins, kinetic typography cards, and voiceover-synced cuts.

## When to Use

- The user wants a short-form (20-35s) vertical explainer video on a historical, tech, science, or everyday evolution topic.
- The user asks for a vintage, archival, CRT, or paper-cutout collage aesthetic with 3D parallax depth and narration.

## Narrative Arc (8-10 Beats)

Structure the script as a tight storytelling arc:

1. **Hook / Setting**: Introduce a person in a historical or relatable setting facing a situation.
2. **Conflict Card**: Cut to a textured paper text card ("but there's a problem" / localized equivalent).
3. **Visual Problem**: Close-up prop scene with animated highlight markers or warning indicators.
4. **Curiosity Card**: Single-word textured paper transition ("wonders").
5. **The Idea**: Character thinking with a retro-bordered pop-in thought box showing the concept icon.
6. **Skepticism Card + Question**: "impossible" text card, followed by a skeptic character with a speech bubble.
7. **Evolution Montage**: "Slowly" text card followed by 2-3 cutout props transforming step by step.
8. **Modern Payoff**: Hand holding a smartphone or modern device with glowing 3D UI cards popping out.

## Core 3D & Visual Pipeline

### 1. Voiceover First & Silence-Aligned Cuts

- Generate the narration audio first (e.g., via TTS in the requested language, crisp documentary pacing).
- Measure speech/silence intervals from the audio waveform so every visual cut lands cleanly on phrase boundaries.

### 2. True 3D Layer Separation (Never Duplicate Silhouettes)

To achieve a genuine 3D parallax effect instead of flat 2D zooming:

1. **Generate the base character scene** (9:16, desaturated sepia/archival lighting).
2. **Remove the character from the background**: Edit/inpaint the scene to produce a clean, empty background plate with zero character silhouette left behind.
3. **Extract the foreground character**: Isolate the character with a clean alpha mask (flood-fill from corners on solid white or GrabCut + connected-component cleanup). Add a subtle 3-5 px cream paper-cutout border and a soft offset drop shadow whose offset shifts slightly with camera motion to enhance 3D depth.
4. **Add a midground depth layer**: Place subtle floating dust motes, blurred light streaks, or secondary props between the background and foreground layers.

### 3. Enhanced 3D Camera & Parallax Motion

- **Character-first 3D zoom**: On character scenes, zoom the foreground cutout faster (`1.00 -> 1.25+`) while zooming the empty background plate much slower (`1.00 -> 1.05`) with light depth-of-field blur (`radius=2-4`).
- **3D perspective & depth drift**: Apply subtle horizontal/vertical parallax counter-drift between background, midground, and foreground, plus slight 3D perspective tilt on floating cards and icons so elements feel suspended in Z-space.
- **Smooth easing, no violent jitter**: Use cubic `ease_in_out` and `ease_out` curves for all camera zooms, slide-ins, and pop-ups. Avoid heavy or jerky stop-motion shaking on characters.

### 4. Typography, Textures & Post-Processing

- **Kinetic Paper Cards**: Render key transition phrases word-by-word or centered in a classic serif font (e.g., Noto Serif / Noto Serif Devanagari for Hindi) on warm newsprint or lined gray paper textures.
- **Global CRT & Film Look**: Composite subtle horizontal scanlines (`every 3rd row darkened ~11%`), a soft radial vignette, and light film grain across the final frame before encoding to H.264 MP4 (`yuv420p`, AAC audio).

## Gotchas

- **Duplicate silhouettes**: Never blur the original image as a background behind a cutout of the same person; always inpaint/remove the person from the background plate first.
- **Complex scripts**: Ensure `raqm` / HarfBuzz shaping is enabled in Pillow when rendering Hindi or non-Latin scripts so vowel marks render accurately.
- **Over-shaking**: Keep character motion smooth and cinematic; let layered Z-depth zoom create the energy rather than jarring frame jitter.
