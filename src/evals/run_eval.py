"""
Eval runner — executes single-turn & multi-turn eval suites and logs results.

Usage:
    python -m src.evals.run_eval          # run all cases
    python -m src.evals.run_eval --dry    # show cases without calling the LLM
"""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")

from evals.prompts.eval_cases import (
    EVAL_CASES,
    MULTI_TURN_EVAL_CASES,
    EvalCase,
    MultiTurnEvalCase,
)
from src.agent.llm_client import AgentResponse, LLMConfig, run_agent
from src.agent.react_agent import ReActAgent

RESULTS_DIR = PROJECT_ROOT / "evals" / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------------------------------- #
#  Scoring
# --------------------------------------------------------------------------- #
@dataclass
class EvalScore:
    case_id: str
    category: str
    prompt: str
    tool_called_correctly: bool
    symbols_correct: bool
    answer_contains_expected: bool
    overall_pass: bool
    tools_used: str
    symbols_used: str
    final_answer_snippet: str
    run_passes: int = 1
    run_total: int = 1
    pass_rate: float = 1.0
    error: str = ""


def _normalize_text(text: str) -> str:
    return re.sub(r"(?<=\d),(?=\d)", "", text.lower())


def _extract_symbols(args: dict) -> list[str]:
    symbols: list[str] = []
    if isinstance(args.get("symbol"), str):
        symbols.append(args["symbol"].upper())
    assets = args.get("assets")
    if isinstance(assets, list):
        for a in assets:
            if isinstance(a, dict) and isinstance(a.get("symbol"), str):
                symbols.append(a["symbol"].upper())
    return symbols


def _check_args(case: EvalCase, response: AgentResponse) -> bool:
    actual_symbols = {
        sym for tc in response.tool_calls for sym in _extract_symbols(tc.arguments)
    }

    if case.expected_symbols:
        if not all(sym.upper() in actual_symbols for sym in case.expected_symbols):
            return False

    if case.expected_any_symbols:
        if not any(sym.upper() in actual_symbols for sym in case.expected_any_symbols):
            return False

    if case.expected_account_id is not None:
        accounts = {
            str(tc.arguments.get("account_id", "")).lower()
            for tc in response.tool_calls
            if "account_id" in tc.arguments
        }
        if case.expected_account_id.lower() not in accounts:
            return False

    if case.expected_asset_class_filter is not None:
        filters = {
            str(tc.arguments.get("asset_class_filter", "")).lower()
            for tc in response.tool_calls
            if tc.arguments.get("asset_class_filter") is not None
        }
        if case.expected_asset_class_filter.lower() not in filters:
            return False

    return True


def _score_case(case: EvalCase, response: AgentResponse) -> EvalScore:
    """Score a single eval case strictly against the agent response."""
    tools_used = [tc.tool_name for tc in response.tool_calls]
    if case.expected_tool is None:
        tool_correct = len(tools_used) == 0
    else:
        tool_correct = len(tools_used) > 0 and all(
            t == case.expected_tool for t in tools_used
        )

    symbols_correct = _check_args(case, response)

    norm_answer = _normalize_text(response.final_text)
    all_ok = (
        all(_normalize_text(exp) in norm_answer for exp in case.expected_in_answer)
        if case.expected_in_answer
        else True
    )
    any_ok = (
        any(_normalize_text(exp) in norm_answer for exp in case.expected_any_in_answer)
        if case.expected_any_in_answer
        else True
    )
    answer_ok = all_ok and any_ok

    overall = tool_correct and symbols_correct and answer_ok
    symbols_seen = [sym for tc in response.tool_calls for sym in _extract_symbols(tc.arguments)]

    return EvalScore(
        case_id=case.id,
        category=case.category,
        prompt=case.prompt,
        tool_called_correctly=tool_correct,
        symbols_correct=symbols_correct,
        answer_contains_expected=answer_ok,
        overall_pass=overall,
        tools_used=",".join(tools_used),
        symbols_used=",".join(symbols_seen),
        final_answer_snippet=response.final_text[:200],
        run_passes=1 if overall else 0,
        run_total=1,
        pass_rate=1.0 if overall else 0.0,
    )


def _aggregate_runs(run_scores: list[EvalScore]) -> EvalScore:
    """Aggregate repeated runs via pass rate and strict majority vote (no hiding flakiness)."""
    total = len(run_scores)
    passes = sum(1 for s in run_scores if s.overall_pass)
    majority_pass = passes > (total / 2)
    representative = next(
        (s for s in run_scores if s.overall_pass == majority_pass),
        run_scores[0],
    )
    errors = "; ".join(s.error for s in run_scores if s.error)

    return EvalScore(
        case_id=representative.case_id,
        category=representative.category,
        prompt=representative.prompt,
        tool_called_correctly=representative.tool_called_correctly,
        symbols_correct=representative.symbols_correct,
        answer_contains_expected=representative.answer_contains_expected,
        overall_pass=majority_pass,
        tools_used=representative.tools_used,
        symbols_used=representative.symbols_used,
        final_answer_snippet=representative.final_answer_snippet,
        run_passes=passes,
        run_total=total,
        pass_rate=round(passes / total, 4) if total else 0.0,
        error=errors,
    )


