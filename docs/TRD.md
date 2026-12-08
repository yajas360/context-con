# Technical Requirements Document (TRD) — Trail

**Project:** Trail — Shared-Memory Account Takeover Detector (`yajas360/context-con`)  
**Status:** Architectural Blueprint aligned with existing repo scaffolding & CI/CD  
**Team Ownership (`.github/CODEOWNERS`):**
- `@gopal45-dev`: `memory/`, `correlator/`, `fraud_ring/`
- `@PranjaySrivastava`: `agents/login/`, `agents/device/`, `agents/transaction/`, `copilot/`
- `@yajas360`: `agents/support_reset/`, `agents/step_up/`, `playbooks/`, `simulator/`, `.github/`

---

## 1. System Architecture Overview

Trail follows an **event-driven, shared-memory multi-agent architecture** backed by a Python service layer and a modern TypeScript web console:

```text
[Simulator / Channel Events]
   ├──► Login Agent ──────────┐
   ├──► Device Agent ─────────┤
   ├──► Support & Reset Agent ┼──► [Shared Memory: raw_signals (TTL)] ◄──► [confirmed_patterns (Persistent)]
   └──► Transaction Agent ────┘                │                                      ▲
                                               ▼                                      │
                                        [Correlator]                                  │
                                               │                                      │
                       ┌───────────────────────┴───────────────────────┐              │
                       ▼                                               ▼              │
                [Step-Up Agent] ◄── [Playbooks & Rules]        [Fraud Ring Engine]    │
                       │                                         (Graph + Louvain/LP) │
                       ▼                                               ▲              │
               [Decision Traces] ──► [Analyst Copilot] ──(Confirm)─────┴──────────────┘
                                            │
                                            ▼
                                 [Next.js Web Console]
```

---

## 2. Technology Stack & Tooling

All subprojects are structured to be auto-discovered by [`.github/scripts/discover_projects.py`](../.github/scripts/discover_projects.py) and verified by [`.github/workflows/error-tester.yml`](../.github/workflows/error-tester.yml) and [`.github/workflows/ci-cd.yml`](../.github/workflows/ci-cd.yml).

### 2.1 Backend & Agent Engine (Python 3.12)
- **Runtime & API Framework:** Python `3.12`, **FastAPI** + **Uvicorn** (REST + WebSocket/SSE live stream for UI updates).
- **Validation & Schemas:** **Pydantic v2** for strict signal, assessment, decision, and playbook schemas.
- **Shared Memory (`memory/`):**
  - Dual-datapack abstraction (`SharedMemoryStore`) supporting in-memory TTL/SQLite for zero-config local/CI runs and optional **Redis** (TTL keys for `raw_signals`) + **SQLite / PostgreSQL** (persistent `confirmed_patterns` and decision traces).
- **Graph & Community Detection (`fraud_ring/`):** **NetworkX** (account-entity bipartite/projected graph + Louvain/connected-component community detection + BFS neighbor label propagation).
- **Playbooks (`playbooks/`):** **YAML** (`PyYAML`) rule definitions and auditable reason templates.
- **Quality & Testing Tools (CI-enforced):** `ruff` (lint + format), `pytest` (unit + integration), `bandit` (SAST).

### 2.2 Frontend Web Console (Node.js 20 / TypeScript)
- **Framework:** **Next.js (App Router)** + **React 18+** + **TypeScript**.
- **Styling & Components:** **Tailwind CSS** + **shadcn/ui** (Radix primitives) + **Lucide Icons**.
- **Visualizations:**
  - **Recharts** (risk score progression, channel signal breakdown, simulator telemetry).
  - **React Flow** or **Cytoscape.js / D3 force graph** (interactive Fraud Ring cluster & neighbor propagation graph).
- **Quality & Testing Tools (CI-enforced):** ESLint, Prettier (`format:check`), `tsc --noEmit` (`typecheck`), Vitest/Jest, `npm run build`.

### 2.3 Infrastructure, Security & CI/CD
- **Repo Discovery:** Every runnable Python module includes `pyproject.toml` or `requirements.txt`; the frontend includes `package.json`.
- **Static & Security Checks:** Custom [`error_tester.py`](../.github/scripts/error_tester.py) (conflict markers, `.env`/secret scan, file size `< 10 MB`, JSON/YAML/XML/TOML/Python syntax, `CODEOWNERS`), plus Trivy & Bandit on `feat/ci-quality-security-checks`.
- **Containerization:** Optional `Dockerfile` per service (auto-built by `ci-cd.yml` on `main`).

---

## 3. Core Data Contracts (Shared Memory Schemas)

