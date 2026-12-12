# Money Machine Scaling Roadmap

Status: draft (2026-12-08)

Strategic orientation for scaling Money Machine Labs from a nimble systematic prop shop to Citadel-caliber institutional scale. This document is directional reference only; it does not authorize live deployment, capital allocation, or unapproved implementation.

Related concepts: [[trading/concepts|Trading Concepts]] (`MAX_P`, Internal Podshop, Signal/Sizing/Execution) · [[research/trading/alpha-inbox/overview|Alpha Inbox]] (`AI-20261208-01` portfolio ladder)

## Core Thesis

Scaling a quantitative firm from a small prop desk to institutional scale is not about doing the same thing with more servers. Each order of magnitude of capital hits a different binding constraint:

1. **H0 (Proof & Substrate):** *Truth* — standing up a multi-asset-native v2 engine with honest passive/taker simulation and live fill telemetry.
2. **H1 (Factory & Multi-Asset Exit):** *Breadth & Correlation* — exiting crypto dependence into multi-asset markets with passive execution and a repeatable multi-pod discovery factory.
3. **H2 (Learned Execution & Scale):** *Adverse Selection & Venue Scale* — training proprietary numeric execution/adverse-selection models on real fills and scaling across venues/brokers.
4. **H3 (Capacity & Crossing):** *Capacity & Market Impact* — internal crossing, nonlinear impact modeling, and scaling-law numeric models.
5. **H4 (Powerhouse):** *Structural & Flow Moat* — dual alpha + liquidity provision, exclusive data, and compounding human+AI pods.

```mermaid
flowchart LR
    H0["H0: Multi-Asset v2 Substrate and Live Sensor"] --> H1["H1: Passive Multi-Asset Pods and Discovery Factory"]
    H1 --> H2["H2: Learned Execution Models and Multi-Venue Scale"]
    H2 --> H3["H3: Scaling-Law Models and Internal Crossing"]
    H3 --> H4["H4: Institutional Powerhouse"]

    subgraph Flywheel["The Compounding Loop (Active from H0 onward)"]
        direction LR
        F1["Live Passive/Taker Fills and Markouts"] --> F2["Calibrated Simulator and Numeric Models"]
        F2 --> F3["Honest Discovery and MAX_P Diagnostics"]
        F3 --> F4["Uncorrelated Multi-Asset Pods"]
        F4 --> F1
    end
```

---

## Five-Horizon Roadmap

### Horizon 0 — Multi-Asset v2 Substrate & Live Sensor *(Current Transition: QuantPyLib v2)*
- **Illustrative scale:** ~\$10K–\$500K (micro-prop / founder capital)
- **Binding constraint:** **Truth** — multi-asset simulator honesty (especially passive fills), causal integrity, and live execution parity.
- **Core pillars:**
  - **Architecture:** 3-layer monorepo (`core/` pure causal math, `live/` strict OMS + safety `AGENTS.md`, `research/` fast `harness/` + `experiments/` with lint-enforced import isolation).
  - **Multi-Asset & Passive-Ready Harness (`research/harness/`):** Built multi-asset native from day one (session calendars, contract multipliers/tick sizes, carry/financing, maker/taker fee & rebate schedules, and conservative passive queue/fill assumptions)—not crypto-specific. Include a locked untouched OOS holdout and an exact $O(T)$ `MAX_P_cost` ruler decomposing losses into **Signal / Sizing / Execution**.
  - **Live Sensor:** Deploy 1 simple, validated baseline pod (testing passive/limit execution immediately) at minimal "data-buying" size to collect real fill rates, queue realism, slippage, and markouts (1s, 10s, 1m, 5m, 1h).
  - **Agentic leverage:** Frontier LLMs as clean-room research & engineering multipliers (`quant-formulation` skill; strict separation of Diverge vs. Converge).
- **Graduation Gate (H0 → H1):**
  - Positive net realized live P&L after all costs over a founder-set proof window.
  - Simulated vs. live passive/taker fill rates and markouts tightly calibrated.
  - Backtest/experiment iteration time measured in seconds, not hours.

---

