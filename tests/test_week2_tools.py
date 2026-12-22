"""
Unit tests for Week 2: pluggable price providers, holdings, and valuation chaining.

All network calls are mocked so these run deterministically with 0 API calls.
"""

from __future__ import annotations

import json
import sys
import types
from unittest.mock import MagicMock, patch

import pytest

from src.tools.holdings import GetHoldingsRequest, execute_get_holdings
from src.tools.mock_data import dispatch_tool_call
from src.tools.price_provider import (
    CoinGeckoPriceProvider,
    LivePriceProvider,
    MockPriceProvider,
    PriceProvider,
    YahooPriceProvider,
    get_price_provider,
    reset_price_provider,
    set_price_provider,
)
from src.tools.schemas import AssetClass, AssetPriceResponse, GetAssetPriceRequest
from src.tools.valuation import GetPortfolioValuationRequest, execute_portfolio_valuation


@pytest.fixture(autouse=True)
def _clean_provider():
    """Ensure every test starts and ends with a clean provider singleton."""
    reset_price_provider()
    yield
    reset_price_provider()


class _FakeProvider(PriceProvider):
    def __init__(self, source: str, price: float):
        self._source = source
        self._price = price
        self.seen_symbols: list[str] = []

    def get_price(self, request: GetAssetPriceRequest) -> AssetPriceResponse:
        self.seen_symbols.append(request.symbol)
        return AssetPriceResponse(
            symbol=request.symbol.upper(),
            asset_class=request.asset_class,
            price=self._price,
            currency=request.currency.upper(),
            source=self._source,
            timestamp="2026-12-21T00:00:00+00:00",
        )

    def source_name(self) -> str:
        return self._source


# --------------------------------------------------------------------------- #
#  Provider selection & routing
# --------------------------------------------------------------------------- #
class TestPriceProviderSelection:
    def test_default_is_mock(self, monkeypatch):
        monkeypatch.delenv("PRICE_SOURCE", raising=False)
        provider = get_price_provider()
        assert isinstance(provider, MockPriceProvider)
        assert provider.source_name() == "mock"

    def test_env_selects_live_provider(self, monkeypatch):
        monkeypatch.setenv("PRICE_SOURCE", "live")
        provider = get_price_provider()
        assert isinstance(provider, LivePriceProvider)

    def test_invalid_source_raises(self, monkeypatch):
        monkeypatch.setenv("PRICE_SOURCE", "nonexistent")
        with pytest.raises(ValueError, match="Unknown PRICE_SOURCE"):
            get_price_provider()

    def test_composite_routes_crypto_to_coingecko_and_others_to_yahoo(self):
        yahoo = _FakeProvider("yahoo", 200.0)
        coingecko = _FakeProvider("coingecko", 70000.0)
        live = LivePriceProvider(yahoo=yahoo, coingecko=coingecko)

        eq = live.get_price(GetAssetPriceRequest(symbol="AAPL", asset_class=AssetClass.EQUITY))
        bond = live.get_price(GetAssetPriceRequest(symbol="TLT", asset_class=AssetClass.BOND))
        gold = live.get_price(GetAssetPriceRequest(symbol="GLD", asset_class=AssetClass.GOLD))
        crypto = live.get_price(
            GetAssetPriceRequest(symbol="BTC-USD", asset_class=AssetClass.CRYPTO)
        )

        assert eq.source == "yahoo"
        assert bond.source == "yahoo"
        assert gold.source == "yahoo"
        assert crypto.source == "coingecko"
        assert yahoo.seen_symbols == ["AAPL", "TLT", "GLD"]
        assert coingecko.seen_symbols == ["BTC-USD"]


# --------------------------------------------------------------------------- #
#  Yahoo & CoinGecko providers (network mocked)
# --------------------------------------------------------------------------- #
class TestYahooPriceProvider:
    def test_fetches_info_price_and_maps_xauusd(self, monkeypatch):
        captured: list[str] = []

        class _FakeTicker:
            def __init__(self, sym: str):
                captured.append(sym)
                self.info = {"regularMarketPrice": 2654.321}

        fake_yf = types.SimpleNamespace(Ticker=_FakeTicker)
        monkeypatch.setitem(sys.modules, "yfinance", fake_yf)

        provider = YahooPriceProvider()
        resp = provider.get_price(
            GetAssetPriceRequest(symbol="XAUUSD", asset_class=AssetClass.GOLD)
        )
        assert captured == ["GC=F"]
        assert resp.symbol == "XAUUSD"
        assert resp.price == 2654.32
        assert resp.source == "yahoo"

    def test_missing_price_raises(self, monkeypatch):
        class _EmptyTicker:
            def __init__(self, sym: str):
                self.info = {}

            def history(self, period: str = "1d"):
                return None

        monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(Ticker=_EmptyTicker))
        with pytest.raises(ValueError, match="No Yahoo Finance price"):
            YahooPriceProvider().get_price(
                GetAssetPriceRequest(symbol="BAD", asset_class=AssetClass.EQUITY)
            )


