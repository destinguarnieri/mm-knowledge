"""Venue-agnostic OHLCV source loader and SHA-256 verified Binance USD-M fetcher."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from time import sleep
from typing import Protocol
from urllib.error import HTTPError
from urllib.request import urlopen

import numpy as np
import pandas as pd

INTERVAL_MS: dict[str, int] = {
    "1m": 60_000,
    "5m": 300_000,
    "15m": 900_000,
    "30m": 1_800_000,
    "1h": 3_600_000,
    "4h": 14_400_000,
    "1d": 86_400_000,
}

BINANCE_UM_BASE = "https://data.binance.vision/data/futures/um"
BINANCE_KLINE_COLS = [
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "close_time",
    "quote_volume",
    "count",
    "taker_buy_volume",
    "taker_buy_quote_volume",
    "ignore",
]


def _read_kline_zip(path: Path) -> pd.DataFrame:
    """Read a Binance Vision kline zip whether or not it includes a header row."""
    import zipfile

    with zipfile.ZipFile(path) as zf:
        csv_name = zf.namelist()[0]
        with zf.open(csv_name) as fh:
            first_line = fh.readline().decode("utf-8", errors="replace").strip()
    has_header = first_line.startswith("open_time")
    if has_header:
        return pd.read_csv(path)
    return pd.read_csv(path, header=None, names=BINANCE_KLINE_COLS)


@dataclass(frozen=True, slots=True)
class LoadedSeries:
    venue: str
    symbol: str
    interval: str
    bars: pd.DataFrame
    gap_count: int
    archive_count: int
    sources_manifest: Path | None


class OHLCVSource(Protocol):
    def load(
        self, symbol: str, interval: str, start_month: str, end_month: str
    ) -> LoadedSeries: ...


def month_range(start_month: str, end_month: str) -> list[str]:
    """Inclusive list of YYYY-MM strings from start_month through end_month."""
    sy, sm = (int(p) for p in start_month.split("-"))
    ey, em = (int(p) for p in end_month.split("-"))
    months: list[str] = []
    y, m = sy, sm
    while (y, m) <= (ey, em):
        months.append(f"{y:04d}-{m:02d}")
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return months


def _http_get(url: str, retries: int = 4) -> bytes:
    for attempt in range(retries):
        try:
            with urlopen(url, timeout=30) as resp:
                return resp.read()
        except HTTPError as exc:
            if exc.code == 404 or attempt == retries - 1:
                raise
            sleep(1.5 * (attempt + 1))
        except OSError:
            if attempt == retries - 1:
                raise
            sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Unreachable retry exit for {url}")


def _validate_and_normalize(
    raw: pd.DataFrame, interval: str
) -> tuple[pd.DataFrame, int]:
    """Validate OHLC sanity, sort/dedupe by open_time, and flag contiguous next bars."""
    step_ms = INTERVAL_MS[interval]
    df = raw[["open_time", "open", "high", "low", "close", "volume"]].copy()
    for col in ("open", "high", "low", "close", "volume"):
        df[col] = pd.to_numeric(df[col], errors="raise").astype(np.float64)
    df["open_time"] = pd.to_numeric(df["open_time"], errors="raise").astype(np.int64)
    df = df.drop_duplicates(subset=["open_time"]).sort_values("open_time").reset_index(drop=True)

    prices = df[["open", "high", "low", "close"]].to_numpy()
    if not (np.isfinite(prices).all() and (prices > 0.0).all()):
        raise ValueError("Non-finite or non-positive OHLC prices found")
    if not (df["high"].to_numpy() >= prices.max(axis=1) - 1e-12).all():
        raise ValueError("OHLC high < max(open, close)")
    if not (df["low"].to_numpy() <= prices.min(axis=1) + 1e-12).all():
        raise ValueError("OHLC low > min(open, close)")

    next_diff = df["open_time"].shift(-1) - df["open_time"]
    df["is_contiguous_next"] = next_diff.eq(step_ms).fillna(False)
    gap_count = int((df["open_time"].diff().iloc[1:] != step_ms).sum())
    return df, gap_count


def load_from_existing_archive_bundle(
    bundle_dir: Path, symbol: str = "BTCUSDT", interval: str = "1m"
) -> LoadedSeries:
    """Load an existing Part 1 archive directory with sources.json verification."""
    manifest_path = bundle_dir / "sources.json"
    manifest = json.loads(manifest_path.read_text())
    parts: list[pd.DataFrame] = []
    for item in manifest:
        archive_path = bundle_dir / "archive" / item["file"]
        digest = sha256(archive_path.read_bytes()).hexdigest()
        if digest != item["sha256"]:
            raise ValueError(f"Checksum mismatch for {archive_path}")
        parts.append(pd.read_csv(archive_path))
    bars, gap_count = _validate_and_normalize(pd.concat(parts, ignore_index=True), interval)
    return LoadedSeries(
        venue="binance_usdm",
        symbol=symbol,
        interval=interval,
        bars=bars,
        gap_count=gap_count,
        archive_count=len(manifest),
        sources_manifest=manifest_path,
    )


class BinanceVisionSource:
    """Downloads, SHA-256 verifies, and caches Binance USD-M monthly kline zips."""

    def __init__(self, cache_root: Path, max_workers: int = 6) -> None:
        self.cache_root = cache_root
        self.max_workers = max_workers

    def _fetch_one(self, symbol: str, interval: str, period: str) -> dict[str, str]:
        kind = "monthly" if len(period) == 7 else "daily"
        filename = f"{symbol}-{interval}-{period}.zip"
        url = f"{BINANCE_UM_BASE}/{kind}/klines/{symbol}/{interval}/{filename}"
        dest_dir = self.cache_root / symbol / interval
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_zip = dest_dir / filename
        dest_sha = dest_dir / f"{filename}.sha256"

        if dest_zip.exists() and dest_sha.exists():
            expected = dest_sha.read_text().strip()
            if sha256(dest_zip.read_bytes()).hexdigest() == expected:
                return {"file": filename, "url": url, "sha256": expected}

        data = _http_get(url)
        expected = _http_get(url + ".CHECKSUM").decode("utf-8").split()[0].strip()
        actual = sha256(data).hexdigest()
        if actual != expected:
            raise ValueError(f"SHA-256 mismatch for {filename}: {actual} != {expected}")
        dest_zip.write_bytes(data)
        dest_sha.write_text(expected + "\n")
        return {"file": filename, "url": url, "sha256": expected}

    def load(
        self,
        symbol: str,
        interval: str,
        start_month: str,
        end_month: str,
        extra_daily: list[date] | None = None,
    ) -> LoadedSeries:
        periods = month_range(start_month, end_month)
        if extra_daily:
            periods.extend(d.isoformat() for d in extra_daily)

        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            entries = list(pool.map(lambda p: self._fetch_one(symbol, interval, p), periods))

        dest_dir = self.cache_root / symbol / interval
        manifest_path = dest_dir / f"sources_{start_month}_{end_month}.json"
        manifest_path.write_text(json.dumps(entries, indent=2) + "\n")

        parts = [_read_kline_zip(dest_dir / e["file"]) for e in entries]
        bars, gap_count = _validate_and_normalize(pd.concat(parts, ignore_index=True), interval)
        return LoadedSeries(
            venue="binance_usdm",
            symbol=symbol,
            interval=interval,
            bars=bars,
            gap_count=gap_count,
            archive_count=len(entries),
            sources_manifest=manifest_path,
        )
