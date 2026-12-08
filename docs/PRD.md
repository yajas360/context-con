# Product Requirements Document (PRD) — Trail

**Product Name:** Trail — Shared-Memory Account Takeover Detector  
**Repository:** `yajas360/context-con`  
**Status:** Planned Specification (Scaffolding & CI/CD Complete; Implementation Pending)  
**Spec Reference:** [Trail Specification](trail-shared-memory-account-takeover-detector.md)

---

## 1. Executive Summary & Problem Statement

Account takeover (ATO) rarely happens in a single obvious event. Attackers execute a **sequence of low-signal probes** across different channels—testing credentials, registering a new device, requesting a password reset or changing contact details, and running a small test payment before draining the account.

When detection systems operate in silos:
- **Each signal looks harmless in isolation**, so the attack slips past single-channel thresholds.
- **Confirmed fraud knowledge is wasted**, because unconfirmed noise pollutes pattern matching or confirmed attacker signatures aren't shared back across channels.
- **Decisions lack explainability**, leaving fraud analysts and regulators without a clear, auditable answer for why an account was challenged or blocked.

**Goal:** Build **Trail**, a multi-agent account takeover detection platform and interactive Analyst Console where specialized channel agents share a dual-datapack memory, a Correlator scores the cross-channel trail, a Fraud Ring engine clusters linked accounts via graph community detection, a Step-up agent executes playbook-driven responses with auditable reasons, and an Analyst Copilot supports fast human review and confirmation feedback.

---

## 2. Target Users & Personas

| Persona | Role & Context | Primary Goals | Key Pain Points |
| :--- | :--- | :--- | :--- |
| **Fraud / SOC Analyst** (Primary) | Reviews flagged accounts, investigates takeover trails, confirms/dismisses alerts | Triage high-risk accounts quickly; inspect cross-channel timelines; confirm ATOs or fraud rings with 1 click | Fragmented logs across login, device, support, and payments; unclear why a rule fired |
| **Fraud Operations Lead / Policy Author** | Configures thresholds, step-up playbooks, and audit templates | Tune risk thresholds without redeploying agents; maintain regulator-ready decision explanations | Rigid hardcoded rules; high false-positive friction for legitimate users |
| **Compliance / Risk Auditor** | Reviews blocked-account justifications and escalation trails | Verify deterministic, human-readable reasons tied to playbook rules and evidence | Black-box ML scores with no traceable evidence |
| **Hackathon / Demo Evaluator & Engineer** | Tests multi-step attack trails end to end | Trigger realistic ATO and fraud-ring scenarios via the Attack-Trail Simulator and watch agents react live | Hard to demonstrate multi-agent coordination without live telemetry simulation |

---

## 3. Product Scope & Core Capabilities

### 3.1 Multi-Agent Shared-Memory Detection Pipeline
1. **Login Agent (`agents/login/`)**: Watches credential attempts, failure bursts, and IP/ASN changes; reads device history & known attacker patterns; writes login risk signals to `raw_signals`.
2. **Device Agent (`agents/device/`)**: Watches new fingerprints and device reuse across accounts; reads per-account device history; writes device-to-account links to `raw_signals`.
3. **Transaction Agent (`agents/transaction/`)**: Watches small test payments, payee changes, and velocity; reads the account risk trail; writes payment anomalies to `raw_signals`.
4. **Support & Reset Agent (`agents/support_reset/`)**: Watches password-reset requests and contact-detail changes; reads recent login and device signals; writes reset and contact-change events to `raw_signals`.
5. **Correlator (`correlator/`)**: Watches all four channel streams in shared memory, scores each account's combined cross-channel trail, and writes takeover-stage assessments (`benign`, `recon`, `takeover_in_progress`, `draining_imminent`).
6. **Step-up Agent (`agents/step_up/`)**: Watches Correlator output, evaluates configurable rules in `playbooks/`, and writes `allow`, `challenge`, or `block` decisions with auditable reasons.
7. **Analyst Copilot (`copilot/`)**: Watches decision traces, summarizes evidence against playbooks, records analyst notes on confirmed cases, and writes confirmed patterns + triggers Fraud Ring propagation.

