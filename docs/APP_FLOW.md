# Application Flow & Interaction Specification — Trail

**Product:** Trail — Shared-Memory Account Takeover Detector  
**Scope:** End-to-end phases, navigation map, and exact UI behavior for every user action/button click.

---

## 1. High-Level Application Phases

| Phase | Purpose | Primary View |
| :--- | :--- | :--- |
| **Phase 1: Triage & Monitoring** | Monitor live incoming channel signals, Correlator scores, and Step-up decisions | `/overview` (Threat Overview) |
| **Phase 2: Deep Investigation** | Inspect an account's cross-channel sequence, memory reads/writes, and Copilot trace | `/accounts/[accountId]` (Trail Investigator) |
| **Phase 3: Ring Discovery & Propagation** | Explore linked account communities and propagate confirmed fraud labels to neighbors | `/fraud-rings` (Fraud Ring Graph) |
| **Phase 4: Memory & Policy Audit** | Inspect `raw_signals` (TTL) vs. `confirmed_patterns`, and tune `playbooks/` rules | `/memory` & `/playbooks` |
| **Phase 5: Attack Simulation (Demo/QA)** | Replay multi-step ATO or fraud ring scenarios and watch agents react live | `/simulator` (or Topbar Quick Runner) |

---

## 2. Primary Navigation Map

```text
Left Sidebar Navigation
 ├── Threat Overview (/overview)
 │     └── Click Account Row ──► Trail Investigator (/accounts/[accountId])
 │           ├── Click "View Ring" ──► Fraud Ring Graph (/fraud-rings?highlight=ringId)
 │           └── Click "Playbook PB-..." ──► Playbooks & Rules (/playbooks?rule=PB-...)
 ├── Fraud Rings (/fraud-rings)
 │     └── Click Account Node ──► Inspector Side Card ──► "Open Trail" / "Confirm Ring"
 ├── Shared Memory (/memory)
 │     ├── Tab 1: Raw Signals (TTL Window)
 │     └── Tab 2: Confirmed Patterns (Persistent)
 ├── Playbooks & Rules (/playbooks)
 └── Attack Simulator (/simulator)
```

---

## 3. Detailed Button-by-Button & Screen Interactions

### Screen 1: Threat Overview (`/overview`)
- **Initial Interface:**
  - Top KPI strip: `Active Raw Signals`, `Confirmed Patterns`, `Blocked Accounts`, `Challenged Accounts`, `Detected Rings`.
  - Filter bar (`Decision: All / Block / Challenge / Allow`, `Stage`, `Ring Linked Only`, search box).
  - Real-time Account Risk Queue table (`Account ID`, `Channels Fired`, `Trail Score`, `Stage`, `Step-Up Decision`, `Ring ID`, `Updated`).
- **Interactions:**
  1. **User clicks a filter pill (e.g., `Block`):** Table filters immediately via client state / `GET /api/accounts?decision=block`; active filter chip highlights.
  2. **User clicks any Account Row:** Navigates to `/accounts/[accountId]` (Trail Investigator) with that account's full cross-channel trail loaded.
  3. **User clicks `Run Quick Demo` in Topbar:** Opens a compact popover with 3 one-click scenarios (`Classic ATO Trail`, `Fraud Ring Burst`, `Benign Travel`). Selecting one calls `POST /api/simulator/run`, displays a live toast `"Streaming 5 events..."`, and new signals/score changes animate into the queue via WebSocket.

---

### Screen 2: Trail Investigator (`/accounts/[accountId]`) + Analyst Copilot Drawer
- **Initial Interface:**
  - **Header Banner:** `account_id`, current `trail_score` (`0.89`), `stage` badge, `Step-Up Decision` (`BLOCK`), matched `playbook_rule_id` (`PB-ATO-004`), and full **Auditable Reason** text.
  - **Left/Center Pane (65%):** Chronological Cross-Channel Timeline (`Login` → `Device` → `Support/Reset` → `Transaction` → `Correlator` → `Step-Up`), plus a mini Score Progression chart.
  - **Right Pane (35%) — Analyst Copilot Drawer:** Trace summary generated from `decision traces` + `playbooks`, list of matched `confirmed_patterns` ("Have we seen this before?"), Analyst Notes textarea, and action buttons.
