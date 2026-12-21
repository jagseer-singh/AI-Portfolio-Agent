"""
Market data provider — pluggable price source.

Provides a unified interface for fetching prices from:
  1. Mock data (default, deterministic for pytest & evals)
  2. Yahoo Finance via yfinance (equities, bonds, gold)
  3. CoinGecko free REST API via requests (crypto)
  4. Composite live router (auto-routes crypto -> CoinGecko, others -> Yahoo)
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from enum import Enum

import requests

from src.tools.schemas import (
    AssetClass,
    AssetPriceResponse,
    GetAssetPriceRequest,
)


class PriceSource(str, Enum):
    MOCK = "mock"
    YAHOO = "yahoo"
    COINGECKO = "coingecko"
    LIVE = "live"


class PriceProvider(ABC):
    """Abstract price provider interface."""

    @abstractmethod
    def get_price(self, request: GetAssetPriceRequest) -> AssetPriceResponse:
        """Fetch a single asset price."""
        ...

    @abstractmethod
    def source_name(self) -> str:
        """Return the data source identifier."""
        ...


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class MockPriceProvider(PriceProvider):
    """Provides deterministic mock prices (default)."""

    def __init__(self):
        from src.tools.mock_data import MOCK_PRICES

        self._prices = MOCK_PRICES

    def get_price(self, request: GetAssetPriceRequest) -> AssetPriceResponse:
        symbol = request.symbol.upper()
        if symbol not in self._prices:
            raise ValueError(f"Unknown symbol: {symbol}")

        entry = self._prices[symbol]
        return AssetPriceResponse(
            symbol=symbol,
            asset_class=entry["asset_class"],
            price=entry["price"],
            currency=request.currency,
            source=self.source_name(),
            timestamp=_now_iso(),
        )

    def source_name(self) -> str:
        return PriceSource.MOCK.value


# Yahoo Finance uses futures/ticker aliases for some spot symbols
YAHOO_SYMBOL_MAP: dict[str, str] = {
    "XAUUSD": "GC=F",
}


class YahooPriceProvider(PriceProvider):
    """Fetches live prices for equities, bonds, and gold via yfinance."""

    def get_price(self, request: GetAssetPriceRequest) -> AssetPriceResponse:
        import yfinance as yf

        symbol = request.symbol.upper()
        yf_symbol = YAHOO_SYMBOL_MAP.get(symbol, symbol)
        ticker = yf.Ticker(yf_symbol)

        price: float | None = None
        info = getattr(ticker, "info", None)
        if isinstance(info, dict):
            for key in ("currentPrice", "regularMarketPrice", "previousClose"):
                raw = info.get(key)
                if raw is not None:
                    price = float(raw)
                    break

        if price is None:
            hist = ticker.history(period="1d")
            if hist is not None and not hist.empty:
                price = float(hist["Close"].iloc[-1])

        if price is None:
            raise ValueError(f"No Yahoo Finance price found for symbol: {symbol}")

        return AssetPriceResponse(
            symbol=symbol,
            asset_class=request.asset_class,
            price=round(price, 2),
            currency=request.currency.upper(),
            source=self.source_name(),
            timestamp=_now_iso(),
        )

    def source_name(self) -> str:
        return PriceSource.YAHOO.value


COINGECKO_ID_MAP: dict[str, str] = {
    "BTC-USD": "bitcoin",
    "ETH-USD": "ethereum",
    "SOL-USD": "solana",
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
}

COINGECKO_SIMPLE_PRICE_URL = "https://api.coingecko.com/api/v3/simple/price"


class CoinGeckoPriceProvider(PriceProvider):
    """Fetches live crypto prices from CoinGecko's free REST API."""

    def __init__(self, timeout: float = 10.0):
        self._timeout = timeout

    def get_price(self, request: GetAssetPriceRequest) -> AssetPriceResponse:
        symbol = request.symbol.upper()
        coin_id = COINGECKO_ID_MAP.get(symbol)
        if not coin_id:
            raise ValueError(
                f"Unsupported CoinGecko symbol: {symbol}. "
                f"Supported: {', '.join(sorted(COINGECKO_ID_MAP.keys()))}"
            )

        vs_currency = request.currency.lower()
        try:
            resp = requests.get(
                COINGECKO_SIMPLE_PRICE_URL,
                params={"ids": coin_id, "vs_currencies": vs_currency},
                headers={"User-Agent": "portfolio-agent/0.1"},
                timeout=self._timeout,
            )
            resp.raise_for_status()
            payload = resp.json()
        except requests.HTTPError as e:
            status = e.response.status_code if e.response is not None else "unknown"
            raise ValueError(f"CoinGecko HTTP {status} for {symbol}: {e}") from e
        except requests.RequestException as e:
            raise ValueError(f"CoinGecko request failed for {symbol}: {e}") from e

        coin_data = payload.get(coin_id)
        if not coin_data or vs_currency not in coin_data:
            raise ValueError(f"No CoinGecko price for {symbol} in {request.currency.upper()}")

        return AssetPriceResponse(
            symbol=symbol,
            asset_class=request.asset_class,
            price=round(float(coin_data[vs_currency]), 2),
            currency=request.currency.upper(),
            source=self.source_name(),
            timestamp=_now_iso(),
        )

    def source_name(self) -> str:
        return PriceSource.COINGECKO.value


class LivePriceProvider(PriceProvider):
    """Composite router: sends crypto to CoinGecko, all other classes to Yahoo Finance."""

    def __init__(
        self,
        yahoo: PriceProvider | None = None,
        coingecko: PriceProvider | None = None,
    ):
        self._yahoo = yahoo or YahooPriceProvider()
        self._coingecko = coingecko or CoinGeckoPriceProvider()

    def get_price(self, request: GetAssetPriceRequest) -> AssetPriceResponse:
        if request.asset_class == AssetClass.CRYPTO:
            return self._coingecko.get_price(request)
        return self._yahoo.get_price(request)

    def source_name(self) -> str:
        return PriceSource.LIVE.value


# --------------------------------------------------------------------------- #
#  Provider registry
# --------------------------------------------------------------------------- #
_current_provider: PriceProvider | None = None


def get_price_provider() -> PriceProvider:
    """Get the active price provider (lazy-init from PRICE_SOURCE env var)."""
    global _current_provider
    if _current_provider is None:
        source = os.getenv("PRICE_SOURCE", PriceSource.MOCK.value).lower()
        if source == PriceSource.MOCK.value:
            _current_provider = MockPriceProvider()
        elif source == PriceSource.YAHOO.value:
            _current_provider = YahooPriceProvider()
        elif source == PriceSource.COINGECKO.value:
            _current_provider = CoinGeckoPriceProvider()
        elif source == PriceSource.LIVE.value:
            _current_provider = LivePriceProvider()
        else:
            valid = ", ".join(s.value for s in PriceSource)
            raise ValueError(f"Unknown PRICE_SOURCE: {source!r}. Valid options: {valid}")
    return _current_provider


def set_price_provider(provider: PriceProvider) -> None:
    """Override the active price provider (useful for testing)."""
    global _current_provider
    _current_provider = provider


def reset_price_provider() -> None:
    """Reset to default (re-reads env on next call)."""
    global _current_provider
    _current_provider = None