class TestCoinGeckoPriceProvider:
    def test_fetches_crypto_price(self):
        fake_resp = MagicMock()
        fake_resp.json.return_value = {"bitcoin": {"usd": 95123.456}}
        fake_resp.raise_for_status.return_value = None

        with patch("src.tools.price_provider.requests.get", return_value=fake_resp) as mock_get:
            resp = CoinGeckoPriceProvider().get_price(
                GetAssetPriceRequest(symbol="BTC-USD", asset_class=AssetClass.CRYPTO)
            )

        mock_get.assert_called_once()
        assert resp.symbol == "BTC-USD"
        assert resp.price == 95123.46
        assert resp.source == "coingecko"

    def test_unsupported_symbol_raises(self):
        with pytest.raises(ValueError, match="Unsupported CoinGecko symbol"):
            CoinGeckoPriceProvider().get_price(
                GetAssetPriceRequest(symbol="DOGE-UNKNOWN", asset_class=AssetClass.CRYPTO)
            )


# --------------------------------------------------------------------------- #
#  Holdings & valuation chaining
# --------------------------------------------------------------------------- #
class TestHoldingsAndValuation:
    def test_get_holdings_default_and_filter(self):
        all_resp = execute_get_holdings(GetHoldingsRequest(account_id="default"))
        assert all_resp.total_positions == 10

        bonds = execute_get_holdings(
            GetHoldingsRequest(account_id="default", asset_class_filter=AssetClass.BOND)
        )
        assert bonds.total_positions == 2
        assert all(h.asset_class == AssetClass.BOND for h in bonds.holdings)

    def test_get_holdings_unknown_account(self):
        with pytest.raises(ValueError, match="Unknown account"):
            execute_get_holdings(GetHoldingsRequest(account_id="secret"))

    def test_valuation_uses_active_provider(self):
        set_price_provider(_FakeProvider("fake", 100.0))
        resp = execute_portfolio_valuation(
            GetPortfolioValuationRequest(account_id="conservative", include_breakdown=True)
        )
        # conservative has 500 BND + 300 AGG + 100 GLD + 200 TLT = 1,100 units * $100
        assert resp.total_market_value == 110_000.0
        assert round(sum(p.weight_pct for p in resp.positions), 1) == 100.0
        assert len(resp.asset_class_breakdown) == 2

    def test_dispatch_holdings_and_valuation(self):
        h_json = dispatch_tool_call("get_holdings", {"account_id": "conservative"})
        h_data = json.loads(h_json)
        assert h_data["total_positions"] == 4

        v_json = dispatch_tool_call(
            "get_portfolio_valuation",
            {"account_id": "default", "include_breakdown": False},
        )
        v_data = json.loads(v_json)
        assert v_data["total_market_value"] > 0
        assert v_data["positions"] == []
        assert v_data["asset_class_breakdown"] == []
        assert v_data["warnings"] == []

    def test_valuation_missing_price_flags_stale_and_warns(self):
        class _PartialProvider(PriceProvider):
            def get_price(self, request: GetAssetPriceRequest) -> AssetPriceResponse:
                if request.symbol == "TLT":
                    raise ValueError("Feed down")
                return AssetPriceResponse(
                    symbol=request.symbol.upper(),
                    asset_class=request.asset_class,
                    price=100.0,
                    currency="USD",
                    source="partial_live",
                    timestamp="2026-12-22T00:00:00+00:00",
                )

            def source_name(self) -> str:
                return "partial_live"

        set_price_provider(_PartialProvider())
        resp = execute_portfolio_valuation(
            GetPortfolioValuationRequest(account_id="conservative", include_breakdown=True)
        )
        tlt = next(p for p in resp.positions if p.symbol == "TLT")
        bnd = next(p for p in resp.positions if p.symbol == "BND")

        assert tlt.price_stale is True
        assert tlt.price_source == "fallback_average_cost"
        assert tlt.current_price == tlt.average_cost
        assert tlt.unrealized_pnl == 0.0
        assert bnd.price_stale is False
        assert bnd.price_source == "partial_live"
        assert len(resp.warnings) == 1
        assert "TLT" in resp.warnings[0]