- **Interactions:**
  1. **User clicks any Signal Card in the timeline:** Card expands inline to reveal raw JSON `evidence`, `entities` (`IP`, `ASN`, `fp_...`, `payee_id`), exact `Reads from memory` lookups made by that agent, and remaining `raw_signals` TTL.
  2. **User clicks `View in Fraud Ring` badge:** Navigates to `/fraud-rings?account=[accountId]`, centering and highlighting that account's cluster.
  3. **User clicks `Playbook PB-ATO-004` link:** Opens a slide-over **Playbook Rule Modal** showing the threshold conditions, action (`block`), and reason template—without leaving the investigation.
  4. **User enters Analyst Notes and clicks `Confirm Takeover` (or `Confirm Fraud Ring`):**
     - Opens a concise **Confirmation Preview Modal** showing exactly what will be written to `confirmed_patterns` (`device_fingerprints`, `ips`, `payees`, `sequence_signature`) and—if part of a ring—which neighbor accounts will be rescored.
     - Clicking **`Confirm & Propagate`**:
       - Calls `POST /api/copilot/{accountId}/confirm`.
       - Writes persistent record to `confirmed_patterns`.
       - Triggers `fraud_ring` label propagation to graph neighbors and Correlator rescoring.
       - Updates UI immediately: account badge turns `Confirmed ATO` (purple/red), Copilot drawer locks in the timestamped note, and a banner shows `"Pattern saved to Confirmed Memory • X neighbor accounts rescored"`.
  5. **User clicks `Dismiss / False Positive`:**
     - Opens a short reason prompt; calls `POST /api/copilot/{accountId}/dismiss`.
     - Marks the decision trace as dismissed **without** writing anything to `confirmed_patterns` (preventing memory pollution).

---

### Screen 3: Fraud Ring Graph (`/fraud-rings`)
- **Initial Interface:**
  - Left panel: List of detected communities (`Ring #1`..`Ring #N`) sorted by cluster density & risk score, with shared indicator summary (e.g., `4 accounts • 1 shared device • 2 shared payees`).
  - Center canvas: Interactive network graph of accounts (nodes) and shared attributes (edges).
  - Top-right legend + edge-type toggles (`Device`, `IP`, `Payee`, `Contact`).
- **Interactions:**
  1. **User clicks a Ring in the left list:** Smoothly zooms/centers the graph onto that community and dims unrelated nodes.
  2. **User toggles an edge-type filter (e.g., unchecks `IP`):** Hides IP edges immediately to isolate device/payee links.
  3. **User clicks an Account Node on the graph:** Opens a **Node Inspector Side Card** on the right showing:
     - Account ID, current `trail_score`, `stage`, `Step-Up` decision, and connected shared entities.
     - Two action buttons: **`Open Full Trail`** (navigates to `/accounts/[accountId]`) and **`Confirm & Propagate to Ring`** (opens the same confirmation modal; on submit, animates propagation wave across connected neighbors and updates their node colors/scores live).

---

### Screen 4: Shared Memory Inspector (`/memory`)
- **Initial Interface:**
  - Segmented tab switch: **`Raw Signals (Short-Retention TTL)`** vs. **`Confirmed Patterns (Persistent)`**.
  - Info banner explaining why the two datapacks are strictly separated.
- **Interactions:**
  1. **On `Raw Signals` tab:** Shows table of active signals with live `TTL Remaining` countdown, channel badge, severity, and entity tags. Clicking **`Purge Expired Now`** (admin/demo helper) runs `purge_expired()` and removes expired records from view.
  2. **On `Confirmed Patterns` tab:** Shows persistent fraud signatures (`pattern_type`, `indicators`, `sequence_signature`, `confirmed_by`, `analyst_notes`). Clicking a row opens a detail drawer showing every subsequent account trail that matched this pattern on *"have we seen this before?"* lookups.

---

### Screen 5: Playbooks & Rules (`/playbooks`)
- **Initial Interface:**
  - Cards/table of YAML playbook rules (`PB-ATO-001`..`PB-ATO-00N`) showing trigger conditions (e.g., `channels >= 3 AND trail_score >= 0.80`), Step-up action (`allow` / `challenge` / `block`), and auditable reason template.
- **Interactions:**
  1. **User clicks `Edit Rule` on a playbook card:** Opens an inline/drawer form to adjust score threshold, required channel count, action, or reason template.
  2. **User clicks `Save Rule`:** Calls `PUT /api/playbooks/{rule_id}`, shows confirmation toast, and immediately uses the updated rule for subsequent Correlator evaluations.

---

### Screen 6: Attack Simulator (`/simulator`)
- **Initial Interface:**
  - Scenario picker cards:
    1. **Classic 4-Stage ATO:** Credential burst → New device reuse → Password reset → Small test payment → Large drain attempt.
    2. **Coordinated Fraud Ring:** 4 accounts sharing 1 device fingerprint + 1 mule payee across staggered logins.
    3. **Benign User False-Positive Test:** Legitimate travel IP + single password reset (should end in `allow` or low-friction `challenge`, not `block`).
  - Playback speed toggle (`Real-time 1x`, `Step-by-Step`, `Instant Burst`).
  - Live Pipeline Visualizer strip: `Event → Channel Agent → Raw Signals → Correlator → Step-Up → Fraud Ring`.
- **Interactions:**
  1. **User clicks `Run Scenario`:** Calls `POST /api/simulator/run`; the Live Pipeline Visualizer highlights each stage as WebSocket events arrive, and an embedded **Live Decision Feed** shows the resulting Correlator stage and Step-up reason with a direct **`Inspect Account Trail →`** button.
  2. **User clicks `Step Next Event` (in Step-by-Step mode):** Injects one event at a time so presenters can pause during a demo and explain how the shared memory accumulates risk across channels.
  3. **User clicks `Reset Demo State`:** Clears `raw_signals` and resets simulated accounts so the demo can be re-run cleanly.