### Horizon 1 — Multi-Asset Expansion, Passive Execution & Discovery Factory
- **Illustrative scale:** ~\$500K–\$10M (small multi-strategy prop desk)
- **Binding constraint:** **Research velocity, asset diversification & correlation** — moving capital out of crypto into deeper multi-asset venues while shipping uncorrelated pods without p-hacking.
- **Core pillars:**
  - **Immediate Multi-Asset Transition:** Shift primary research and live deployment into non-crypto liquid markets (futures/CME, equities, FX, options—wherever venue access and tick/L2 data support clean execution), treating crypto only as optional opportunistic capacity rather than the core business.
  - **Passive Execution as Default Edge:** Make passive/limit execution (inventory-aware quoting, spread capture, queue-aware entries/exits) a standard reusable layer in `core/` so strategies stop donating spread unnecessarily.
  - **Discovery Loop:** 4-role research swarm over `research/harness/`:
    1. *Clean-Room Ideator* (sees `harness/` + dead-end summaries, never old strategy files).
    2. *Parallel Slice Fitters* (recursive `fit -> learn -> generalize` across regimes and asset classes against `MAX_P_cost`).
    3. *Cross-Slice Synthesizer* (separates invariants vs. state-dependent feedback $\theta(s_t)$ vs. hindsight noise).
    4. *Fresh-Context Critic* (rewarded for killing leakage, hidden beta, unrealistic passive fill assumptions, and complexity without lift).
  - **Overfitting Accounting:** Track trial counts and full research traces in `research-mcp` so the statistical bar rises automatically with search depth.
  - **Internal Podshop Portfolio Layer:** Benchmark `w_meta = mean(rank(feature)/vol)` against Ridge alpha combination + shrunk covariance + turnover-penalized constrained MVO across 3–6 genuinely uncorrelated multi-asset pods, netting positions internally before routing orders.
- **Graduation Gate (H1 → H2):**
  - Core net realized live P&L driven by non-crypto multi-asset pods (crypto dependence eliminated).
  - 3+ uncorrelated live pods compounding net of costs with verified passive execution realism.
  - Clean logged corpus of hundreds of structured research traces + proprietary live passive/taker fills and markouts.

---

### Horizon 2 — Learned Execution Models, Multi-Venue Scale & Learning Engine
- **Illustrative scale:** ~\$10M–\$100M (serious systematic trading shop)
- **Binding constraint:** **Adverse selection, cross-venue fragmentation & alpha decay management.**
- **Core pillars:**
  - **Proprietary Numeric Execution & Adverse-Selection Models:** Upgrade from rule-based passive execution to learned fill-probability, queue-position, and short-horizon adverse-selection models trained directly on tick/L2 data + **accumulated proprietary live fill/markout logs**.
  - **Multi-Venue Routing & Operational Resilience:** Smart order routing across venues/brokers, cross-asset margining/collateral efficiency, and zero single-venue or single-broker existential risk.
  - **Differentiable / Distilled Control:** Compact, tightly regularized cost-aware sizing & inventory controllers trained directly through net PnL / `MAX_P_cost` capture across assets.
  - **Live Attribution & Dynamic Allocation:** Real-time post-trade attribution splitting every live fill into Signal / Sizing / Execution leaks, driving automated pod risk reallocation as signals decay or regimes shift.
  - **Agentic Learning Engine (Non-Weight First):** Calibrated **Quant Critic Judge** trained on past research approvals/rejections; reward-weighted routing (cheap/fast models on mechanical inner loops, frontier models on formulation, synthesis, and critique).
- **Graduation Gate (H2 → H3):**
  - Measurable execution alpha (realized implementation shortfall / markouts consistently beat both naive taker and static passive baselines).
  - Multi-venue, multi-asset net profitability with resilient failover and automated decay detection.

---

