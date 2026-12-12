"""Range-band models and scoring matching Part 1 BTC 1m definitions."""
from __future__ import annotations

from dataclasses import dataclass
import sys
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
import pandas as pd
from scipy.optimize import minimize

# Reuse Money Machine's canonical padded Wilder ATR indicator.
BACKEND_DIR = Path("/Users/destinguarnieri/Desktop/codebase/mm_v04/backend")
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.lib.indicators.volatility.atr_padded import ATR_P  # noqa: E402
from sources import INTERVAL_MS  # noqa: E402

REGIME_BINS = [-np.inf, 0.5, 1.0, 2.0, np.inf]
REGIME_LABELS = ["up to 0.5x", "0.5x to 1x", "1x to 2x", "above 2x"]


@dataclass(frozen=True, slots=True)
class QuantileFit:
    pred: NDArray[np.float64]
    intercept: float
    slopes: tuple[float, ...]


def build_feature_frame(bars: pd.DataFrame, interval: str) -> pd.DataFrame:
    """Compute completed-bar ATR features and contiguous next-bar endpoint targets."""
    step = pd.Timedelta(milliseconds=INTERVAL_MS[interval])
    h = bars["high"].to_numpy(dtype=np.float64)
    l = bars["low"].to_numpy(dtype=np.float64)
    c = bars["close"].to_numpy(dtype=np.float64)

    atr1 = ATR_P(h, l, c, 1)
    atr14 = ATR_P(h, l, c, 14)

    # Cross-check against exact Wilder EWM definition as in Part 1.
    prev_c = np.r_[c[0], c[:-1]]
    tr = np.maximum(h, prev_c) - np.minimum(l, prev_c)
    ref14 = pd.Series(tr).ewm(alpha=1.0 / 14.0, adjust=False).mean().to_numpy()
    np.testing.assert_allclose(atr14, ref14, rtol=1e-11)

    next_lo = bars["low"].shift(-1).to_numpy(dtype=np.float64)
    next_hi = bars["high"].shift(-1).to_numpy(dtype=np.float64)
    target_time = pd.to_datetime(bars["open_time"], unit="ms", utc=True) + step

    frame = pd.DataFrame(
        {
            "close": c,
            "atr1": atr1,
            "atr14": atr14,
            "atr1_bps": 10_000.0 * atr1 / c,
            "atr14_bps": 10_000.0 * atr14 / c,
            "rel_tr": np.where(atr14 > 0.0, atr1 / atr14, np.nan),
            "next_low": next_lo,
            "next_high": next_hi,
            "low_bps": 10_000.0 * (next_lo - c) / c,
            "high_bps": 10_000.0 * (next_hi - c) / c,
            "is_contiguous_next": bars["is_contiguous_next"].to_numpy(dtype=bool),
        },
        index=target_time,
    )
    frame.index.name = "target_time"
    return frame[frame["is_contiguous_next"] & np.isfinite(frame["rel_tr"])].copy()


def lin_quantile(
    x_train: NDArray[np.float64],
    y_train: NDArray[np.float64],
    x_test: NDArray[np.float64],
    q: float,
) -> QuantileFit:
    """Smoothed pinball-loss linear quantile regression (exact Part 1 pilot.py solver)."""
    mean = x_train.mean(axis=0)
    scale = np.where(x_train.std(axis=0) > 1e-12, x_train.std(axis=0), 1.0)
    design = np.column_stack((np.ones(len(x_train)), (x_train - mean) / scale))
    design_t = np.column_stack((np.ones(len(x_test)), (x_test - mean) / scale))

    def loss(beta: NDArray[np.float64]) -> tuple[float, NDArray[np.float64]]:
        residual = y_train - design @ beta
        norm = np.hypot(residual, 0.001)
        value = (q - 0.5) * residual + 0.5 * norm
        grad = -(design.T @ ((q - 0.5) + 0.5 * residual / norm)) / len(y_train)
        return float(value.mean()), grad

    start = np.zeros(design.shape[1], dtype=np.float64)
    start[0] = float(np.quantile(y_train, q))
    fit = minimize(
        loss,
        start,
        jac=True,
        method="L-BFGS-B",
        options={"ftol": 1e-13, "gtol": 1e-7, "maxiter": 300},
    )
    if not fit.success:
        raise ArithmeticError(f"lin_quantile failed at q={q}: {fit.message}")

    # Recover raw-feature linear coefficients for interpretability.
    raw_slopes = fit.x[1:] / scale
    raw_intercept = float(fit.x[0] - np.dot(raw_slopes, mean))
    return QuantileFit(
        pred=design_t @ fit.x,
        intercept=raw_intercept,
        slopes=tuple(float(v) for v in raw_slopes),
    )


