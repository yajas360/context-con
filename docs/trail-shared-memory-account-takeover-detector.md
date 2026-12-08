# Trail: shared-memory account takeover detector

> Dec 1, 2026 · `@proboy`

## Problem

Account takeover is a sequence of probes, not one event. Attackers test credentials, add a new device, request a password reset and run a small test payment before draining the account.

Each signal looks harmless alone. Detection agents that do not share what they see miss the pattern. When an account is blocked, analysts and regulators also need to know exactly why.

## Solution overview

Trail is a set of detection agents that share one memory. Each agent writes the risk signals it sees to that memory and reads what the others found. A Correlator scores each account's trail across channels, and a Step-up agent picks the response.

A takeover is caught when the combined trail crosses a threshold, not when one signal fires.

## Agents

| Agent | Watches | Writes to memory | Reads from memory |
| :--- | :--- | :--- | :--- |
| Login | Credential attempts, failure bursts, IP and ASN changes | Login risk signals | Device history, known attacker patterns |
| Device | New fingerprints, device reuse across accounts | Device-to-account links | Per-account device history |
| Transaction | Small test payments, payee changes, velocity | Payment anomalies | Account risk trail |
| Support and reset | Password-reset requests, contact-detail changes | Reset and contact-change events | Recent login and device signals |
| Correlator | Everything above | Takeover-stage assessments | All channels |
| Step-up | Correlator output | Decisions with reasons | Playbooks and rules |
| Analyst copilot | Decision traces | Analyst notes on confirmed cases | Traces and playbooks |

## Datapacks

Two datapacks keep raw signals apart from confirmed fraud.

- **Raw signals:** high volume and short retention. Only risk signals are saved, not every login. Records expire after a fixed window.
- **Confirmed patterns:** written only when an analyst confirms a takeover or fraud ring. The Trail agents retrieve from this datapack for "have we seen this before?" lookups.

Keeping them separate stops unconfirmed suspicion from polluting pattern matching.

## Fraud ring detection

Build a graph linking accounts through shared device fingerprints, IP addresses, payees and contact details. Run community detection on it. Fraud rings tend to form tight clusters that sit apart from the legitimate user base.

When an analyst confirms one account in a ring, propagate that label to its graph neighbors and rescore them.
