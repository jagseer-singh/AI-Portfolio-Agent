"""Unit tests for strict eval scoring, majority vote, and multi-turn eval runner."""

from __future__ import annotations

from evals.prompts.eval_cases import EvalCase, MultiTurnEvalCase
from src.agent.react_agent import AgentResponse, ToolCallResult
from src.evals.run_eval import _aggregate_runs, _score_case, run_multi_turn_case


def _resp(text: str, calls: list[tuple[str, dict]] | None = None) -> AgentResponse:
    return AgentResponse(
        final_text=text,
        tool_calls=[
            ToolCallResult(tool_name=n, arguments=a, result_json="{}", success=True)
            for n, a in (calls or [])
        ],
    )


def test_extra_wrong_tool_fails_strict_check():
    case = EvalCase(
        id="strict_tool",
        prompt="Price of AAPL?",
        expected_tool="get_asset_price",
        expected_symbols=["AAPL"],
    )
    score = _score_case(
        case,
        _resp("189.84", [("get_holdings", {"account_id": "default"}), ("get_asset_price", {"symbol": "AAPL"})]),
    )
    assert score.tool_called_correctly is False
    assert score.overall_pass is False


def test_symbol_check_uses_parsed_fields_not_json_substring():
    case = EvalCase(
        id="strict_sym",
        prompt="Price of AAPL?",
        expected_tool="get_asset_price",
        expected_symbols=["AAPL"],
    )
    # "AAPL" appears only inside an unrelated field, not in `symbol`/`assets`.
    score = _score_case(
        case,
        _resp("ok", [("get_asset_price", {"symbol": "MSFT", "note": "AAPL"})]),
    )
    assert score.symbols_correct is False
    assert score.overall_pass is False


def test_expected_any_symbols_accepts_either_gld_or_xauusd():
    case = EvalCase(
        id="edge_ambiguous",
        prompt="How much is gold?",
        expected_tool="get_asset_price",
        expected_any_symbols=["GLD", "XAUUSD"],
        expected_any_in_answer=["221.74", "2385"],
    )
    assert _score_case(case, _resp("GLD is $221.74", [("get_asset_price", {"symbol": "GLD"})])).overall_pass
    assert _score_case(case, _resp("Gold is $2,385.50", [("get_asset_price", {"symbol": "XAUUSD"})])).overall_pass
    assert not _score_case(case, _resp("BTC is 68432", [("get_asset_price", {"symbol": "BTC-USD"})])).overall_pass


def test_expected_in_answer_requires_all_and_normalizes_commas():
    case = EvalCase(
        id="multi_strict",
        prompt="Prices?",
        expected_tool="get_multiple_asset_prices",
        expected_symbols=["AAPL", "BTC-USD"],
        expected_in_answer=["189.84", "68432"],
    )
    assert not _score_case(
        case,
        _resp(
            "AAPL is 189.84",
            [("get_multiple_asset_prices", {"assets": [{"symbol": "AAPL"}, {"symbol": "BTC-USD"}]})],
        ),
    ).overall_pass
    assert _score_case(
        case,
        _resp(
            "AAPL is 189.84, BTC is $68,432.10",
            [("get_multiple_asset_prices", {"assets": [{"symbol": "AAPL"}, {"symbol": "BTC-USD"}]})],
        ),
    ).overall_pass


def test_account_and_filter_assertions():
    case = EvalCase(
        id="hold_filter",
        prompt="Bonds?",
        expected_tool="get_holdings",
        expected_account_id="default",
        expected_asset_class_filter="bond",
    )
    assert not _score_case(case, _resp("TLT, BND", [("get_holdings", {"account_id": "default"})])).overall_pass
    assert _score_case(
        case,
        _resp("TLT, BND", [("get_holdings", {"account_id": "default", "asset_class_filter": "bond"})]),
    ).overall_pass


def test_majority_vote_does_not_hide_flakiness():
    case = EvalCase(id="flaky", prompt="p", expected_tool=None)
    s_pass = _score_case(case, _resp("ok"))
    s_fail = _score_case(case, _resp("bad", [("get_asset_price", {"symbol": "AAPL"})]))

    one_of_three = _aggregate_runs([s_fail, s_pass, s_fail])
    assert one_of_three.overall_pass is False
    assert one_of_three.run_passes == 1
    assert one_of_three.run_total == 3
    assert one_of_three.pass_rate == 0.3333

    two_of_three = _aggregate_runs([s_pass, s_fail, s_pass])
    assert two_of_three.overall_pass is True
    assert two_of_three.run_passes == 2
    assert two_of_three.pass_rate == 0.6667


def test_multi_turn_eval_runner_reuses_same_agent_instance():
    class _FakeAgent:
        def __init__(self):
            self.calls = 0

        def ask(self, prompt: str) -> AgentResponse:
            self.calls += 1
            if self.calls == 1:
                return _resp(
                    "Default worth $118,207.75",
                    [("get_portfolio_valuation", {"account_id": "default"})],
                )
            return _resp("BTC-USD gained +$13,216.05", [])

    mt_case = MultiTurnEvalCase(
        id="mt_demo",
        turns=[
            EvalCase(
                id="mt_demo_t1",
                prompt="Default worth?",
                expected_tool="get_portfolio_valuation",
                expected_account_id="default",
                expected_in_answer=["118207"],
            ),
            EvalCase(
                id="mt_demo_t2",
                prompt="Largest gain?",
                expected_tool=None,
                expected_in_answer=["BTC", "13216"],
            ),
        ],
    )
    scores = run_multi_turn_case(mt_case, config=None, agent_factory=lambda _: _FakeAgent())  # type: ignore[arg-type]
    assert len(scores) == 2
    assert all(s.overall_pass for s in scores)
