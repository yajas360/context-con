# UI/UX Design Brief — Trail

**Product:** Trail — Shared-Memory Account Takeover Detector  
**Audience:** Fraud/SOC Analysts, Risk Auditors, Policy Leads, Hackathon Judges  
**Design Archetype:** Precision Threat-Intelligence & Fintech Operations Console

---

## 1. Visual Aesthetic & Overall Feel

Trail should feel **calm, forensic, high-contrast, and unmistakable in its hierarchy**—like a modern financial-crime command center (inspired by Stripe Radar, Linear, and Datadog Security).

- **High-Signal / Low-Noise:** Analysts only see risk signals and correlated trails, never noisy raw login dumps. Whitespace and crisp `1px` borders separate dense forensic data without clutter.
- **Forensic Traceability:** Every score, stage, and decision must visually point back to its evidence (which agent fired, which shared-memory datapack was read/written, and which playbook rule triggered).
- **Dark-Mode-First Ops Theme:** Reduces analyst eye fatigue and makes risk severities, graph edges, and live simulator pulses pop immediately. (A clean high-contrast light mode can share semantic tokens if needed for compliance exports.)

---

## 2. Color Palette

### 2.1 Surfaces & Neutrals (Dark Ops Theme)
| Token | Hex | Usage |
| :--- | :--- | :--- |
| `--bg-canvas` | `#090D16` | Main application background |
| `--bg-surface` | `#111827` | Cards, panels, tables, navigation sidebar |
| `--bg-elevated` | `#1A2234` | Drawers, modals, hover rows, Copilot trace panel |
| `--border-subtle` | `#1F2937` | Hairline `1px` dividers and card outlines |
| `--border-focus` | `#3B82F6` | Active selections and keyboard focus rings |
| `--text-primary` | `#F9FAFB` | Headings, account IDs, primary metrics |
| `--text-secondary` | `#9CA3AF` | Metadata, timestamps, axis labels |
| `--text-muted` | `#6B7280` | Disabled labels, empty-state hints |

### 2.2 Semantic Risk & Decision Colors
| Meaning | Token | Hex | Usage |
| :--- | :--- | :--- | :--- |
| **Block / Critical Takeover** | `--risk-critical` | `#EF4444` | `block` badge, `draining_imminent` stage, confirmed fraud node |
| **Challenge / High Risk** | `--risk-high` | `#F59E0B` | `challenge` badge, `takeover_in_progress`, ring-propagated neighbor warning |
| **Watch / Recon** | `--risk-medium` | `#EAB308` | `recon` stage, single-channel anomaly |
| **Allow / Benign** | `--risk-safe` | `#10B981` | `allow` badge, cleared false positive, normal cluster |
| **Confirmed Patterns Accent** | `--memory-confirmed` | `#8B5CF6` | Persistent `confirmed_patterns` datapack tags & "seen before" hits |
| **Raw Signals Accent** | `--memory-raw` | `#06B6D4` | Ephemeral `raw_signals` TTL tags & live agent event pulses |
| **Primary Interactive** | `--accent-primary` | `#3B82F6` | Primary buttons, active nav item, simulator Run action |

---

## 3. Typography

- **Primary UI Sans-Serif:** `Inter` (`400`, `500`, `600`, `700`) — ultra-legible at small table sizes (`12px–14px`).
- **Forensic Monospace:** `JetBrains Mono` (`400`, `500`, `600`) — mandatory for `account_id`, `signal_id`, IP/ASN, device fingerprints (`fp_9a8b7c`), playbook IDs (`PB-ATO-004`), timestamps, and numeric risk scores (`0.89`). Use `tabular-nums` on all scores and tables so live updates never jitter.

| Role | Size / Line Height | Weight |
| :--- | :--- | :--- |
| Page Title | `20px / 28px` | `600` |
| Section Header | `15px / 22px` | `600` |
| KPI Metric Value | `28px / 34px` (`tabular-nums`) | `700` |
| Body / Trace Reason | `14px / 20px` | `400` |
| Table Cell / Badge / Chip | `12px / 16px` | `500` |

---

## 4. Layout & Spatial Architecture

- **Persistent Left Navigation Rail (`220px`, collapsible to `64px`):**
  1. Threat Overview (Alert Queue)
  2. Trail Investigator
  3. Fraud Rings (Graph)
  4. Shared Memory (Raw vs. Confirmed)
  5. Playbooks & Rules
  6. Attack Simulator
- **Persistent Top Utility Bar (`56px`):**
  - Live Stream status pill (`Connected • WS` with subtle cyan pulse)
  - Quick Scenario Launcher dropdown (`Run ATO Trail`, `Run Fraud Ring`) for instant demos
  - Global search (`account_id`, `device_fingerprint`, `IP`, `payee_id`)
- **Workspace Grid:** 12-column responsive layout (`16px` gap, `24px` page padding). Investigator view splits into **Left/Center Chronological Trail (`65%`)** + **Right Analyst Copilot Drawer (`35%`)**.

---

## 5. Key Component & Visualization Style

1. **Cross-Channel Trail Timeline:**
   - Vertical stepped timeline grouped by time deltas (`+2m`, `+6m`, `+14m`).
   - Each node displays a distinct channel icon + color pill (`Login`, `Device`, `Support/Reset`, `Transaction`, `Correlator`, `Step-Up`), entity chips in monospace, and a `Read` / `Write` memory tag (`raw_signals` TTL countdown vs. `confirmed_patterns` match).
2. **Explainability Banner (Step-Up Decision Card):**
   - Pinned at the top of every flagged account: shows large `BLOCK` / `CHALLENGE` / `ALLOW` pill, `trail_score` gauge (`0.00–1.00`), matched `playbook_rule_id`, and the full regulator-ready reason sentence in high-contrast text.
3. **Fraud Ring Graph Styling:**
   - Dark canvas (`#090D16`) with subtle dot grid.
   - **Account Nodes:** Circles colored by risk state (`#EF4444` confirmed, `#F59E0B` propagated neighbor, `#6B7280` unflagged); outer purple ring (`#8B5CF6`) when matched in `confirmed_patterns`.
   - **Shared Link Edges:** Styled by link type (`device_fingerprint`, `ip_address`, `payee_id`, `contact_detail`) with hover tooltip showing shared entity ID.
   - **Propagation Pulse:** When an analyst confirms a node, an animated ripple highlights 1-hop/2-hop neighbors whose scores update.
4. **Dual-Datapack Side-by-Side Indicator:**
   - `Raw Signals` always shows a live TTL countdown chip (e.g., `TTL 23h 41m`) in cyan (`#06B6D4`).
   - `Confirmed Patterns` shows a lock/shield icon in purple (`#8B5CF6`) labeled `Verified • Persistent` to reinforce zero pollution from unconfirmed alerts.

---

## 6. Accessibility & Interaction Polish
- Never rely on color alone: pair every risk color with an explicit label (`BLOCK`, `CHALLENGE`, `ALLOW`) and icon.
- Maintain WCAG AA contrast (`>= 4.5:1`) on all text over `#111827` and `#1A2234`.
- Keyboard shortcuts: `/` focuses global search, `J`/`K` navigates alert queue rows, `C` opens the Copilot confirmation modal.