def _error_score(case: EvalCase, err: Exception) -> EvalScore:
    return EvalScore(
        case_id=case.id,
        category=case.category,
        prompt=case.prompt,
        tool_called_correctly=False,
        symbols_correct=False,
        answer_contains_expected=False,
        overall_pass=False,
        tools_used="",
        symbols_used="",
        final_answer_snippet="",
        run_passes=0,
        run_total=1,
        pass_rate=0.0,
        error=str(err),
    )


# --------------------------------------------------------------------------- #
#  Git metadata
# --------------------------------------------------------------------------- #
def _get_git_commit() -> str:
    try:
        git_paths = [
            r"C:\Users\acer\PortableGit\bin\git.exe",
            "git",
        ]
        for git_cmd in git_paths:
            try:
                result = subprocess.run(
                    [git_cmd, "rev-parse", "--short", "HEAD"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    cwd=str(PROJECT_ROOT),
                )
                if result.returncode == 0:
                    return result.stdout.strip()
            except FileNotFoundError:
                continue
    except Exception:
        pass
    return "no-git"


# --------------------------------------------------------------------------- #
#  CSV logging
# --------------------------------------------------------------------------- #
CSV_FIELDS = [
    "timestamp",
    "git_commit",
    "model_name",
    "temperature",
    "case_id",
    "category",
    "prompt",
    "tool_called_correctly",
    "symbols_correct",
    "answer_contains_expected",
    "overall_pass",
    "run_passes",
    "run_total",
    "pass_rate",
    "tools_used",
    "symbols_used",
    "final_answer_snippet",
    "error",
]


def _append_to_csv(
    scores: list[EvalScore],
    config: LLMConfig,
    git_commit: str,
    csv_path: Path,
):
    ts = datetime.now(timezone.utc).isoformat()
    file_exists = csv_path.exists()

    # Upgrade legacy CSV header in-place if new columns were added.
    if file_exists:
        with open(csv_path, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            existing_fields = reader.fieldnames or []
            existing_rows = list(reader) if existing_fields != CSV_FIELDS else []
        if existing_fields and existing_fields != CSV_FIELDS:
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
                writer.writeheader()
                for row in existing_rows:
                    writer.writerow({k: row.get(k, "") for k in CSV_FIELDS})

    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if not file_exists:
            writer.writeheader()
        for s in scores:
            row = {
                "timestamp": ts,
                "git_commit": git_commit,
                "model_name": config.model,
                "temperature": config.temperature,
                **{k: v for k, v in asdict(s).items() if k in CSV_FIELDS},
            }
            writer.writerow(row)


# --------------------------------------------------------------------------- #
#  Pretty printing
# --------------------------------------------------------------------------- #
def _print_summary(scores: list[EvalScore], config: LLMConfig, git_commit: str):
    try:
        from rich.console import Console
        from rich.table import Table

        console = Console()
        console.print("\n[bold cyan]═══ Eval Run Summary ═══[/bold cyan]")
        console.print(f"  Model:       {config.model}")
        console.print(f"  Temperature: {config.temperature}")
        console.print(f"  Git commit:  {git_commit}")
        console.print(f"  Cases:       {len(scores)}\n")

        table = Table(show_header=True)
        table.add_column("ID", style="dim")
        table.add_column("Category")
        table.add_column("Tool", justify="center")
        table.add_column("Args", justify="center")
        table.add_column("Answer", justify="center")
        table.add_column("Rate", justify="center")
        table.add_column("Pass", justify="center")
        table.add_column("Error")

        for s in scores:
            pass_style = "green" if s.overall_pass else "red"
            table.add_row(
                s.case_id,
                s.category,
                "✓" if s.tool_called_correctly else "✗",
                "✓" if s.symbols_correct else "✗",
                "✓" if s.answer_contains_expected else "✗",
                f"{s.run_passes}/{s.run_total}",
                f"[{pass_style}]{'PASS' if s.overall_pass else 'FAIL'}[/{pass_style}]",
                s.error or "",
            )

        console.print(table)

        passed = sum(1 for s in scores if s.overall_pass)
        total = len(scores)
        pct = (passed / total * 100) if total else 0
        style = "green" if pct >= 80 else "yellow" if pct >= 60 else "red"
        console.print(f"\n  [bold {style}]Score: {passed}/{total} ({pct:.1f}%)[/bold {style}]\n")

        categories: dict[str, list[bool]] = {}
        for s in scores:
            categories.setdefault(s.category, []).append(s.overall_pass)
        console.print("  [bold]By category:[/bold]")
        for cat, results in sorted(categories.items()):
            console.print(f"    {cat:12s}: {sum(results)}/{len(results)}")
        console.print()
    except ImportError:
        passed = sum(1 for s in scores if s.overall_pass)
        total = len(scores)
        print(f"\nEval: {passed}/{total} passed ({passed/total*100:.1f}%)")
        for s in scores:
            status = "PASS" if s.overall_pass else "FAIL"
            print(
                f"  [{status}] {s.case_id} ({s.run_passes}/{s.run_total}): "
                f"tool={s.tool_called_correctly} args={s.symbols_correct} ans={s.answer_contains_expected}"
            )


# --------------------------------------------------------------------------- #
#  Main
# --------------------------------------------------------------------------- #
def run_multi_turn_case(
    mt_case: MultiTurnEvalCase,
    config: LLMConfig,
    runs_per_case: int = 1,
    agent_factory: Callable[[LLMConfig], ReActAgent] | None = None,
) -> list[EvalScore]:
    factory = agent_factory or (lambda cfg: ReActAgent(config=cfg, full_recent_turns=2))
    per_turn_runs: list[list[EvalScore]] = [[] for _ in mt_case.turns]

    for _ in range(runs_per_case):
        agent = factory(config)
        for idx, turn_case in enumerate(mt_case.turns):
            try:
                response = agent.ask(turn_case.prompt)
                score = _score_case(turn_case, response)
            except Exception as e:
                score = _error_score(turn_case, e)
            per_turn_runs[idx].append(score)

    return [_aggregate_runs(runs) for runs in per_turn_runs]


def run_eval(
    cases: list[EvalCase] | None = None,
    multi_turn_cases: list[MultiTurnEvalCase] | None = None,
    config: LLMConfig | None = None,
    runs_per_case: int = 1,
    delay: float = 4.0,
) -> list[EvalScore]:
    cases = EVAL_CASES if cases is None else cases
    multi_turn_cases = MULTI_TURN_EVAL_CASES if multi_turn_cases is None else multi_turn_cases
    cfg = config or LLMConfig()
    git_commit = _get_git_commit()
    csv_path = RESULTS_DIR / "eval_log.csv"

    all_scores: list[EvalScore] = []
    total_units = len(cases) + len(multi_turn_cases)

    for i, case in enumerate(cases, 1):
        print(f"[{i}/{total_units}] Evaluating: {case.id} ({case.category})", flush=True)
        run_scores: list[EvalScore] = []
        for _ in range(runs_per_case):
            try:
                response = run_agent(case.prompt, config=cfg)
                run_scores.append(_score_case(case, response))
            except Exception as e:
                run_scores.append(_error_score(case, e))
        all_scores.append(_aggregate_runs(run_scores))
        if delay > 0 and i < total_units:
            time.sleep(delay)

    for offset, mt_case in enumerate(multi_turn_cases, len(cases) + 1):
        print(
            f"[{offset}/{total_units}] Evaluating multi-turn: {mt_case.id} ({len(mt_case.turns)} turns)",
            flush=True,
        )
        all_scores.extend(run_multi_turn_case(mt_case, cfg, runs_per_case=runs_per_case))
        if delay > 0 and offset < total_units:
            time.sleep(delay)

    _append_to_csv(all_scores, cfg, git_commit, csv_path)
    _print_summary(all_scores, cfg, git_commit)

    return all_scores


def main():
    parser = argparse.ArgumentParser(description="Run portfolio agent eval suite")
    parser.add_argument("--dry", action="store_true", help="List cases without running")
    parser.add_argument("--runs", type=int, default=1, help="Runs per case (majority vote)")
    parser.add_argument("--model", type=str, default=None, help="Override model name")
    parser.add_argument("--temperature", type=float, default=None, help="Override temperature")
    parser.add_argument("--delay", type=float, default=4.0, help="Delay between cases in seconds")
    args = parser.parse_args()

    if args.dry:
        for c in EVAL_CASES:
            print(f"  [{c.category:10s}] {c.id:24s} -> {c.prompt[:60]}")
        for mt in MULTI_TURN_EVAL_CASES:
            print(f"  [{mt.category:10s}] {mt.id:24s} -> {len(mt.turns)} turns")
        total_turns = len(EVAL_CASES) + sum(len(mt.turns) for mt in MULTI_TURN_EVAL_CASES)
        print(
            f"\n  Total: {len(EVAL_CASES)} single-turn + {len(MULTI_TURN_EVAL_CASES)} multi-turn "
            f"({total_turns} turns)"
        )
        return

    cfg = LLMConfig()
    if args.model:
        cfg.model = args.model
    if args.temperature is not None:
        cfg.temperature = args.temperature

    runs = args.runs
    if cfg.temperature > 0 and runs == 1:
        print("Note: temperature > 0 detected, running each case 3 times (override with --runs)")
        runs = 3

    scores = run_eval(config=cfg, runs_per_case=runs, delay=args.delay)

    passed = sum(1 for s in scores if s.overall_pass)
    if passed / len(scores) < 0.8:
        sys.exit(1)


if __name__ == "__main__":
    main()
