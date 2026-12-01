---
name: animation-reference
description: Reverse-engineer animation and motion references from videos, websites, Lottie, Rive, and Figma into measured motion specs and implementation-ready guidance. Use when the user provides a video, animation URL, website, or asks to reproduce motion.
category: video
---

# Animation Reference Workflow

Use this skill whenever the user wants to reproduce or closely study animation from a reference.

## Core rule

Do not rely on a visual guess when a measurable reference is available. Treat the reference as evidence and separate measured facts from inference.

## Source routing

- Video file, direct video URL, YouTube, TikTok, Loom, Twitch, Drive, Dropbox, or other supported media:
  1. Use the `framelens` MCP.
  2. Start with `plan`.
  3. Follow the returned steps in order.
  4. Use `frames` only around relevant moments.
  5. Use `style` for global motion/easing.
  6. Use `track` for important moving elements when an exact curve matters.
  7. Use `boundaries` for exact cuts.
  8. Preserve the generated `.framelens/<id>/` workspace.

- Live website:
  1. Use `framelens.web` for animation/motion measurements.
  2. Use the `playwright` MCP for DOM, accessibility, screenshots, interaction, and implementation inspection.
  3. If useful, inspect the site's CSS/Web Animations/GSAP/Motion implementation rather than guessing from pixels.
  4. Cross-check visual behavior against implementation details.

- Lottie, dotLottie, Rive, or Figma prototype:
  1. Prefer Frame Lens `exact`.
  2. Use the native design/renderer tooling only when it adds implementation context.

## Required reference artifact

After analysis, create or maintain:

`.framelens/<id>/REFERENCE.md`

It must contain:

1. Source
2. Goal
3. Evidence table
4. Timeline
5. Motion/easing measurements
6. Camera/viewport behavior
7. Typography and layout observations
8. Asset observations
9. Measured vs inferred vs derived fields
10. Implementation mapping
11. QA checklist

Do not invent values. If a value cannot be measured, mark it `unknown` or `inferred`.

## Implementation handoff

Before coding, translate the reference into a compact machine-readable plan. Prefer the Frame Lens `motion-spec.json` when available. If the implementation needs additional information, create:

`.framelens/<id>/IMPLEMENTATION.md`

Map reference behavior to the target stack, for example:

- Remotion → frame/timeline interpolation, spring/easing, camera transforms
- React/CSS → keyframes, transitions, cubic-bezier, transform/opacity
- GSAP → timeline, duration, ease, stagger, callbacks
- Godot → AnimationPlayer, Tween, Curve, Camera2D/3D
- Lottie/Rive → exact timeline/property mapping

## Fidelity priorities

Match in this order:

1. Timing and shot boundaries
2. Major motion paths
3. Easing / acceleration / settling
4. Camera movement
5. Composition and layout
6. Text/asset timing
7. Micro-details

Do not spend time polishing micro-details while timing and motion are still wrong.

## QA

When a render exists, use Frame Lens `compare` against the reference where applicable. Report concrete mismatches instead of saying only that it "looks close".

A successful implementation requires evidence for the important motion claims.