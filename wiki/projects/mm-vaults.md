# MM Vaults

Status: in progress

## Purpose and scope

MM Vaults is a standalone research and allocation dashboard for native HyperCore vaults. The app lives in the sibling `mm-vaults` repo and runs independently of MM’s trading UI. Destin selected two objectives on November 30, 2026.

1. **Mine alpha from the best managers.** Study entries, exits, sizing, inventory changes and instrument selection. Test whether an observed behaviour predicts subsequent after-cost returns using information available when MM could have acted. Record which decisions are visible in the fills and which remain hypotheses. MM keeps its own strategies out of public vaults because visible orders and fills can reveal sizing, entries and exits.
2. **Allocate MM’s proprietary capital.** MM would be the depositor and hold the underlying vault positions directly from its own account. Rank investable vaults and model spreading MM’s own balance across roughly the top 100–200. This is a candidate breadth to test. The investable count, overlap, capacity and returns after commissions, lockups and rebalancing determine how many positions make sense. Current work covers research and portfolio modelling. Capital deployment is a separate decision.

Focus on open vaults that actually trade and on the last week through six months. Use recent fills or traded volume to identify activity, including related trading children for a parent. For deposits, additionally check whether the vault is accepting capital. Closed or dormant vaults have low collection priority. Retain earlier observations when a tracked manager closes or goes quiet so subsequent performance reviews reflect what happened.

## Data sources and coverage

| Source | Use | Coverage constraint |
| --- | --- | --- |
| Mainnet vault directory, HTTP GET | Discover addresses, leaders, TVL, native APR, creation times, closure and relationships | Frontend feed with an observed schema. The Nov 30, 2026 check found 3,042 open and 6,438 closed. Discover dynamically. |
| Info API, `vaultDetails` | Same-window timestamped dollar PnL and equity histories, fees and relationships | Windows have different sampling and potentially different PnL origins. Keep the source window and both series. |
| Info API, `clearinghouseState` | Signed position sizes, position values, entry price and unrealized PnL | Per-address snapshot with its own timestamp. For a parent vault, child positions may be necessary to describe total exposure. |
| Info API, `userNonFundingLedgerUpdates` | Investigate deposits, withdrawals and commissions for higher-confidence returns | Qualify completeness, direction and withdrawal costs on each supported event type before using for return attribution. |