### Horizon 3 — Scaling-Law Numeric Models & Internal Crossing
- **Illustrative scale:** ~\$100M–\$1B+ (institutional systematic fund)
- **Binding constraint:** **Capacity, nonlinear market impact & crowding.**
- **Core pillars:**
  - **Market Microstructure Foundation Models (Train Giant → Distill Tiny):** Pretrain large sequence/state-space numeric models on massive multi-asset tick/orderbook/options-surface streams; distill into ultra-fast deterministic live inference heads.
  - **Centralized Internal-Crossing & Impact Optimizer:** Jointly optimize alpha decay curves, nonlinear market impact (calibrated to proprietary fills), queue dynamics, and factor/crowding caps across dozens of disagreeing pods.
  - **Quality-Diversity Pod Breeding:** AlphaEvolve-style autonomous research fleets using MAP-Elites diversity (explicitly breeding pods orthogonal to the existing live book) plus continuous adversarial stress-testing for liquidity droughts and crowded unwinds.
  - **Institutional Capital Efficiency:** Prime brokerage / portfolio margin / cross-margining, treasury/carry optimization, and formal drawdown/liquidity governance.
  - **Optional Specialized Worker Models:** Only if swarm token spend or latency becomes a bottleneck, fine-tune small private models for internal API/tool plumbing while keeping frontier base models at the top as architects.
- **Graduation Gate (H3 → H4):**
  - Marginal Sharpe holds up as capital scales per incremental \$100M under real market impact.
  - Verified survival across major macro/liquidity shock events.

---

### Horizon 4 — Multi-Strategy & Liquidity Powerhouse *(Citadel Caliber)*
- **Illustrative scale:** \$1B–\$50B+
- **Binding constraint:** **Organizational compounding, exclusive flow/data & structural longevity.**
- **Core pillars:**
  - **Dual Engine:** Multi-strategy alpha pods paired with electronic market-making / principal liquidity provision (capturing spread + exclusive flow information).
  - **Ultra-Low-Latency Layer (where economically justified):** Hardware-accelerated (C++/FPGA) execution for distilled microstructure models on latency-sensitive venues.
  - **Industrial Unstructured-to-Structured Factory:** Only at scale (or for dedicated event pods), real-time LLM pipelines turning filings, transcripts, and supply-chain feeds into strictly point-in-time numeric features.
  - **Firm-Wide Compounding Governance:** Unified multiple-testing ledger, capital-allocation engine, and continuous learning loop across human researchers and autonomous AI pods.

---

## What NOT to Build Early (Premature Complexity Guardrails)

| Temptation | Why It Hurts Too Early | Wait Until |
| :--- | :--- | :--- |
| **Unstructured news / filings LLM alpha** | Distracts from core price/orderbook/execution edge; huge point-in-time data-hygiene burden. | H3–H4 (or dedicated event pod) |
| **Fine-tuning LLMs on past strategies for alpha** | Shrinks frontier reasoning breadth and bakes in stale market regimes; fold learnings into *numeric* models instead. | Never for alpha; H3+ only for high-volume tooling workers |
| **Colocation / FPGA / microsecond C++** | Zero ROI while signals operate on minutes-to-days and fills aren't latency-bound. | H3–H4 (only when live markouts prove latency is the #1 leak) |
| **Massive RL on synthetic market simulators** | Agents ruthlessly exploit simulator bugs ("simulator arbitrage") instead of real market physics. | H2–H3 as adversarial stress tests only, never final judge |
| **Complex multi-factor MVO on 1–2 weak signals** | Estimation error in covariance/expected returns destroys edge faster than `rank / vol`. | H1–H2 once 3+ genuinely distinct signals/pods exist |

---

## Current Orientation (2026-12-08)

| Asset / Capability | Current State | Immediate Next Move (H0 Focus) |
| :--- | :--- | :--- |
| **Codebase & Runtime** | `mm_v04` live/backtest; QuantPyLib v2 rewrite starting | Lock in multi-asset-native `core / live / research` 3-layer separation + import-lint boundary |
| **Data & Harness** | Tick + orderbook data available; `research-mcp` + `mm-knowledge` active | Build multi-asset + conservative passive-fill simulation, locked OOS holdout, trial-count tracking, and exact `MAX_P_cost` ruler in `research/harness/` |
| **Research Formulation** | `quant-formulation` skill + `MAX_P` + `fit -> learn -> generalize` framework | Point discovery at non-crypto multi-asset venues + passive execution as soon as v2 harness is live |
| **Proprietary Fill Loop** | Pre-sensor / pre-v2 live parity | Graduate 1 clean passive-execution baseline pod to tiny live canary on v2 and begin logging fill rates + 1s–1h markouts |