### 3.2 Dual-Datapack Shared Memory (`memory/`)
- **`raw_signals` Datapack:** High-volume, short-retention store (fixed TTL window). Stores **only risk signals**—never normal/benign logins—to keep memory fast and focused.
- **`confirmed_patterns` Datapack:** Persistent store written **only when an analyst confirms** a takeover or fraud ring. Agents query it for *"have we seen this before?"* lookups without unconfirmed suspicion polluting pattern matching.

### 3.3 Fraud Ring Detection (`fraud_ring/`)
- Builds an entity-account linkage graph over **shared device fingerprints, IP addresses, payees, and contact details**.
- Runs **community detection** to isolate tight fraud-ring clusters from legitimate users.
- When an analyst confirms any account in a ring, **propagates the confirmed label to its graph neighbors** and triggers Correlator rescoring.

### 3.4 Web Application (Analyst Console & Live Simulator)
The web interface provides five core experiences:
1. **Live Threat Overview & Alert Queue:** Real-time stream of accounts ranked by combined trail score, takeover stage, and Step-up decision (`block`, `challenge`, `allow`).
2. **Account Trail Investigator:** Chronological cross-channel timeline showing every signal from Login, Device, Support & Reset, Transaction, Correlator score progression, and Step-up auditable reason.
3. **Fraud Ring Graph Explorer:** Interactive network visualization of account clusters linked by shared devices, IPs, payees, and contact changes, with one-click confirm + neighbor propagation view.
4. **Analyst Copilot & Case Confirmation Drawer:** AI/rule-assisted trace summary, playbook citations, analyst notes input, and Confirm Takeover / Confirm Ring / Mark False Positive actions.
5. **Attack-Trail Simulator & Playbook Studio:** Built-in scenario runner (multi-step ATO, credential stuffing + reset + micro-test payment, fraud ring burst) plus read/edit view of playbook thresholds and reason templates.

---

## 4. User Experience Principles

- **Trail-First Clarity:** Never show isolated alerts without context. Every flagged account opens directly to its unified cross-channel trail and stage progression.
- **Explainability by Default:** Every `challenge` or `block` decision displays the exact signals, score breakdown, matched playbook rule, and regulator-friendly reason template.
- **Zero-Pollution Confirmation Loop:** Clearly distinguish `Raw Signals (TTL)` from `Confirmed Patterns (Persistent)` in the UI so analysts understand what is ephemeral suspicion vs. verified fraud memory.
- **Live Feedback During Demos:** Running a simulator scenario streams events visibly across agents → shared memory → Correlator → Step-up → Fraud Ring graph in real time.

---

## 5. Non-Functional Requirements & Success Metrics

| Category | Target |
| :--- | :--- |
| **Detection Accuracy (Simulated Scenarios)** | Catch multi-step ATO trails (`login` + `device` + `reset` + `test payment`) even when every single channel signal is below standalone block threshold |
| **Explainability** | 100% of `challenge` / `block` decisions include structured playbook rule ID + human-readable reason |
| **Memory Hygiene** | 0% unconfirmed signals written to `confirmed_patterns`; 100% of `raw_signals` respect configured TTL expiration |
| **Ring Propagation** | Confirming 1 node in a simulated ring updates neighbor scores and ring risk badges automatically |
| **End-to-End Latency (Local/Demo)** | Event ingestion → Correlator → Step-up decision visible in UI within `< 500 ms` |
| **Engineering Quality** | All PRs pass `Automated Error Tester`, `CI Pipeline`, and assigned `CODEOWNERS` review |

---

## 6. Out of Scope (Current Milestone)
- Production banking core / real payment gateway integration (simulated via `simulator/` fixtures).
- Multi-tenant enterprise SSO / RBAC (single-workspace Analyst Console for hackathon/demo).
- External third-party threat-intel feeds beyond local `confirmed_patterns`.
