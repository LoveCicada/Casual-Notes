# OBS AV1 × ZLMediaKit Tutorial Implementation Plan

> **For agentic workers:** Implement task-by-task. Steps use checkbox syntax.

**Goal:** Ship a self-contained visual HTML tutorial for OBS AV1 push to local ZLMediaKit, including Q&A, screenshots, and dual verification paths (B).

**Architecture:** Static single-page site under `tutorial/` with CSS + minimal JS for nav highlight and FAQ accordion. Screenshots live in `tutorial/assets/`.

**Tech Stack:** HTML5, CSS3, vanilla JS, Google Fonts (Syne, DM Sans, JetBrains Mono)

## Global Constraints

- Strategy B: AV1 target + H.264 fallback path documented  
- No build tooling; open `tutorial/index.html` in browser  
- Include all seven user screenshots with captions  
- Dark control-room visual; teal accent; amber warnings; no purple gradient / cream serif look  
- Do not modify ZLM or OBS binaries

---

### Task 1: Spec + assets

- [x] Write design spec under `docs/superpowers/specs/`
- [x] Copy/rename screenshots into `tutorial/assets/`

### Task 2: Tutorial page shell + styles

- [x] Create `tutorial/index.html` with IA sections from spec
- [x] Create `tutorial/styles.css` (layout, hero, steps, figure frames, FAQ)
- [x] Create `tutorial/app.js` (scroll spy, accordion, mobile nav)

### Task 3: Content completeness

- [x] Six Q&A conclusions + protocol section + Path A/B checklists
- [x] Embed all seven images with captions
- [x] Open HTML locally to smoke-check layout

### Task 4: Done criteria

- [x] User can open `tutorial/index.html` and follow steps without missing answers to Q1–Q6
