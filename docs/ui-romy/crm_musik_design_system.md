---
name: "CRM Musik — Back-Office Design System"
description: "High-contrast, light-theme SaaS admin design system for an Indonesian music streaming CRM back-office, optimized for classroom projector legibility."
---

## Overview

CRM Musik is an internal back-office web application for CRM staff at an Indonesian music streaming company. Styled after the floating 3-column **radiant-style** workspace, the interface uses a warm deep charcoal base (`#12100E`) paired with translucent frosted espresso glass panels (`#221F1C` with backdrop blur), soft rounded corners, subtle `1px` borders, and high-contrast typography so every table cell, status badge, and monospace identifier reads clearly on a classroom projector.

All UI copy is written in clear, direct Indonesian. Primary blue (`#2563EB`) anchors primary action buttons, vibrant magenta (`#DB2777`) highlights the contextual alert/promo card, and luminous semantic colors communicate subscription and integration health at a glance.

## Colors

The palette is built on a warm deep charcoal base (`#12100E`) with floating elevated panels (`#221F1C` and `#2E2A26`) for comfortable contrast and clear spatial separation. Primary blue (`#2563EB`) is used for primary actions, while vibrant magenta (`#DB2777`) powers the bottom-right contextual alert card. Status hues are strictly semantic: bright green for `aktif` and online integrations, amber for `menunggu_bayar`, coral red for `ditangguhkan` / errors / offline integrations, and neutral stone gray for `berhenti`.

```yaml
colors:
  primary: "#2563EB"
  on-primary: "#FFFFFF"
  primary-subtle: "#1E293B"
  on-primary-subtle: "#60A5FA"
  radiant: "#DB2777"
  on-radiant: "#FFFFFF"
  surface: "#12100E"
  on-surface: "#FAF8F5"
  surface-card: "#221F1C"
  on-surface-card: "#FAF8F5"
  surface-subtle: "#2E2A26"
  on-surface-subtle: "#E7E5E4"
  on-surface-muted: "#A8A29E"
  border: "#38332E"
  border-strong: "#4A443E"
  status-active-bg: "#052E16"
  status-active-text: "#4ADE80"
  status-active-dot: "#22C55E"
  status-pending-bg: "#451A03"
  status-pending-text: "#FBBF24"
  status-pending-dot: "#F59E0B"
  status-pending-row: "#261E14"
  status-error-bg: "#450A0A"
  status-error-text: "#FCA5A5"
  status-error-dot: "#EF4444"
  status-stopped-bg: "#2E2A26"
  status-stopped-text: "#D6D3D1"
  status-stopped-dot: "#A8A29E"
  terminal-bg: "#1A1715"
  terminal-header: "#26221E"
  terminal-text: "#F5F5F4"
  terminal-muted: "#A8A29E"
  terminal-success: "#4ADE80"
  terminal-error: "#F87171"
  terminal-border: "#38332E"
```

## Typography

**Inter** is used for all interface headings, navigation, labels, and table data to guarantee clean legibility at 1440px and on projectors. **JetBrains Mono** is used for customer, subscription, and invoice IDs (`CUST-0031`, `SUB-0031`, `INV-2026-0001`), timestamps, and the collapsible `Log API` terminal panel. Numeric metrics and monetary amounts use `tabular-nums` for vertical alignment.

```yaml
typography:
  metric-lg:
    fontFamily: "Inter"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.5px
  headline-lg:
    fontFamily: "Inter"
    fontSize: 22px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: -0.3px
  headline-md:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: -0.2px
  headline-sm:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  body-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0px
  label-md:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  label-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.1px
  mono-md:
    fontFamily: "JetBrains Mono"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  mono-sm:
    fontFamily: "JetBrains Mono"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0px
```

## Layout & Spacing

The application targets a **1440px Desktop** viewport with a persistent 240px left sidebar, a 56px top status bar, a spacious main content area with 24px–32px padding, and a collapsible dark terminal `Log API` dock anchored at the bottom of the workspace. Spacing follows a strict 4px/8px grid.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  section: 32px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy relies on **subtle glassmorphism**—translucent surfaces (`bg-surface-card/75`, `bg-surface/65`) paired with `backdrop-blur-xl` / `backdrop-blur-md`, soft `1px` borders (`border/70`), a faint inner specular rim (`ring-1 ring-inset ring-on-surface/10`), and soft ambient shadows over a warm charcoal canvas with subtle radial depth.

## Shapes

Floating panels use soft `20px` (`lg`) and `28px` (`xl`) rounded corners, inner cards and tables use `14px` (`md`) to `20px` (`lg`), buttons and inputs use `12px` (`DEFAULT`) or `9999px` (`full`), and filter chips/pills use `9999px` (`full`).

```yaml
rounded:
  sm: 8px
  DEFAULT: 12px
  md: 14px
  lg: 20px
  xl: 28px
  full: 9999px
```

## Motion & Micro-interaction

Transitions are brisk and functional—hover and focus states resolve in 100ms, while the right-side registration drawer and collapsible `Log API` panel transition in 200ms with an ease-out curve. Nothing animates decoratively or loops.

```yaml
motion:
  state-change:
    duration: 100ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Bahasa Indonesia:** 100% of UI labels, headings, table headers, status badges, buttons, form fields, and warnings are written in Indonesian.
- **Tone:** Direct, operational, and unambiguous for CRM staff (e.g., `Daftar langganan`, `Buat tagihan bulanan`, `Kirim ulang`, `Keuangan tidak dapat dihubungi`).
- **Identifiers & Currency:** IDs use uppercase monospace codes (`CUST-0031`, `PLAN-FAM`, `INV-2026-0001`). Currency uses Indonesian Rupiah format (`Rp0`, `Rp86.990`) without trailing decimals.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Drawer** → `@components/drawer.html` — `drawer-left`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`
