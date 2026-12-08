# brain.md — AI Project Context for `context-con` (Trail)

> **Purpose:** Single-source-of-truth context file for AI coding assistants working in `yajas360/context-con`. Read this file first instead of scanning the entire repository.

---

## 1. What This Project Is

**Trail** is a **multi-agent, shared-memory account takeover (ATO) detector** and **Analyst Console**.

Account takeovers happen as a sequence of low-signal probes across channels (credential tests → new device → password reset/contact change → small test payment → account drain). Individual signals look harmless alone. Trail connects 4 channel detection agents through a **dual-datapack shared memory**, scores cross-channel trails with a **Correlator**, clusters linked accounts with a **Fraud Ring** graph engine, selects explainable responses via a **Step-up** agent + **Playbooks**, and lets humans confirm cases via an **Analyst Copilot**.

**Authoritative Reference Docs:**
- Original Spec: [docs/trail-shared-memory-account-takeover-detector.md](docs/trail-shared-memory-account-takeover-detector.md)
- Product Requirements: [docs/PRD.md](docs/PRD.md)
- Technical Architecture & APIs: [docs/TRD.md](docs/TRD.md)
- UI/UX Design System: [docs/UI_UX_DESIGN_BRIEF.md](docs/UI_UX_DESIGN_BRIEF.md)
- Screen & Button Flows: [docs/APP_FLOW.md](docs/APP_FLOW.md)

---

## 2. Current Implementation Status (Important: Do Not Assume Unbuilt Code Exists)

- **Done on `main`:**
  - Full module directory scaffolding with `README.md` specs across all 11 modules.
  - Documentation suite in `docs/` (`trail-shared-memory-account-takeover-detector.md`, `PRD.md`, `TRD.md`, `UI_UX_DESIGN_BRIEF.md`, `APP_FLOW.md`).
  - GitHub governance & CI/CD: `.github/CODEOWNERS`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/scripts/discover_projects.py`, `.github/scripts/error_tester.py`, `.github/scripts/setup-github-protection.ps1`, `.github/workflows/error-tester.yml`, `.github/workflows/ci-cd.yml`.
- **On remote branch `origin/feat/ci-quality-security-checks` (not yet merged to `main`):**
  - Adds Ruff formatting checks, `gofmt`, Trivy & Bandit security scans, outdated-branch check, and GitHub step summaries.
- **Not Yet Implemented:**
  - Application source code, manifests (`pyproject.toml`, `requirements.txt`, `package.json`), tests, schemas, playbooks YAML, simulator fixtures, and frontend UI inside the 11 module directories.

---

## 3. Repository Map & Code Ownership (`.github/CODEOWNERS`)

GitHub enforces **Code Owner approval** per folder. Keep edits scoped to the right owner's module when working on a PR:

| Folder | Owner | Responsibility |
| :--- | :--- | :--- |
| `memory/` | `@gopal45-dev` | Dual-datapack shared memory (`raw_signals` TTL store + `confirmed_patterns` persistent store) |
| `correlator/` | `@gopal45-dev` | Cross-channel trail scorer & takeover-stage assessments |
| `fraud_ring/` | `@gopal45-dev` | Account-entity graph (device, IP, payee, contact), community detection & confirmed label propagation/rescoring |
| `agents/login/` | `@PranjaySrivastava` | Watches credential attempts, failure bursts, IP/ASN changes; reads device history & confirmed patterns |
| `agents/device/` | `@PranjaySrivastava` | Watches new fingerprints & device reuse across accounts; reads per-account device history |
| `agents/transaction/` | `@PranjaySrivastava` | Watches small test payments, payee changes, velocity; reads account risk trail |
| `copilot/` | `@PranjaySrivastava` | Watches decision traces, reads playbooks, writes analyst notes, feeds `confirmed_patterns` & ring propagation |
| `agents/support_reset/` | `@yajas360` | Watches password resets & contact-detail changes; reads recent login & device signals |
| `agents/step_up/` | `@yajas360` | Watches Correlator output, evaluates playbooks, writes `allow`/`challenge`/`block` decisions + auditable reasons |
| `playbooks/` | `@yajas360` | Threshold mappings, step-up response rules, and auditable reason templates |
| `simulator/` | `@yajas360` | End-to-end attack-trail & fraud-ring event sequences/fixtures |
| `.github/`, `README.md` | `@yajas360` | CI/CD pipelines, Error Tester, CODEOWNERS, branch protection |
| `*` (root / `docs/` / shared) | `@yajas360 @PranjaySrivastava @gopal45-dev` | Shared root files and documentation |

---

## 4. Non-Negotiable Architectural Invariants

When writing code for Trail, **never violate these core rules**:

1. **Dual-Datapack Separation (`memory/`):**
   - `raw_signals` is **short-retention (fixed TTL window)** and stores **risk signals only** (do not log normal benign logins into `raw_signals`).
   - `confirmed_patterns` is **persistent** and may **only** be written when an analyst explicitly confirms a takeover or fraud ring via `copilot/`. Never auto-write unconfirmed detections into `confirmed_patterns`.
2. **Cross-Channel Read/Write Contract:**
   - Every agent reads prior context from shared memory and writes structured risk signals/assessments back to shared memory.
   - `Step-up` must produce **auditable, human-readable reasons** linked to `playbooks/` rules—never opaque scores alone.
3. **Fraud Ring Propagation (`fraud_ring/`):**
   - Graph edges link accounts via **shared device fingerprints, IP addresses, payees, and contact details**.
   - Confirming one account in a ring must **propagate the confirmed label to graph neighbors and trigger Correlator rescoring**.

---

## 5. Planned Technical Stack (See `docs/TRD.md` for Full Contracts)

- **Backend / Agents:** Python `3.12`, FastAPI, Pydantic v2, NetworkX (graph + community detection), PyYAML (playbooks), Pytest, Ruff.
- **Storage:** Dual-datapack interface supporting in-memory TTL / SQLite (local/CI) or Redis (`raw_signals` TTL) + SQLite/PostgreSQL (`confirmed_patterns`).
- **Frontend Console:** Next.js (App Router) + React + TypeScript, Tailwind CSS + shadcn/ui, Recharts, React Flow / force graph, Dark Ops theme (`#090D16` canvas, `Inter` + `JetBrains Mono`).

---

## 6. CI/CD & Contribution Rules (Must Pass Before Merging)

1. **Never commit directly to `main`** — create a feature/fix branch (`feat/<module>-...`) and open a PR using `.github/PULL_REQUEST_TEMPLATE.md`.
2. **Project Auto-Discovery (`.github/scripts/discover_projects.py`):**
   - Any folder containing `package.json`, `pyproject.toml`, `requirements.txt`, `pom.xml`, `build.gradle*`, `go.mod`, or `Dockerfile` is automatically discovered and built/tested in CI.
   - Put a `requirements.txt` or `pyproject.toml` in Python service folders and `package.json` in Node/frontend folders so CI picks them up.
3. **Required Checks:**
   - **Automated Error Tester** (`.github/workflows/error-tester.yml`): Runs `.github/scripts/error_tester.py` (no merge conflicts, no `.env`/secrets, no files `> 10 MB`, valid JSON/YAML/XML/TOML/Python syntax, valid `CODEOWNERS`), plus `ruff check` + `pytest` for Python and `lint` / `typecheck` / `test` for Node.
   - **CI Pipeline** (`.github/workflows/ci-cd.yml`): Builds all discovered subprojects; `CD Pipeline` packages release `.tar.gz` on `main`.
4. **Local Pre-Flight Command (run from repo root before pushing):**
   ```powershell
   python .github/scripts/error_tester.py
   ```
