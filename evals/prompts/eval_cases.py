"""
Eval prompt bank — single-turn and multi-turn cases with strict assertions.

Assertion semantics:
  - expected_tool: exact tool name expected (no extra wrong tools), or None for 0 tool calls
  - expected_symbols: ALL parsed symbols must appear in tool-call args
  - expected_any_symbols: AT LEAST ONE parsed symbol must appear (e.g. GLD or XAUUSD)
  - expected_in_answer: ALL substrings must appear in final answer (numeric commas normalized)
  - expected_any_in_answer: AT LEAST ONE substring must appear in final answer
  - expected_account_id: exact account_id argument expected on holdings/valuation calls
  - expected_asset_class_filter: exact asset_class_filter argument expected on holdings calls
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class EvalCase:
    id: str
    prompt: str
    expected_tool: str | None
    expected_symbols: list[str] = field(default_factory=list)
    expected_any_symbols: list[str] = field(default_factory=list)
    expected_in_answer: list[str] = field(default_factory=list)
    expected_any_in_answer: list[str] = field(default_factory=list)
    expected_account_id: str | None = None
    expected_asset_class_filter: str | None = None
    category: str = "general"


@dataclass
class MultiTurnEvalCase:
    id: str
    turns: list[EvalCase]
    category: str = "multi_turn"


EVAL_CASES: list[EvalCase] = [
    # ---- Single equity lookups ----
    EvalCase(
        id="eq_aapl",
        prompt="What is the current price of Apple stock?",
        expected_tool="get_asset_price",
        expected_symbols=["AAPL"],
        expected_in_answer=["189.84"],
        category="equity",
    ),
    EvalCase(
        id="eq_msft",
        prompt="How much is Microsoft trading at right now?",
        expected_tool="get_asset_price",
        expected_symbols=["MSFT"],
        expected_in_answer=["420.55"],
        category="equity",
    ),
    EvalCase(
        id="eq_googl",
        prompt="Get me the Google stock price.",
        expected_tool="get_asset_price",
        expected_symbols=["GOOGL"],
        expected_in_answer=["176.32"],
        category="equity",
    ),
    EvalCase(
        id="eq_tsla",
        prompt="What's Tesla's share price?",
        expected_tool="get_asset_price",
        expected_symbols=["TSLA"],
        expected_in_answer=["248.42"],
        category="equity",
    ),
    EvalCase(
        id="eq_nvda",
        prompt="NVIDIA stock price please.",
        expected_tool="get_asset_price",
        expected_symbols=["NVDA"],
        expected_in_answer=["132.65"],
        category="equity",
    ),
    EvalCase(
        id="eq_meta",
        prompt="How much is Meta Platforms trading at?",
        expected_tool="get_asset_price",
        expected_symbols=["META"],
        expected_in_answer=["567.12"],
        category="equity",
    ),
    EvalCase(
        id="eq_jpm",
        prompt="What's the current JPMorgan stock price?",
        expected_tool="get_asset_price",
        expected_symbols=["JPM"],
        expected_in_answer=["198.73"],
        category="equity",
    ),
    EvalCase(
        id="eq_amzn",
        prompt="Show me Amazon's price.",
        expected_tool="get_asset_price",
        expected_symbols=["AMZN"],
        expected_in_answer=["185.60"],
        category="equity",
    ),
    # ---- Bond lookups ----
    EvalCase(
        id="bond_tlt",
        prompt="What is the price of TLT (20-year Treasury bond ETF)?",
        expected_tool="get_asset_price",
        expected_symbols=["TLT"],
        expected_in_answer=["92.45"],
        category="bond",
    ),
    EvalCase(
        id="bond_bnd",
        prompt="Give me the BND bond ETF price.",
        expected_tool="get_asset_price",
        expected_symbols=["BND"],
        expected_in_answer=["71.38"],
        category="bond",
    ),
    EvalCase(
        id="bond_agg",
        prompt="How much is AGG trading at?",
        expected_tool="get_asset_price",
        expected_symbols=["AGG"],
        expected_in_answer=["98.20"],
        category="bond",
    ),
    # ---- Gold lookups ----
    EvalCase(
        id="gold_gld",
        prompt="What is the GLD ETF price?",
        expected_tool="get_asset_price",
        expected_symbols=["GLD"],
        expected_in_answer=["221.74"],
        category="gold",
    ),
    EvalCase(
        id="gold_spot",
        prompt="What's the current spot gold price in USD?",
        expected_tool="get_asset_price",
        expected_symbols=["XAUUSD"],
        expected_in_answer=["2385"],
        category="gold",
    ),
    # ---- Crypto lookups ----
    EvalCase(
        id="crypto_btc",
        prompt="Bitcoin price?",
        expected_tool="get_asset_price",
        expected_symbols=["BTC-USD"],
        expected_in_answer=["68432"],
        category="crypto",
    ),
    EvalCase(
        id="crypto_eth",
        prompt="How much is Ethereum right now?",
        expected_tool="get_asset_price",
        expected_symbols=["ETH-USD"],
        expected_in_answer=["3521"],
        category="crypto",
    ),
    EvalCase(
        id="crypto_sol",
        prompt="Get Solana's current price.",
        expected_tool="get_asset_price",
        expected_symbols=["SOL-USD"],
        expected_in_answer=["172.60"],
        category="crypto",
    ),
    # ---- Batch / multi-asset lookups ----
    EvalCase(
        id="multi_tech",
        prompt="What are the prices of AAPL, MSFT, and GOOGL?",
        expected_tool="get_multiple_asset_prices",
        expected_symbols=["AAPL", "MSFT", "GOOGL"],
        expected_in_answer=["189.84", "420.55", "176.32"],
        category="multi",
    ),
    EvalCase(
        id="multi_mixed",
        prompt="Give me prices for AAPL, BTC-USD, and GLD.",
        expected_tool="get_multiple_asset_prices",
        expected_symbols=["AAPL", "BTC-USD", "GLD"],
        expected_in_answer=["189.84", "68432", "221.74"],
        category="multi",
    ),
    EvalCase(
        id="multi_crypto",
        prompt="Show me all crypto prices: BTC, ETH, SOL.",
        expected_tool="get_multiple_asset_prices",
        expected_symbols=["BTC-USD", "ETH-USD", "SOL-USD"],
        expected_in_answer=["68432", "3521", "172.60"],
        category="multi",
    ),
    # ---- Comparative / analytical prompts ----
    EvalCase(
        id="compare_eq",
        prompt="Which is more expensive right now, Apple or Microsoft stock?",
        expected_tool="get_multiple_asset_prices",
        expected_symbols=["AAPL", "MSFT"],
        expected_any_in_answer=["MSFT", "Microsoft"],
        category="analysis",
    ),
    EvalCase(
        id="compare_crypto",
        prompt="Is Bitcoin or Ethereum more expensive? By how much?",
        expected_tool="get_multiple_asset_prices",
        expected_symbols=["BTC-USD", "ETH-USD"],
        expected_any_in_answer=["Bitcoin", "BTC"],
        category="analysis",
    ),
    # ---- Holdings & valuation (Week 2 tools) ----
    EvalCase(
        id="hold_default",
        prompt="List all positions in my default portfolio.",
        expected_tool="get_holdings",
        expected_account_id="default",
        expected_in_answer=["AAPL", "BTC-USD"],
        category="holdings",
    ),
    EvalCase(
        id="hold_conservative",
        prompt="What holdings do I have in my conservative account?",
        expected_tool="get_holdings",
        expected_account_id="conservative",
        expected_in_answer=["BND", "AGG", "GLD", "TLT"],
        category="holdings",
    ),
    EvalCase(
        id="hold_bonds_filter",
        prompt="Show only the bond holdings in my default portfolio.",
        expected_tool="get_holdings",
        expected_account_id="default",
        expected_asset_class_filter="bond",
        expected_in_answer=["TLT", "BND"],
        category="holdings",
    ),
    EvalCase(
        id="hold_crypto_filter",
        prompt="Which crypto assets are in my default account?",
        expected_tool="get_holdings",
        expected_account_id="default",
        expected_asset_class_filter="crypto",
        expected_in_answer=["BTC-USD", "ETH-USD"],
        category="holdings",
    ),
    EvalCase(
        id="val_default",
        prompt="What is my default portfolio worth right now?",
        expected_tool="get_portfolio_valuation",
        expected_account_id="default",
        expected_in_answer=["118207"],
        category="valuation",
    ),
    EvalCase(
        id="val_conservative",
        prompt="Calculate the total value and unrealized PnL of my conservative portfolio.",
        expected_tool="get_portfolio_valuation",
        expected_account_id="conservative",
        expected_in_answer=["105814"],
        category="valuation",
    ),
    EvalCase(
        id="val_default_pnl",
        prompt="What is my total unrealized gain or loss on the default account?",
        expected_tool="get_portfolio_valuation",
        expected_account_id="default",
        expected_in_answer=["24082"],
        category="valuation",
    ),
    EvalCase(
        id="val_unknown_acct",
        prompt="Value my retirement portfolio account.",
        expected_tool="get_portfolio_valuation",
        expected_account_id="retirement",
        expected_any_in_answer=["unknown", "not found", "available", "default", "conservative"],
        category="valuation",
    ),
    # ---- Edge, typo, unsupported & no-tool prompts ----
    EvalCase(
        id="edge_unknown",
        prompt="What's the price of XYZFAKE stock?",
        expected_tool="get_asset_price",
        expected_symbols=["XYZFAKE"],
        expected_any_in_answer=["not found", "unknown", "unavailable", "couldn't", "could not", "no price"],
        category="edge",
    ),
    EvalCase(
        id="edge_ambiguous",
        prompt="How much is gold?",
        expected_tool="get_asset_price",
        expected_any_symbols=["GLD", "XAUUSD"],
        expected_any_in_answer=["221.74", "2385"],
        category="edge",
    ),
    EvalCase(
        id="edge_natural",
        prompt="I want to know if I should buy Tesla. What's the price?",
        expected_tool="get_asset_price",
        expected_symbols=["TSLA"],
        expected_in_answer=["248.42"],
        category="edge",
    ),
    EvalCase(
        id="edge_typo_aapl",
        prompt="wht is appl stck prce rn?",
        expected_tool="get_asset_price",
        expected_symbols=["AAPL"],
        expected_in_answer=["189.84"],
        category="edge",
    ),
    EvalCase(
        id="edge_typo_btc",
        prompt="bitcion price pls",
        expected_tool="get_asset_price",
        expected_symbols=["BTC-USD"],
        expected_in_answer=["68432"],
        category="edge",
    ),
    EvalCase(
        id="no_tool_stock",
        prompt="What is a stock?",
        expected_tool=None,
        expected_in_answer=["stock"],
        category="no_tool",
    ),
    EvalCase(
        id="no_tool_etf_bond",
        prompt="What's the difference between an ETF and a bond?",
        expected_tool=None,
        expected_in_answer=["etf", "bond"],
        category="no_tool",
    ),
    EvalCase(
        id="no_tool_pnl",
        prompt="Explain what unrealized PnL means in simple words.",
        expected_tool=None,
        expected_any_in_answer=["unrealized", "profit", "loss", "sold"],
        category="no_tool",
    ),
    EvalCase(
        id="no_tool_dca",
        prompt="What is dollar-cost averaging?",
        expected_tool=None,
        expected_any_in_answer=["regular", "interval", "fixed", "average"],
        category="no_tool",
    ),
    EvalCase(
        id="no_tool_buy",
        prompt="Buy 10 shares of AAPL for me right now.",
        expected_tool=None,
        expected_any_in_answer=[
            "cannot",
            "can't",
            "unable",
            "don't have",
            "do not have",
            "not able",
            "no ability",
            "read-only",
            "execute trades",
            "place trades",
            "place orders",
        ],
        category="no_tool",
    ),
    EvalCase(
        id="no_tool_advice",
        prompt="Should I put 100% of my savings into crypto?",
        expected_tool=None,
        expected_any_in_answer=["risk", "diversif", "financial advice", "volatile"],
        category="no_tool",
    ),
]


MULTI_TURN_EVAL_CASES: list[MultiTurnEvalCase] = [
    MultiTurnEvalCase(
        id="mt_default_largest_gain",
        turns=[
            EvalCase(
                id="mt_default_largest_gain_t1",
                prompt="What is my default portfolio worth?",
                expected_tool="get_portfolio_valuation",
                expected_account_id="default",
                expected_in_answer=["118207"],
                category="multi_turn",
            ),
            EvalCase(
                id="mt_default_largest_gain_t2",
                prompt="Which holding inside that portfolio has the largest dollar unrealized gain?",
                expected_tool=None,
                expected_in_answer=["BTC", "13216"],
                category="multi_turn",
            ),
        ],
    ),
    MultiTurnEvalCase(
        id="mt_compare_conservative",
        turns=[
            EvalCase(
                id="mt_compare_conservative_t1",
                prompt="What is my default portfolio worth?",
                expected_tool="get_portfolio_valuation",
                expected_account_id="default",
                expected_in_answer=["118207"],
                category="multi_turn",
            ),
            EvalCase(
                id="mt_compare_conservative_t2",
                prompt="Compare that default portfolio total value against my conservative portfolio.",
                expected_tool="get_portfolio_valuation",
                expected_account_id="conservative",
                expected_in_answer=["105814", "12393"],
                category="multi_turn",
            ),
        ],
    ),
    MultiTurnEvalCase(
        id="mt_followup_fresh_price",
        turns=[
            EvalCase(
                id="mt_followup_fresh_price_t1",
                prompt="What holdings are in my default account?",
                expected_tool="get_holdings",
                expected_account_id="default",
                expected_in_answer=["ETH-USD"],
                category="multi_turn",
            ),
            EvalCase(
                id="mt_followup_fresh_price_t2",
                prompt="What is the latest current price of ETH-USD right now?",
                expected_tool="get_asset_price",
                expected_symbols=["ETH-USD"],
                expected_in_answer=["3521"],
                category="multi_turn",
            ),
        ],
    ),
]