def score_band_prices(
    test: pd.DataFrame,
    low_px: NDArray[np.float64],
    high_px: NDArray[np.float64],
    eps_rel: float = 1e-12,
) -> dict[str, float | int]:
    """Compute standardized containment, breach, width, and endpoint MAE metrics."""
    close = test["close"].to_numpy(dtype=np.float64)
    next_lo = test["next_low"].to_numpy(dtype=np.float64)
    next_hi = test["next_high"].to_numpy(dtype=np.float64)

    eps = np.maximum(1e-12, eps_rel * close)
    k = 10_000.0 / close
    dlo = (low_px - next_lo) * k
    dhi = (high_px - next_hi) * k
    below = next_lo < (low_px - eps)
    above = next_hi > (high_px + eps)

    mean_width = float(((high_px - low_px) * k).mean())
    actual_width = float(((next_hi - next_lo) * k).mean())
    inverted = int((low_px > high_px).sum())

    return {
        "n": int(len(test)),
        "coverage": float((~(below | above)).mean()),
        "low_breach": float(below.mean()),
        "high_breach": float(above.mean()),
        "both_breach": float((below & above).mean()),
        "low_mae": float(np.abs(dlo).mean()),
        "high_mae": float(np.abs(dhi).mean()),
        "endpoint_mae": float((np.abs(dlo) + np.abs(dhi)).mean() / 2.0),
        "center_mae": float(np.abs((dlo + dhi) / 2.0).mean()),
        "width_mae": float(np.abs(dhi - dlo).mean()),
        "mean_width_bps": mean_width,
        "actual_width_bps": actual_width,
        "width_ratio": mean_width / actual_width if actual_width > 0.0 else float("nan"),
        "inverted": inverted,
    }


def _pinball_loss(y_true: NDArray[np.float64], y_pred: NDArray[np.float64], q: float) -> float:
    diff = y_true - y_pred
    return float(np.maximum(q * diff, (q - 1.0) * diff).mean())


