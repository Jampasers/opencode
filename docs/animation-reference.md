# Animation Reference Layer

This repository provides a reusable reference-analysis workflow on top of OpenCode's MCP support.

## Components

- **Frame Lens 2.3.0** — measured video and animation analysis, motion/easing tracking, web animation inspection, and exact Lottie/Rive/Figma inspection.
- **Playwright MCP** — live browser control, DOM/accessibility inspection, screenshots, and implementation inspection.
- **animation-reference skill** — orchestration rules that turn those raw tools into a repeatable reference -> motion spec -> implementation -> QA workflow.

Frame Lens writes analysis artifacts to `.framelens/<id>/`, including motion specs, timelines, tracks, and comparison output. The local tools do not require an API key; optional Gemini features do.