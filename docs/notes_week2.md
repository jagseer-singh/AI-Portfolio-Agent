# Week 2 Study Notes & Key Concepts

## 1. The Provider Abstraction Pattern (`src/tools/price_provider.py`)
Live market APIs change prices constantly, have rate limits, and occasionally fail. If our tools called `yfinance` directly:
- Unit tests would be slow and flaky.
- `make eval` scores would drift every minute even when our code didn't change.

**Solution:** Put an abstract base class (`PriceProvider`) between our tools and the data source:
- `MockPriceProvider` — default (`PRICE_SOURCE=mock`), deterministic for `pytest` and `make eval`.
- `YahooPriceProvider` — equities, bonds, and gold via `yfinance` (maps `XAUUSD` → `GC=F`).
- `CoinGeckoPriceProvider` — crypto via CoinGecko's free REST API (`requests`, no key required).
- `LivePriceProvider` — composite router sending `AssetClass.CRYPTO` → CoinGecko and everything else → Yahoo Finance.

Both `mock_data.execute_get_asset_price()` and `valuation.execute_portfolio_valuation()` call `get_price_provider().get_price(...)`, so switching from mock to live requires zero changes to schemas, prompts, or tool dispatch.

---

## 2. `urllib.request` vs. `requests`
- **`urllib.request` (Python stdlib):** Built into Python with zero extra dependencies — great for a single simple GET call (like our CoinGecko lookup). More verbose: you manually build `Request`, encode query params, open a context manager, read bytes, and call `json.loads(...)`.
- **`requests` (third-party library):** Cleaner ergonomics (`requests.get(url, params=..., timeout=10).json()`), connection pooling via `Session`, built-in helpers for auth, cookies, and retries. Worth using once an API client grows beyond a couple of simple calls.

---

## 3. Safe Mock Brokerage Boundaries (`src/tools/holdings.py`)
We never connect an early-stage agent to real brokerage accounts. `MOCK_PORTFOLIOS` (`default` and `conservative`) mimics the contract of a brokerage holdings endpoint (`symbol`, `asset_class`, `quantity`, `average_cost`, `purchase_date`) using static data. In Week 4, this contract swaps cleanly to a read-only PostgreSQL MCP server.

---

## 4. Multi-Tool Chaining: "Compute" Tool vs. LLM-Chained (`src/tools/valuation.py`)
When a user asks *"What is my portfolio worth and what is my unrealized PnL?"*:
- **LLM-Chained (flexible, slower, error-prone for math):** Pass 1 fetches holdings → Pass 2 fetches prices → Pass 3 asks the LLM to multiply, sum, and compute percentages (extra API calls + arithmetic hallucinations).
- **Python "Compute" Tool (fast, exact, deterministic):** One tool (`get_portfolio_valuation`) internally chains `execute_get_holdings()` → `get_price_provider().get_price()` → exact Python math for cost basis, market value, PnL, and allocation weights, returning clean JSON for Pass 2.

**Rule of thumb:** Use atomic tools for ad-hoc exploration (Week 3 ReAct); use Python compute tools for repeatable, math-heavy workflows.

---

## 5. Testing Strategy (0 LLM Quota)
- `tests/test_week2_tools.py` mocks both `yfinance` and `requests.get`, so all 30 unit tests run in `< 1s` with zero network or LLM calls.
- Live market data can be smoke-tested directly in Python (`PRICE_SOURCE=live`) without spending any of the 500/day LLM quota.
