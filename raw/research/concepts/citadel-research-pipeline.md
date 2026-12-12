2. If I were Citadel with unlimited compute, what I'd build right now

At Citadel's scale, compute isn't the bottleneck—signal-to-noise ratio, adverse selection, lookahead discipline, and capacity/market impact are. With unlimited compute plus their proprietary data (full L3 orderbooks, decades of proprietary fill/markout logs, global cross-asset tick data), here is the 6-part frontier stack I'd build:

1. Foundation Models for Market Microstructure (Train Huge → Distill Tiny)

Unlike daily bars (tiny sample size), L3 orderbook events + cross-venue trades + options surfaces have trillions of tokens—actual scaling-law territory.

Pretrain massive sequence / state-space models on raw multi-asset market microstructure to predict conditional distributions: queue depletion, short-horizon adverse selection, cross-venue lead-lag, and vol/correlation surfaces.
Distill those giant models down into tiny, deterministic C++/FPGA heads that run in microseconds for live quoting and execution. (Unlimited compute at train time; ruthless latency budget at inference time.)
2. Industrial Point-in-Time Unstructured Alpha Factory (Where Claude Actually Shines)
Run frontier LLMs continuously across every filing, earnings call, supply-chain graph, patent, court docket, central bank speech, and local-language news feed—converting text into strictly point-in-time timestamped numeric features (zero future leakage).
Feed those structured features into cross-sectional statistical/ML alpha models alongside price and flow signals—never letting the LLM place trades directly.
3. Centralized Internal-Crossing & Differentiable Execution Optimizer

Citadel's superpower is literally your "Internal Podshop" concept at $60B+ scale: netting hundreds of disagreeing pods internally so they don't pay external spread to trade against each other.

With unlimited compute: jointly optimize alpha decay curves + nonlinear market impact + queue dynamics + factor/crowding caps in one differentiable portfolio/execution layer, calibrated directly on Citadel's proprietary fill and adverse-selection logs (data nobody else on earth has).
4. Autonomous Research Swarms + Firm-Wide "Overfitting Accounting"
Give every quant researcher an AlphaEvolve-style agent swarm (powered by frontier LLMs) to generate orthogonal features, clean datasets, run ablations, and diagnose failure modes overnight.
The mandatory guardrail when compute is unlimited: Infinite compute + autonomous LLMs will overfit every dataset on earth by Tuesday unless you pair it with:
A point-in-time data engine where lookahead bias is structurally impossible.
A firm-wide multiple-testing ledger counting every trial every human and agent has ever run on a dataset—automatically raising the statistical bar as search depth grows.
Mandatory live small-capital canary incubation before scaling.
5. Adversarial Stress-Testing & Crowded-Unwind Simulators
Instead of naively training RL on synthetic price data (which just exploits simulator bugs), use massive compute to run adversarial red-teaming on the live book: "Find the realistic liquidity-drought, correlation-to-1, or crowded-pod-unwind scenario that breaks our margin or execution assumptions."
6. Real-Time Live Markout Attribution (Your MAX_P + Learning Engine Loop)
Decompose every single live fill across markout horizons (100ms, 10s, 5m, 1d) into Signal error vs. Sizing/Risk error vs. Execution/Adverse-selection leak.
Fold those residuals continuously back into updating the impact/execution models and dynamically reallocating capital across pods as signals decay.