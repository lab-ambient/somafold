---
name: Somafold
description: A quiet catalog of personal health evidence
colors:
  accent: "#263eac"
  accent-hover: "#1a2e91"
  paper: "#f8f8f4"
  surface: "#fff"
  ink: "#202c3b"
  muted: "#5b6573"
  line: "#dfe2e5"
  evidence: "#edf1fa"
  danger: "#a23327"
  focus: "#8197e6"
typography:
  display:
    fontFamily: "Instrument, serif"
    fontSize: "96px"
    fontWeight: 500
    lineHeight: 0.98
    letterSpacing: "-0.025em"
  editorial-headline:
    fontFamily: "Instrument, serif"
    fontSize: "54px"
    fontWeight: 400
    lineHeight: 1.12
    letterSpacing: "-0.025em"
  workspace-headline:
    fontFamily: "Instrument, serif"
    fontSize: "48px"
    fontWeight: 500
    lineHeight: 1.12
    letterSpacing: "-0.025em"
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
  control: "8px"
  surface: "14px"
  editorial: "16px"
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

**Creative North Star: "The Personal Evidence Catalog"**

A natural-history catalog translated into a personal health workspace: warm paper, midnight ink, editorial serif statements and precise operational text. Records, provenance and comparisons provide the visual substance.

The public site uses generous editorial spacing; the workspace uses compact navigation, ruled metrics and practical forms. This document records the implemented code-led direction, not a user-approved visual comp. Sources are src/somafold/web/style.css and src/somafold/site/site.css with their HTML.

**Key Characteristics:**
- Warm paper and restrained cobalt
- Editorial serif paired with operational sans serif
- Ruled ledgers and inspectable evidence
- Flat surfaces with soft corners

## Colors

### Primary
Cobalt (`accent`) marks actions, selected controls and the emphasized phrase in the public headline. `accent-hover` deepens the primary action on hover.

### Neutral
Warm `paper` holds the page; white `surface` holds forms and records. Midnight `ink` carries text, `muted` carries supporting copy and `line` divides records. Pale `evidence` groups the interactive public example.

### Semantic
`danger` identifies deletion actions. `focus` supplies the keyboard outline.

**The Signal Rule.** Use cobalt for primary actions, selected states and editorial emphasis; use ink for ordinary content.

## Typography

Instrument is the local CSS family alias for Instrument Serif. Manrope is locally loaded at weights 200–800. Serif statements contrast with compact sans-serif controls; monospace is limited to raw records and code.

The frontmatter records desktop roles. The public display drops to (78px) at (900px) and (64px) at (620px). Editorial section headings drop from their desktop role to (43px), then (42px). Workspace page titles drop to (37px) at (680px). Body paragraphs have a general maximum of (70ch); the public introduction uses (18px) text with (1.75) leading and (35ch) width. Metrics use (29px), weight (650) and tabular numerals; mobile metrics use (25px).

Instrument has only a regular face loaded and font synthesis is disabled. The code requests weight (500) for some headings; this is a source declaration, not an additional shipped font weight.

**The Two Voices Rule.** Use Instrument Serif for editorial statements and Manrope for operations, labels and data.

## Layout

Public content is centered at a maximum width of (1280px), with (40px) horizontal padding, reducing to (25px) and (20px). Editorial blocks alternate split introductions, ruled lists and wide evidence surfaces. The evidence grid uses (1.6fr 1fr); it stacks on small screens. Public breakpoints are (900px) and (620px).

The workspace uses a (228px) sticky sidebar and a main area capped at (1390px). At (1080px), the sidebar becomes (190px) and paired panels stack. At (680px), navigation becomes a wrapping row with all destinations visible and page padding becomes (26px 20px 40px). Metric columns have a (195px) minimum and become two columns on mobile. Tables scroll inside their own container.

**The Ruled Evidence Rule.** Separate records and comparisons with fine rules and aligned values so the source remains inspectable.

## Elevation & Depth

Ordinary panels are flat, using white or tinted fills and thin rules. The fixed status toast alone uses a soft shadow (`0 8px 26px #14243626`). Dialogs use a translucent ink backdrop (`#15233d70`) with a fine border. The public architecture block is a dark tonal inversion, not an elevated card.

## Shapes

Controls use compact soft corners; panels use wider soft corners. Site action links use (7px) corners. Pills belong to status tags and example-state controls. Record tables and editorial ledgers remain linear and ruled. The logo's folded form is a brand asset, not a generic panel shape.

## Components

### Buttons
Primary buttons use cobalt and white; secondary buttons use transparent fill with a fine cool border. Quiet buttons remove the visible border and use muted text. Destructive buttons use the danger color with a warm border. Standard buttons have a minimum height of (43px), with background and border transitions of (.18s ease). Disabled buttons use (.5) opacity and a waiting cursor. Keyboard focus is a (3px) outline offset by (3px).

### Inputs / Fields
White inputs use a cool (1px) border, control corners and (11px 12px) padding. Labels use the label role. Textareas use monospace text and vertical resizing. Selects have a minimum height of (44px). Fields retain the shared keyboard outline.

### Chips
Tags are transparent outlined pills; they communicate context rather than interactivity. Public example buttons share the pill silhouette and use solid cobalt when `aria-pressed` is true.

### Cards / Containers
Workspace surfaces use a (1px) line border and surface corners, with (27px) padding reduced to (20px) on mobile. The public evidence block uses a pale fill and editorial corners; its chart is paired with a ruled source ledger.

### Navigation
Workspace links use compact Manrope labels, soft corners and inline outline SVGs. The current page uses cobalt on a pale blue fill; hover uses a subtle neutral fill. Public navigation is text-led and underlines on hover. Mobile workspace navigation wraps all destinations with (12px) labels and a (40px) minimum link height. Public navigation wraps; guide navigation scrolls.

### Evidence and records
Metric strips and tables use tabular numerals and thin separators. Charts compute their geometry from container width, retain (12px) axis labels and show explicit units; they do not shrink a fixed desktop viewBox. Public example charts transition bar height and position over (.4s) using `cubic-bezier(.16,1,.3,1)` and fill over (.2s ease). The shared reduced-motion rule disables transitions and animation. Context, synthetic-data labeling and provenance remain next to the visualization.

## Do's and Don'ts

### Do:
- Do preserve visible source, method and uncertainty beside comparisons.
- Do use tabular numerals for metrics and record tables.
- Do keep keyboard focus visible and respect reduced motion.

### Don't:
- Don't imply missing observations are measured values.
- Don't replace the operational text face with the editorial serif.
- Don't apply the toast shadow to ordinary content surfaces.