### 3.1 `raw_signals` Record (Short-Retention TTL)
Only emitted when a channel agent observes a risk indicator (never benign noise).
```json
{
  "signal_id": "sig_01J...",
  "account_id": "acct_1042",
  "channel": "login | device | support_reset | transaction",
  "signal_type": "credential_burst | new_device_reuse | password_reset | small_test_payment",
  "severity": 0.65,
  "entities": {
    "ip": "185.220.101.4",
    "asn": "AS205100",
    "device_fingerprint": "fp_9a8b7c",
    "payee_id": "payee_889",
    "contact_hash": "sha256:..."
  },
  "evidence": { "failed_attempts": 7, "window_sec": 120 },
  "timestamp": "2026-12-08T12:00:00Z",
  "ttl_seconds": 86400
}
```

### 3.2 `confirmed_patterns` Record (Persistent)
Written **only** upon Analyst Copilot confirmation.
```json
{
  "pattern_id": "pat_01J...",
  "pattern_type": "confirmed_takeover | fraud_ring",
  "account_ids": ["acct_1042", "acct_1089"],
  "indicators": {
    "device_fingerprints": ["fp_9a8b7c"],
    "ips": ["185.220.101.4"],
    "payees": ["payee_889"],
    "sequence_signature": ["login:credential_burst", "device:new_device_reuse", "support_reset:password_reset", "transaction:small_test_payment"]
  },
  "confirmed_by": "analyst_pranjay",
  "analyst_notes": "Confirmed coordinated ATO + mule payee cluster.",
  "confirmed_at": "2026-12-08T12:05:00Z"
}
```

### 3.3 Correlator Assessment & Step-Up Decision
```json
{
  "assessment_id": "asmt_01J...",
  "account_id": "acct_1042",
  "trail_score": 0.89,
  "stage": "draining_imminent",
  "contributing_signals": ["sig_01J...", "sig_01K..."],
  "matched_confirmed_patterns": ["pat_01J..."],
  "ring_id": "ring_04",
  "decision": "block",
  "playbook_rule_id": "PB-ATO-004",
  "reason": "Blocked: Cross-channel ATO trail (credential burst + reused device fp_9a8b7c + password reset + test payment within 18m) matched playbook PB-ATO-004.",
  "timestamp": "2026-12-08T12:01:30Z"
}
```

---

## 4. API Specification (Backend Gateway)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service & datapack health status |
| `POST` | `/api/events/ingest` | Ingest a channel event (`login`, `device`, `support_reset`, `transaction`) and route to the target agent |
| `GET` | `/api/accounts` | List monitored accounts with latest `trail_score`, `stage`, `decision`, and `ring_id` |
| `GET` | `/api/accounts/{account_id}/trail` | Return full chronological raw signals, Correlator assessments, Step-up decisions, and Copilot trace |
| `GET` | `/api/memory/raw-signals` | Inspect active (non-expired) records in the `raw_signals` datapack |
| `GET` | `/api/memory/confirmed-patterns` | Inspect persistent records in the `confirmed_patterns` datapack |
| `GET` | `/api/fraud-rings` | Return detected graph communities, nodes, edges (shared device/IP/payee/contact), and cluster risk |
| `POST` | `/api/copilot/{account_id}/confirm` | Confirm takeover or fraud ring, attach analyst notes, write `confirmed_patterns`, and trigger neighbor propagation + rescoring |
| `POST` | `/api/copilot/{account_id}/dismiss` | Mark alert as false positive without polluting `confirmed_patterns` |
| `GET` | `/api/playbooks` | List active playbook thresholds, step-up rules, and reason templates |
| `PUT` | `/api/playbooks/{rule_id}` | Update rule threshold/action (for live Policy Studio tuning) |
| `POST` | `/api/simulator/run` | Trigger a prebuilt scenario (`ato_classic`, `fraud_ring_cluster`, `benign_traveler`) |
| `WS` | `/ws/stream` | Push real-time agent signals, Correlator scores, Step-up decisions, and ring updates to the UI |

---

## 5. Module Integration & Ownership Boundaries

- **`memory/`** exposes `write_raw_signal()`, `query_raw_signals()`, `purge_expired()`, `write_confirmed_pattern()`, and `match_confirmed_patterns()` so channel agents never touch storage internals directly.
- **Channel Agents (`agents/login`, `device`, `transaction`, `support_reset`)** implement a common `BaseDetectionAgent.process(event)` interface returning optional `RiskSignal` objects written to `raw_signals`.
- **`correlator/`** computes weighted multi-channel sequence scores (amplifying cross-channel diversity, temporal proximity, confirmed-pattern matches, and ring neighbor propagation).
- **`fraud_ring/`** updates graph edges incrementally from `raw_signals` and exposes `detect_communities()` and `propagate_confirmed_label(account_id)`.
- **`agents/step_up/`** + **`playbooks/`** map Correlator stage/score + ring status to `allow | challenge | block` with deterministic template-rendered reasons.
- **`copilot/`** compiles an explainable case brief from decision traces + playbooks and enforces the strict write gate to `confirmed_patterns`.
