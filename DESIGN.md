---
name: Somafold
description: Precise and approachable personal health evidence
colors:
  accent: "#43596b"
  accent-hover: "#2d4151"
  paper: "#f8f8f5"
  surface: "#fff"
  ink: "#222a30"
  muted: "#616b73"
  line: "#d8dde0"
  evidence: "#edf0f2"
  danger: "#a23327"
  focus: "#a3483d"
typography:
  display:
    fontFamily: "Manrope, sans-serif"
    fontSize: "clamp(46px, 4.8vw, 70px)"
    fontWeight: 500
    lineHeight: 1.13
    letterSpacing: "-0.04em"
  editorial-headline:
    fontFamily: "Manrope, sans-serif"
    fontSize: "clamp(32px, 3.4vw, 48px)"
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: "-0.035em"
  workspace-headline:
    fontFamily: "Manrope, sans-serif"
    fontSize: "40px"
    fontWeight: 500
    lineHeight: 1.15
    letterSpacing: "-0.04em"
  body:
    fontFamily: "Manrope, sans-serif"
    fontSize: "14px"
    lineHeight: 1.6
  label:
    fontFamily: "Manrope, sans-serif"
    fontSize: "12px"
    fontWeight: 650
    lineHeight: 1.6
rounded:
  control: "5px"
  surface: "10px"
  editorial: "0px"
  pill: "30px"
spacing:
  compact: "12px"
  standard: "20px"
  section: "24px"
  generous: "40px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.surface}"
    rounded: "{rounded.control}"
    padding: "10px 16px"
  button-secondary:
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "10px 16px"
  button-quiet:
    textColor: "{colors.muted}"
    rounded: "{rounded.control}"
    padding: "10px 16px"
  button-danger:
    textColor: "{colors.danger}"
    rounded: "{rounded.control}"
    padding: "10px 16px"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "11px 12px"
  surface:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.surface}"
    padding: "27px"
  tag:
    rounded: "{rounded.pill}"
    padding: "5px 10px"
---

# Design System: Somafold

## Overview

**Creative North Star: "Independent Evidence, Precisely Connected"**

Somafold shares Kerneloom’s porcelain, graphite, slate and Manrope family while retaining its own folded-S identity. Fine line geometry, generous space and quiet controls make independent health evidence approachable and precise.

The public site uses open compositions and an unboxed source-alignment illustration. The workspace uses ruled metrics, white record surfaces and practical forms. This document records the final cascade in src/somafold/web/style.css and src/somafold/site/site.css, together with their HTML and SVG assets.

**Key Characteristics:**
- Porcelain fields, graphite text and restrained slate actions
- One Manrope family for statements, controls and data
- Fine rules and traceable evidence
- Flat surfaces and small control corners

## Colors

### Primary
Slate (`accent`) identifies actions, selected controls and headline emphasis; `accent-hover` deepens primary actions.