def evaluate_slice(
    train: pd.DataFrame,
    test: pd.DataFrame,
    meta: dict[str, object],
    cal_window: pd.DataFrame | None = None,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Fit all confirmed models strictly on train and score on test + rel_tr regimes."""
    c_test = test["close"].to_numpy(dtype=np.float64)
    atr1_t = test["atr1"].to_numpy(dtype=np.float64)
    atr14_t = test["atr14"].to_numpy(dtype=np.float64)
    y_lo_tr = train["low_bps"].to_numpy(dtype=np.float64)
    y_hi_tr = train["high_bps"].to_numpy(dtype=np.float64)
    y_lo_te = test["low_bps"].to_numpy(dtype=np.float64)
    y_hi_te = test["high_bps"].to_numpy(dtype=np.float64)

    x14_tr = train[["atr14_bps"]].to_numpy(dtype=np.float64)
    x14_te = test[["atr14_bps"]].to_numpy(dtype=np.float64)
    xdual_tr = train[["atr1_bps", "atr14_bps"]].to_numpy(dtype=np.float64)
    xdual_te = test[["atr1_bps", "atr14_bps"]].to_numpy(dtype=np.float64)

    # Fit quantile models strictly on train.
    q10_14 = lin_quantile(x14_tr, y_lo_tr, x14_te, 0.1)
    q90_14 = lin_quantile(x14_tr, y_hi_tr, x14_te, 0.9)
    q50_lo_14 = lin_quantile(x14_tr, y_lo_tr, x14_te, 0.5)
    q50_hi_14 = lin_quantile(x14_tr, y_hi_tr, x14_te, 0.5)

    q10_dual = lin_quantile(xdual_tr, y_lo_tr, xdual_te, 0.1)
    q90_dual = lin_quantile(xdual_tr, y_hi_tr, xdual_te, 0.9)

    # Calibrated symmetric 80% multiplier on cal_window (defaults to train).
    cal = train if cal_window is None else cal_window
    reach = np.maximum(
        cal["close"].to_numpy() - cal["next_low"].to_numpy(),
        cal["next_high"].to_numpy() - cal["close"].to_numpy(),
    )
    k_mult = float(np.quantile(reach / cal["atr14"].to_numpy(), 0.8, method="higher"))

    def bps_to_px(offset_bps: NDArray[np.float64]) -> NDArray[np.float64]:
        return c_test * (1.0 + offset_bps / 10_000.0)

    q10_px, q90_px = bps_to_px(q10_14.pred), bps_to_px(q90_14.pred)
    q_half = (q90_px - q10_px) / 2.0

    models: dict[str, tuple[NDArray[np.float64], NDArray[np.float64], dict[str, float]]] = {
        "fixed_atr14": (c_test - atr14_t, c_test + atr14_t, {"k_multiplier": 1.0}),
        "fixed_atr1": (c_test - atr1_t, c_test + atr1_t, {"k_multiplier": 1.0}),
        "q10_q90_atr14": (
            q10_px,
            q90_px,
            {
                "low_pinball10": _pinball_loss(y_lo_te, q10_14.pred, 0.1),
                "high_pinball90": _pinball_loss(y_hi_te, q90_14.pred, 0.9),
                "q_intercept_lo": q10_14.intercept,
                "q_slope_lo": q10_14.slopes[0],
                "q_intercept_hi": q90_14.intercept,
                "q_slope_hi": q90_14.slopes[0],
            },
        ),
        "q10_q90_atr14_centered": (c_test - q_half, c_test + q_half, {}),
        "calibrated_sym_atr14": (
            c_test - k_mult * atr14_t,
            c_test + k_mult * atr14_t,
            {"k_multiplier": k_mult},
        ),
        "q10_q90_dual_atr": (
            bps_to_px(q10_dual.pred),
            bps_to_px(q90_dual.pred),
            {
                "low_pinball10": _pinball_loss(y_lo_te, q10_dual.pred, 0.1),
                "high_pinball90": _pinball_loss(y_hi_te, q90_dual.pred, 0.9),
            },
        ),
        "q50_atr14": (bps_to_px(q50_lo_14.pred), bps_to_px(q50_hi_14.pred), {}),
    }

    slice_rows: list[dict[str, object]] = []
    regime_rows: list[dict[str, object]] = []
    regime_bucket = pd.cut(test["rel_tr"], REGIME_BINS, labels=REGIME_LABELS)

    for model_name, (lo_px, hi_px, extras) in models.items():
        row = {**meta, "model": model_name, **score_band_prices(test, lo_px, hi_px), **extras}
        slice_rows.append(row)

        if model_name in ("fixed_atr14", "q10_q90_atr14", "calibrated_sym_atr14", "q10_q90_dual_atr"):
            for label in REGIME_LABELS:
                mask = (regime_bucket == label).to_numpy()
                if mask.sum() == 0:
                    continue
                sub = test.iloc[mask]
                regime_rows.append(
                    {
                        **meta,
                        "model": model_name,
                        "regime": label,
                        **score_band_prices(sub, lo_px[mask], hi_px[mask]),
                    }
                )

    return slice_rows, regime_rows
