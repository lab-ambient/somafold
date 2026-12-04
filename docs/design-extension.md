# Research walkthrough and workspace extension

## Overview

This is an ordinary extension of the incumbent Somafold system, not a new visual world. `PRODUCT.md`, `DESIGN.md` and `.impeccable/design.json` remain the design authority. This documentation pass does not replace or regenerate them. No visual comp was supplied or generated; implementation and rendered screenshots are the evidence.

The extension preserves the Kerneloom-family Manrope typography, porcelain field, graphite text, slate actions, fine rules and Somafold folded-S mark. It adds a public research walkthrough, an empty-workspace onboarding panel and an optional private personal-study panel. The study implementation remains in the private sibling repository.

## Colors

The walkthrough inherits the existing workspace and site styles before applying `src/somafold/site/demo.css`. It uses incumbent muted text, line and surface roles. Its error panel has local warm semantic colors; these are not a new brand accent or a replacement token palette.

## Typography

Manrope remains the shared display, control and operational family. The walkthrough uses a responsive headline and tabular summary values. Source identifiers and hashes remain readable evidence rather than decorative typography.

## Layout

The public walkthrough pairs correction instructions with a white explanation surface and places a ruled record table below. At the existing 760px site breakpoint, the summary and correction columns stack and the toolbar wraps. The table retains horizontal scrolling inside its own overflow container; clipped offscreen columns are accessible by scrolling rather than by shrinking text. The provenance hash wraps. Workspace onboarding and private study fields reuse the incumbent responsive workspace layout.

## Elevation & Depth

Porcelain, pale evidence fill, white surfaces and fine borders establish hierarchy. These extensions do not introduce decorative elevation.

## Shapes

Existing control and surface corners, text-led links and the folded-S asset remain in use. The extension does not turn the mark into a new panel motif.

## Components

### Public research walkthrough

Implementation evidence: `src/somafold/site/demo.html`, `demo.css`, `demo.js` and `demo-data.json`. The page starts with an explicit public-research boundary. Content appears after the dataset loads; a load failure exposes an alert with retry guidance. Recording selection, filters and 20-row pagination expose the currently inspected records. Empty filters say “No matching annotations”; unavailable pagination controls are disabled.

Corrections are in-memory only. “Mark as awake”, “Restore original” and “Reset corrections” describe the action explicitly; the original stage remains beside the current interpretation. Live explanation and total-change text explain the recalculation. Two nights show “Not enough history” rather than an invented baseline or score.

The bundled source is **Sleep-EDF Expanded 1.0.0**, from <https://physionet.org/content/sleep-edfx/1.0.0/>, licensed **ODC-By-1.0**. Attribution in the payload is: “Contains information from Sleep-EDF Expanded, made available under the Open Data Commons Attribution License (ODC-By).” The bundled citation is Kemp et al., *Analysis of a sleep-dependent neuronal feedback loop*, IEEE Transactions on Biomedical Engineering 47(9):1185–1194 (2000), DOI:10.1109/10.867928. This records the local payload's provenance, not a new external verification.

| Recording | Bundled source SHA-256 |
| --- | --- |
| SC4001EC-Hypnogram | `a4cf67694ade1b52a0ddd06d5817fd45d2d3e8bac5302f640f3e9cfbbf12a996` |
| SC4002EC-Hypnogram | `76e8457a67eaaaa62c7f6cc6e098fbe1c0a9c3fa02fa90ea01460aa481d71e82` |

These are expert sleep-stage annotations, not synthetic fixtures or AI predictions. Elapsed recording time replaces dates; demographic headers are omitted. Sleep duration sums stages 1–4 and REM; wake, movement and unscored intervals are excluded. The source disclosure retains attribution, calculation, recording identity and hash.

### Initial-state onboarding and consent

Implementation evidence: `src/somafold/web/index.html` and `app.js`. With no records or processed metrics, onboarding explains three steps: create a source, preview and confirm an import, then inspect evidence and choose an action. Its next action changes from connecting a source to importing records when an active source exists. Once records exist, the onboarding panel is hidden. The public demo remains separate from personal data.

