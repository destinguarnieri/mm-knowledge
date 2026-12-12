# Execution

Status: draft
Updated: 2026-11-30

A running note on how we enter, adjust, and exit positions. The companion [Sizing note](../sizing/sizing.md) covers how we choose a target position. The execution question is how and when to trade from current inventory toward that target.

## Shared markout principle

Across these execution types, the distance used to price inventory out from a fill is **trade cost + minimum required profit + extra based on forecast**.

## Execution types

- Twap Chase N Go
- Smash n Grab
- Bid Trend
- Range Maker
- Opp Bid

### Twap Chase N Go

Use only when you have a directional bias. Combine TWAP (time-weighted average price) with a chase limit, then quote each fill back into the book.

1. **TWAP.** Spread the intended entry over time in the direction of the bias.
2. **Chase limit.** For each entry, post a buy at the best bid or a sell at the best ask. Whenever the best bid or ask changes, update the limit to the current best price on its side. If the order is still unfilled after N seconds, either cancel it or take liquidity.
3. **After a fill.** Mark out from the fill price and post a limit order on the opposite side of the book. Quote above a buy fill or below a sell fill.

### Smash n Grab

**Directional bias only.** Taker strategy. **Tag:** Aggressive.

Market in → mark it out. Keep taking inventory over time with market orders in the direction of the bias. For each fill, use the shared markout distance to price the inventory one bar forward, above the fill for a buy, below the fill for a sell.

### Bid Trend

**Directional bias required.** Tag: Passive Trend.

Provide liquidity between the current price and the chosen trend line. With a long bias, rest bids between price and a trend line below it. With a short bias, rest offers between price and a trend line above it.

After a fill, quote the inventory back **away from the trend line**, using the shared markout distance measured from the fill. A filled bid becomes an offer above the buy price. A filled offer becomes a bid below the sell price.

![Bid Trend chart with shaded areas showing where limit orders could be placed](../../../../raw/research/concepts/bid-trend-limit-order-zones.png)

### Range Maker

**Directional bias optional.** Tag: Passive.

The premise is that the next candle’s trading range is easier to estimate than its exact return. A range lets the trader consider a distribution of possible prices within the candle, even when its closing direction is uncertain. The trader chooses how to estimate the range and how to translate it into quotes.

Like traditional market making, Range Maker aims to capture the bid–ask spread. It places multiple resting limit orders at different prices across the estimated range.

- **Neutral bias (bias = 0).** Quote both sides of the range with bids and offers.
- **Directional bias (bias ≠ 0).** Quote only the side that builds inventory in the direction of the bias. With a long bias, post bids until there is inventory to offer. With a short bias, post offers until there is short inventory to buy back. Once inventory is available, quote it on the opposite side.

### Opp Bid

**Directional bias required.** Build inventory when a candle moves against the bias. Distribute that inventory when a candle moves with the bias.

| Bias | Accumulate | Distribute |
|---|---|---|
| Long | Buy on red candles | Sell long inventory on green candles |
| Short | Sell short on green candles | Buy back short inventory on red candles |

Opp Bid can overlap with other execution types because the candle rule leaves order choice to the strategy. The strategy uses its signals or forecast of market state to choose how to enter and exit. Examples include entering at market and exiting with a limit order, or entering with a chase limit and exiting at market. Other combinations fit the same premise.