Public data reads require no wallet. [Vault directory](https://stats-data.hyperliquid.xyz/Mainnet/vaults) · [Info API](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint) · [Perpetuals](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint/perpetuals) · [Vault architecture](https://hyperliquid.gitbook.io/hyperliquid-docs/hypercore/vaults)

## User experience

The baseline home page opens on vaults flagged open, sorted by TVL. Recent trading activity is a separate qualification. Search name or address, filter by status and capital, sort performance columns and page through results. Preserve filters in the URL. A vault detail link opens directly and shows ownership, status, age, native APR, commission, dollar PnL and equity history, period metrics, coverage and latest collected positions. Distinguish a flat account from an account awaiting a position snapshot. Report stale observations with their timestamps. A researcher should be able to inspect the last successful snapshot offline.

## Architecture and ownership

One Python collector writes a dedicated SQLite database. A local Python HTTP service reads from that database and serves HTML, CSS and JavaScript from the same origin. The browser never fans out across Hyperliquid accounts. Static assets and the read-only API live together for a one-command local launch. The MM trading backend, its credentials and its database are independent of this app.

## Collection, storage and recovery

Use the normalized vault address as identity. Store first/last seen, source observation times and explicit closure state. Keep closed vaults discoverable. A directory refresh cannot infer closure from an omitted row. Deduplicate observations and update latest detail, its history and its derived values atomically. Preserve the last good snapshot on error. Track outbound request weight, bound retries and use oldest eligible vaults first so a stopped sweep can resume. Retain time-stamped history for point-in-time research and distinguish collection time from market observation time.

The default single-host operating budget is 240 weight/minute for Info calls. At 20 weight per detail, 3,042 vaults need 60,840 weight, about 4 h 14 min at that budget before retries or competing requests. Use this as a full-directory cost reference. Prioritize continuous collection for the active universe, record changes to positions, flows, fills, marks and deposit eligibility with source times, and recover gaps by block. The existing position table keeps the latest response. Always-on history is a target capability. [Hyperliquid rate limits](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/rate-limits-and-user-limits)

## Historical coverage and data ownership

In the November 30 local capture, HLP’s `allTime` equity chart had 104 points from May 2023 onward. Across its four native windows there were equity observations on 7/7, 30/30, 36/90 and 42/180 completed UTC days. HLP had an observation within one hour of all 31 midnight boundaries needed for 30 daily intervals. Growi HF also covered 30/30 calendar days, but only 20/31 of those boundaries. A dated observation establishes coverage at its timestamp. It does not by itself establish a return adjusted for deposits and withdrawals. The documented clearinghouse call gives current positions and margin. [Vault portfolio API](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint#retrieve-details-for-a-vault) · [Clearinghouse and ledger APIs](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint/perpetuals)

For return, volatility, Sharpe and daily-close drawdown, build daily returns from reconciled unit NAV or valuations at each external flow. Show 7-day performance and prioritize 30/90/180-day risk comparisons with explicit coverage. Preserve gaps. For direct backfill, HL publishes blocks, fills and non-trade events including transfers and funding. A provider can supply older observations it recorded itself or a series it reconstructed. Verify opening state, flows, marks, timing and gaps over the same addresses and dates before relying on either route. Provider data is acceptable for backfill and independent checks. Keep the method and raw-source path reproducible where inputs survive. [HL archives](https://hyperliquid.gitbook.io/hyperliquid-docs/historical-data) · [Trading Strategy data methodology](https://tradingstrategy.ai/docs/overview/defi-vault-data.html) · [Vike vault data](https://vike.io/data/hyperliquid/vaults)

## Baseline metrics and eligibility

- Publish reported APR and USD TVL as exchange fields. Show changes in dollar PnL within a single source window.
- Use trailing complete UTC days for 30- and 90-day comparisons. With matched equity and PnL samples, change in equity minus change in PnL estimates net external flow. Offset transfers within one interval can cancel, so a near-zero residual permits at most a labeled estimate. Disclose the sampling convention, eligible days, and exclusions. Missing coverage or material unexplained flows produces an unavailable percentage.
- Compound eligible daily returns. Calculate daily-close drawdown from the compounded index and worst day from the minimum daily return. Track closure, loss of capital and recapitalization separately. Show manager commission and keep vault-level returns distinct from depositor-level outcomes.
- The initial design considered two approaches. Reconcile complete timestamped flows and valuations for investable rankings. Exact time-weighted return requires unit NAV or valuations at each external flow. Modified Dietz with endpoint valuations remains a diagnostic estimate outside those rankings. Validate with opening equity 100, a gain to 110, an external deposit of 100 and closing equity 231. Two 10% subperiods compound to 21% on $31 trading PnL.
- Keep closed funds in historical cohorts and require point-in-time observations before offering historical rankings. Link parent and child addresses. Aggregate TVL and exposure only after checking their accounting scope. [Vault depositor economics](https://hyperliquid.gitbook.io/hyperliquid-docs/hypercore/vaults/for-vault-depositors-legacy)

## Work packages and dependencies

| Owner | Deliverable | Acceptance |
| --- | --- | --- |
| Collector agent | Schema, bulk discovery, history and position reads, paced CLI | Repeat a fixture without duplication, interrupt a sweep, retain last good data, distinguish closed from absent |
| Metrics agent | Pure performance calculations with deterministic fixtures | Deposit-only growth is never counted as trading return; missing days and incompatible windows cannot enter rankings; drawdown and units match hand calculations |
| Frontend agent | Leaderboard and bookmarkable detail page against fixed contracts | Search/filter/sort/page, reload a deep link, inspect the series and distinguish missing, stale and flat positions |
| Orchestrator | Read API, query validation, integration tests, local setup and source verification | Run from an empty database, ingest public data, verify an open and a closed case, exercise both views and report coverage |

Agree on field names, units, time zone, missing-value semantics and sort order first. The three packages can then proceed in parallel. Merge through the HTTP API, run the integrated checks, and reconcile data coverage before enabling broader collection.

## Local build and verification · November 30, 2026

The standalone app is in the sibling `mm-vaults` repository. The implementation uses Python standard-library HTTP and SQLite plus a dependency-free browser frontend. Local entry points are `python3 server.py` and `python3 refresh.py`. The latter collects one bounded batch by default and supports repeated foreground collection. See the repository README for startup, refresh, restart and backup instructions.

| Delivered coverage | Verified result |
| --- | --- |
| Native directory | 9,480 distinct addresses, comprising 3,042 open and 6,438 closed |
| Bulk performance | All 9,480 had usable day, week, month and all-time dollar PnL, a monthly PnL chart and a sampled monthly dollar drawdown |
| Detailed portfolio and positions | Saved 13 portfolio responses including an explicitly closed vault, plus five current position snapshots. All 18 public reads succeeded. |
| Estimated 30d / 90d percentages | Zero of the 13 seeded histories qualified. The separate estimates view preserves gaps when flow or timing checks fail. |
| Local verification | 26 offline tests passed across collection, refresh, metrics and API. Verified the populated home page and HLP detail in a browser, including its charts, address-level positions and child links. |

The default leaderboard sorts by TVL and includes monthly USD PnL, the largest sampled decline in monthly USD PnL, reported APR and age. Dollar drawdown is expressed as a positive amount from a running peak. Its chart uses sample order because the directory lacks per-point timestamps. The detail page also shows the remaining directory windows, including for vaults awaiting a full portfolio fetch. The observed figures above describe the initial seed. A recurring service and the full detailed sweep are separate operational milestones.

## Existing implementations reviewed November 30, 2026

**Trading Strategy is a contract reference only.** Destin considers its roughly $50k scale too small to benchmark MM’s returns, allocation or capacity. MM’s private depositor account has no need for this operator’s investor-facing wrapper. Its published HyperAI strategy ranks native vaults using trailing CAGR and Sortino, sizes against risk and capacity, and rebalances every two days with up to six core positions. It exposes the strategy source. Its Lagoon contract is on HyperEVM and holds its underlying investments through a Safe on HyperCore. The wrapper and the investable universe are distinct. [Product](https://tradingstrategy.ai/strategies/hyper-ai) · [Strategy source](https://tradingstrategy.ai/strategies/hyper-ai/source) · [Deployed contract](https://hyperevmscan.io/address/0xC723aDd84EE4646044ff28e552808E0a3ac48b54)

**Independent holdings check.** At 10:38 p.m. ET on November 30, a read-only `safe()` call on the published wrapper returned `0xa8f8debb722c6174b814b432169bf569603f673f`. Hyperliquid’s `userVaultEquities` for that address returned 61 positive balances totalling $47,363. Five exceeded $1,000 and accounted for 99.6% of the underlying vault equity: FuturAI Labs – High Sharpe, Low Volatility, Titan Vault, HyperNeutral #1, Crypto Trading Channel and Buyback Spread Engine. The sixth largest held about $82. This verifies investments across native vaults at one point in time. Vault equity excludes cash elsewhere in the fund and gives no evidence of historical performance by itself. [Wrapper and operator](https://tradingstrategy.ai/strategies/hyper-ai/info) · [HL holdings query](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint#retrieve-a-users-vault-deposits)

**Depositor-side comparison.** HL Vaults ranks depositor wallets and documents their cross-vault exposures and outcomes. Its vault grid documents ROI, APR, maximum drawdown, leverage and directional bias. Its public column and risk references do not list Sharpe. The documented APY-to-maximum-drawdown ratio measures a different risk. [Column reference](https://docs.hlvaults.com/reference/column-reference/) · [Risk metrics](https://docs.hlvaults.com/reference/risk-metrics/) A wallet’s holdings reveal allocations. Establishing beneficial ownership of the money requires separate evidence. The review did not identify a disclosed proprietary desk with 100–200 material native vault holdings. [HL Vaults](https://docs.hlvaults.com/) · [Depositor leaderboard fields](https://docs.hlvaults.com/reference/leaderboard-columns/)

**Other comparisons.** Altcopy publishes a mechanical basket filtered for activity and deposit eligibility. Its November 16 update counted 14 constituents; the composition is documented and independently verifying funded weights remains open. HyperliquidVaults.com displayed 169 qualified candidates when reviewed. Its score uses 30/90/180-day performance and its own stored observations. These are references for membership, ranking and coverage. For alpha research, Astraeus published a reverse-engineering study of a vault’s laddered mean-reversion trades. Read it alongside the manager’s response about instrument selection and risk rules that fills alone cannot reveal. The study is a hypothesis source; MM has not reproduced its results. [Altcopy index rules](https://altcopy.trade/how-the-altcopy-index-works/) · [Altcopy weekly archive](https://altcopy.trade/) · [Vault screener](https://hyperliquidvaults.com/) · [Scoring methodology](https://hyperliquidvaults.com/methodology) · [Astraeus study](https://x.com/AstraeusCap/status/2120324641956790311) · [Manager response](https://x.com/FMChain_/status/2120470530176254249)

**Breadth in our own capture.** Of 3,034 open addresses with directory relationship `normal`, 190 had at least $10k TVL, 81 had at least $50k and 62 had at least $100k. No open address was exactly at $10k. Counting all 3,042 open addresses gives 198 above $10k, including the HLP parent and seven children. Of the 3,034 standalone vaults, 2,612 were below $1k and 190 (6.3%) exceeded $10k. Open is the directory status. Recent trading and acceptance of new deposits require separate checks. The 100–200 target reaches far into the smaller vaults. The search found public examples of both MM objectives, while a funded portfolio with 100–200 material underlying native vaults remains unverified.

## Vaults on other perp exchanges

On November 30, 2026 we compared venues for MM's proprietary allocation and manager research. The thresholds below use strict USD TVL cutoffs. Directory status alone does not establish recent trading, acceptance of new capital, or a distinct manager.

| Venue | Product and observed breadth | Data for MM |
| --- | --- | --- |
| Lighter | Approved operators can run public pools. Paginating the mainnet USDC directory returned 348 unique pools. Of 84 active user pools, 8 exceeded $10k TVL, 6 exceeded $50k and 5 exceeded $100k. These counts exclude protocol pools, including the roughly $87.8M LLP. | The directory supplies Sharpe. The account record for Edge & Hedge (L/S Factors) contained 439 share-price observations and 438 daily returns for independently computing rolling metrics. [Operator docs](https://docs.lighter.xyz/trading/public-pools) · [Directory API, first page](https://mainnet.zklighter.elliot.ai/api/v1/publicPoolsMetadata?filter=all&index=281474976710655&limit=100) · [Example pool account](https://mainnet.zklighter.elliot.ai/api/v1/account?by=index&value=281474976688087) |
| Paradex | Joining the mainnet directory to vault summaries by address yielded 1,048 active user vaults. Two exceeded $10k TVL, Crypto Vault Omega (about $134k) and BTC_Grid&Ladder (about $10.5k). Both recorded 30-day trading volume. The four active protocol vaults are counted separately. | Summary records include share price, ROI, drawdown and trailing trading volume. There is also a historical data endpoint. [Directory](https://api.prod.paradex.trade/v1/vaults) · [Summary data](https://api.prod.paradex.trade/v1/vaults/summary) · [History API](https://docs.paradex.trade/api/prod/vaults/get-historical-data) |
| GRVT | GRVT supports manager-run strategies and its own liquidity pool, GLP. PerpVault tracked six GRVT products above its $25k floor, including GLP and two bundles. This is third-party coverage. The number of distinct managers requires separate verification. | Share prices support return comparisons. Track bundle constituents before counting underlying strategies. [GRVT Strategies](https://help.grvt.io/en/articles/11424324-what-are-grvt-strategies) · [GRVT API](https://api-docs.grvt.io/grvt_strategies/) · [PerpVault GRVT screen](https://perpvault.com/grvt-vaults) |
| Extended | Its documented USDC vault issues XVS shares and deploys capital into market making and liquidations. We found no public directory of independent managers. | Potential exchange liquidity-strategy benchmark. [Extended vault](https://docs.extended.exchange/extended-resources/vault) |
| Variational | Omni's OLP acts as the counterparty to traders. The team seeded it and describes community deposits as a future possibility. We found no public manager directory or confirmed public OLP deposits. | Revisit if deposit access changes. [OLP documentation](https://docs.variational.io/omni/the-omni-liquidity-provider-olp) |

PerpVault already provides cross-exchange discovery and flow-adjusted comparisons. Its directory mixes protocol liquidity products, manager strategies and bundles. Compare like products and verify candidates against the venue before counting deployable breadth. [Platform coverage](https://perpvault.com/platforms) · [Methodology](https://perpvault.com/methodology.html)

## Next research comparison

Reconstruct daily returns for a small group of active managers over a common 180-day window. Compare direct HL records with one provider and document the intervals that reconcile. Then count eligible managers at several capital sizes and test whether adding the next tier improves after-cost results or mainly adds correlated exposure. Altcopy’s dated baskets provide a reference for historical membership. Retain the HyperAI contract lookup as an implementation reference. Preserve the alpha question separately by testing a candidate trading behaviour on subsequent unseen fills.