Source creation does not itself import records. The existing import workflow previews and validates before exposing the commit control; unsupported records and validation issues remain visible. Native device permission acceptance is a separate on-device workflow and is not established by these screenshots.

### Private personal-study panel

Implementation evidence in the private sibling: `src/somafold_personal/app.py` and `src/somafold_personal/web/product.js`. The owner chooses a change, outcome, start date and 7- or 14-day duration. Submission disables its button while pending, then reports success or an error. Saving a plan leads to “Review and confirm” in Reflections & actions; it does not imply consent to an already active action. Existing action labels distinguish awaiting confirmation, confirmed and review/reconfirmation states.

Study rows show their status, dates, baseline and study recorded-day counts, synthetic labels when applicable, and limitations alongside available comparisons. The empty state asks for a metric already recorded. Missing days remain missing. Plans and records participate in core export and deletion workflows. Before/after comparisons do not establish cause; this UI makes no medical, diagnostic, treatment or predictive claims.

### Rendered evidence and limits

Reviewed captures supplied in the private sibling's `docs/screenshots/`: `public-demo-desktop.png`, `public-demo-mobile.png`, `onboarding-desktop.png`, `onboarding-mobile.png`, `study-mobile.png` and `desktop.png`. The demo desktop capture shows the second recording and a later table page. The onboarding captures show an empty workspace. The study captures show a saved synthetic plan awaiting confirmation with zero recorded study days. These are implementation captures, not comps, production usage evidence or clinical validation.

The mobile demo capture is a scrolled crop and includes a repeated correction heading near its lower edge; that image alone cannot establish the full-page layout or the cause of the repetition. No visual repair is inferred from that artifact. The preexisting workspace “Personal baseline” tag retains a blue treatment outside the principal slate action palette, visible in desktop captures. This is reported as incumbent drift, not adopted as a new extension token, and was not changed in this documentation pass.

## Do's and Don'ts

- Keep source, method, original interpretation and correction consequences inspectable.
- Keep consent stages and action state explicit; a saved plan is awaiting confirmation.
- Preserve mobile table scrolling and readable labels.
- Distinguish public research annotations, private synthetic examples and personal observations.
- Do not infer causation, predictive performance or medical benefit from the displayed comparisons.
- Do not rewrite incumbent design tokens or the sidecar as part of this ordinary extension.


## Brand and evidence refinement — 2026-12-04

This narrow follow-up preserves the incumbent palette, typography and tokens. `DESIGN.md` now records the refined two-path folded-S mark, shared lower-left brand signature and evidence geometry. The existing sidecar contains no brand asset or evidence-chart component entry; its tokens and unrelated component examples remain unchanged.

Home, guide and research walkthrough share identical footer content. The desktop workspace anchors its signature below the sidebar navigation; on mobile, a separate signature follows the content. The source illustration now groups records through a labeled shared-format region, with traceable endpoints. Architecture connectors clarify flow between layers.

The shared chart implementation adds units, scale, a conditional baseline, missing-day markers and an inspection readout. Missing calendar days remain missing rather than becoming zeros. Keyboard focus and Left/Right, Home/End and Enter/Space allow inspection alongside pointer interaction. The research walkthrough renders the bundled public sleep annotations as a stepped profile, preserving unsupported-stage gaps and showing corrected segments alongside dashed originals. These are evidence displays, not new predictive or clinical claims.

Implementation evidence: `src/somafold/web/mark.svg`, `style.css`, `charts.js`, `src/somafold/site/site.js`, `demo.js`, the three public-page footers and the architecture markup. Fresh rendered evidence is held in the private sibling’s `docs/screenshots/`: `website-desktop.png`, `footer-home.png`, `footer-guide.png`, `footer-demo.png`, `desktop.png` and `mobile-evidence.png`. These files are implementation captures, not design comps.

The finish reviewer’s disposition for this bounded logo and visualization pass is **ship**, with no material fixes requested. That disposition concerns the reviewed surfaces and interactions; it is not a complete accessibility audit. Unrelated incumbent design drift was not repaired or promoted into new tokens.
