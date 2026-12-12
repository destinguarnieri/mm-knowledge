# Money Machine Operating Context

Status: draft (2026-12-08)

Durable company frame for agents and collaborators. This page defines who Money Machine Labs is, how we think about markets, and how work is separated. Active work, experiments, and authorizations live elsewhere.

## Identity & Objective

Money Machine Labs is a proprietary quantitative trading and AI research company.

- Today we trade our own capital (no outside fund or retail product at current horizons; long-term external vehicles belong to later stages — see [[company/worldview|Worldview & Long-Term Architecture]]).
- Long-term ambition: scale from a nimble systematic prop shop into a Citadel-caliber multi-strategy powerhouse across liquid asset classes.
- Operating objective: **positive net realized live P&L after all costs.**

## Core Quantitative Philosophy

- **Work backwards from `MAX_P`:** Measure cost-adjusted maximum extractable value (`MAX_P_cost`) and diagnose where capture leaks rather than guessing blindly. See [[trading/concepts|Trading Concepts]].
- **Three equal legs — Signal, Sizing, Execution:** Each drives roughly a third of profitability. Passive/cost-aware execution and inventory control are first-class alpha, not afterthoughts.
- **Internal Podshop:** Uncorrelated pods across horizons, mechanisms, and asset classes can disagree at the same timestamp and compound together.
- **Multi-asset native:** Deploy capital where liquidity, cost structure, and risk-adjusted edge are strongest—never stay anchored to one market or venue out of habit.
- **Frontier LLMs as research multipliers; numeric models as the compounding asset:** Use frontier models freely from first principles during discovery; fold proprietary fills, markouts, and validated learnings into quantitative models and honest evaluators.
- **Fit, learn, generalize — then verify:** Separate mechanism capacity (can it capture edge on a slice?) from out-of-sample generalization (invariants and state-dependent laws), and keep holdouts strictly untouched against search bias.

## Operating Modes

- **Discovery / Research:** High agent autonomy, clean-room first principles, fast falsifiable tests. Pursue real signal aggressively and kill weak hypotheses cleanly—complexity must beat a simple baseline after costs.
- **Live Capital / Execution:** Low agent autonomy. Explicit authorization from Destin is required for any live runtime, account, order, position, risk, secret, or deployment mutation. Enforce strict safety rules at the code boundary (`live/AGENTS.md`).
- **Infrastructure / Enablement:** Exists to accelerate hypothesis-to-truth speed and preserve simulator-to-live parity.

## What Counts as Progress

- Verified live evidence, proprietary fill/markout data, and positive net realized P&L after costs.
- Faster, more honest research loops (calibrated simulation, clean causal evaluation).
- Real edges understood mechanically and moved toward capture—or non-edges killed early without wasted trials.
- Uncorrelated pods compounding at the portfolio level.

*(Progress is not document volume, ticket count, or sophistication that fails to beat a simple baseline after costs.)*

## Navigation

- Founder worldview & endgame architecture: [[company/worldview|Worldview & Long-Term Architecture]]
- Strategic horizons & scaling gates: [[company/scaling-roadmap|Scaling Roadmap]]
- Core market concepts: [[trading/concepts|Trading Concepts]]
- Current pickup state: [[sessions/current-checkpoint|Current Checkpoint]] (and the Research Journal MCP for adopted studies)