### Neutral
Porcelain (`paper`) holds the page. White (`surface`) holds forms and records. Graphite (`ink`) carries text; `muted` carries supporting copy and `line` divides records. The cool pale `evidence` fill groups comparisons. Architecture and toast surfaces use dark slate (#232e38).

### Semantic
`danger` identifies deletion. The warm `focus` outline also distinguishes one source group in the alignment illustration, not as a second action color.

**The Signal Rule.** Use slate for actions, selected states and headline emphasis; graphite carries ordinary content.

## Typography

Manrope is locally loaded at weights (200–800), with sans-serif fallback and font synthesis disabled. Display headings use weight (500); the wordmark uses (600). Legacy Instrument font files remain bundled, but no active font-face loads them.

The frontmatter records desktop roles. Public display becomes (50px) at (1050px), then clamp(42px, 9vw, 60px) at (760px). Section headings become (34px) at (760px); workspace titles become (30px) at (680px). Public introductory text uses (18px), (1.75) leading and (43ch) width, reducing to (16px) on mobile. Body paragraphs generally stop at (70ch). Metrics use (29px), weight (650) and tabular numerals, reducing to (25px) on mobile. Supporting captions are generally (11–12px).

**The One Family Rule.** Use Manrope for display and operational text; reserve monospace for raw records and code.

## Layout

Public content is centered at (1440px) maximum width with (60px) side padding, reducing to (32px) at (1050px) and (22px) at (760px). The desktop header is (96px) high. The hero uses equal columns with a (65px) gap; below (760px) it stacks with a (48px) gap. Public sections commonly use (84px) separation. Evidence uses a (1.6fr 1fr) grid that stacks at (620px); its pale field reaches viewport edges below (760px). Earlier (900px) and (620px) rules remain active where later overrides do not replace them.

The workspace has a (228px) sticky sidebar and a main area capped at (1390px). At (1080px), the sidebar becomes (190px) and paired panels stack. At (680px), navigation wraps with all destinations visible and page padding becomes (26px 20px 40px). Metric columns have a (195px) minimum and become two columns on mobile. Tables scroll inside their own container.

**The Ruled Evidence Rule.** Separate records and comparisons with fine rules and aligned values so the source remains inspectable.

## Elevation & Depth

White and pale fills, thin rules and dark tonal inversion establish hierarchy. The toast explicitly has no shadow. Dialogs retain a translucent backdrop (#15233d70), fine border and (14px) corners.

**The Flat Surface Rule.** Use tonal contrast and fine borders for hierarchy; ordinary surfaces and status messages do not need shadows.

## Shapes

Controls use (5px) corners, workspace surfaces and architecture use (10px), and the public evidence field is square. Evidence selection buttons use (4px); source-alignment buttons use (3px) within a (5px) group. Context tags retain (30px) pill corners. The folded-S mark uses two rounded, parallel slate paths with (2px) strokes in a (40 × 40) SVG. Public footer signatures display it at (32 × 32px) beside the wordmark. It is a brand asset, not a panel shape.

## Components

### Buttons
Primary buttons use slate and white; secondary buttons use transparent fill and a cool border. Quiet buttons remove the visible border and use muted text. Destructive buttons use danger text and a warm border. Standard buttons have (10px 16px) padding, a (43px) minimum height and (.18s ease) background/border transitions. Public action links use (13px 20px) padding and a (52px) minimum height. Disabled buttons use (.5) opacity and a waiting cursor. Shared keyboard focus is a (3px) warm outline offset by (3px).

### Inputs / Fields
White fields use a (1px) cool border, control corners and (11px 12px) padding. Labels use the label role. Textareas use monospace and vertical resizing; selects have a (44px) minimum height. Fields retain the shared focus outline.

### Chips and selection controls
Context tags are outlined pills. Evidence buttons are small rectangles with slate fill and white text when pressed. Source-alignment controls form a bordered segmented group and expose selection through aria-pressed.

### Cards / Containers
Workspace surfaces use a (1px) line border and (27px) padding, reduced to (20px) on mobile. The public evidence field uses pale fill and square corners; its chart is paired with a ruled source ledger.

### Navigation
Workspace links use Manrope, (8px) corners and outline SVGs. Active links use deep slate (#2d4151) on a pale neutral fill (#e6ebee); hover uses a subtle neutral fill. Mobile workspace navigation wraps with (12px) labels and (40px) minimum link height. Public navigation is text-led, underlines on hover and moves below the wordmark on mobile.

### Brand signature
The lower-left signature pairs the folded-S asset with a (24px), weight (600) wordmark and a (10px) gap. Home, guide and research walkthrough use the same footer signature and links. The desktop workspace places it below a fine rule at the bottom of the sidebar. At (680px) and below, that sidebar signature is hidden and a separate signature follows the workspace content with (24px 20px) padding. This preserves a lower-page brand anchor without fixing it over evidence or controls.

### Evidence and source geometry
Metrics and tables use tabular numerals and thin separators. Shared evidence charts show labeled units, a zero-based scale and a dashed baseline only when one is supplied. Missing calendar days retain their place and show an outlined marker with “No record”, never a zero-valued observation. A ruled inspector reports the selected value, baseline difference or correction context. Pointer, focus and click inspect observations; Left/Right, Home/End and Enter/Space support keyboard inspection. The inspector stacks on mobile. The source illustration morphs paths over (850ms) with quartic ease-out and resolves immediately under reduced motion. Shared reduced-motion CSS disables transitions and animation. Its three source groups pass through a shared-format region into traceable evidence; the diagram is conceptual, not a health measurement. Architecture connectors show the flow between layers. The public research walkthrough uses a stepped sleep-stage profile with elapsed time, gaps for unsupported stages, and dashed original segments beside corrections. Keep synthetic-data labels, units, context and provenance beside visualizations.

## Do's and Don'ts

### Do:
- Do preserve visible source, method and uncertainty beside comparisons.
- Do use tabular numerals for metrics and record tables.
- Do keep keyboard focus visible and respect reduced motion.
- Do keep the folded-S mark distinct from Kerneloom’s woven identity.

### Don't:
- Don't imply missing observations are measured values.
- Don't restore the superseded serif and cobalt identity.
- Don't add decorative elevation to ordinary content surfaces.
