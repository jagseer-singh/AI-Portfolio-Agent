# Portfolio Management Agent — Progress & Knowledge Tracker

> **Purpose:** Track two things side-by-side:
> 1. **Project progress** — what's built, tested, and measured in `make eval`.
> 2. **Knowledge progress** — what you actually understand and can explain out loud without notes.
>
> **Companion Plan:** [plan.md](plan.md)

---

## 0. Current Session Handoff (Agent: Read First)

- **Last Updated:** 2026-12-22
- **Latest Git Commit:** `df17e30` (Week 3 code/docs uncommitted in working tree)
- **Active Week:** **Week 4 — Secure MCP Server for Ledger (Ready to Start — Concept First)**
- **Exact Next Step:** Quick 2-minute gap check on Week 3/Week 2 weak spots (`max_turns` eviction vs. loop stop, `repeated_tool_call` compact turn, `raise_for_status()`, and `PRICE_SOURCE=mock` = price API not LLM quota), then start **Week 4 concepts** (MCP architecture, read-only DB roles, parameterized SQL, `stdio` vs. HTTP transport).
- **Latest Verification:**
  - **Hardened Eval (`make eval`, post-Week 3, commit `4818460`):** **`44 / 46 (95.7%)`** on `gemini-3.5-flash-lite` (temp `0.0`, `PRICE_SOURCE=mock`): `multi_turn` **6/6**, `no_tool` **6/6**, `holdings` **4/4**, `multi` **3/3**, `edge_ambiguous` ✓, typos **2/2**! Only 2 fails: `val_unknown_acct` (real model miss — silently substituted `default` for `"retirement"`) and `edge_unknown` (eval synonym miss — said `"not a recognized"`).
  - **Week 3 Knowledge Test:** **`76.5 / 100`** (`3.3 / 5` avg confidence; Q1 15/15, Q2 14/15, Q5 9/10)
  - `pytest tests/ -q`: **45 / 45 passing** (`0.62s`, 0 API calls)
  - Live 3-turn E2E smoke test (`PRICE_SOURCE=mock`, `ReActAgent(full_recent_turns=2)`, ~5 LLM calls): Turn 1 fetched `get_portfolio_valuation` (`$118,207.75`), Turn 2 answered from memory (`0` tool calls, `BTC-USD +$13,216.05`), Turn 3 reused `default` and fetched `conservative` (`$105,814.00`).
  - Baseline eval (`make eval`, Week 1): **24 / 25 (96.0%)** on `gemini-3.5-flash-lite` (commit `84240f7`; old lenient scorer).
- **Strong Areas (Demonstrated):**
  - ReAct loop flow, termination & exact multi-turn message trace (Week 3: **Q1 15/15, Q2 14/15**)
  - Tokens vs. calls eval methodology & quadratic history tax (Week 3: **Q5 9/10**)
  - Silent-failure awareness for `average_cost` fallback (Week 2/3 callback: **5/5**)
  - Multi-tool chaining: Python compute tool vs. LLM-chained (Week 2: **25/25, 5/5** — interview-ready!)
  - Provider abstraction, dependency injection & composite routing (Week 2: **21.5/25, 4/5**)
- **Weak Spots / Revisit List:**
  - **`PRICE_SOURCE=mock` ≠ saving LLM calls** + **`cases × steps/case` quota math** (`make eval` with 25 cases ≈ **49–50** Gemini requests when cases do 1 tool call, not 25; `mock` isolates market price APIs for reproducible eval scores)
  - **`resp.raise_for_status()`** — knows `requests.get()` won't raise automatically; lock in the exact helper name (Week 3 Q7)
  - **Compact turn on `repeated_tool_call` abort** + **why malformed JSON skips `seen_calls`** (Week 3 Q3)
  - **Concrete framework capabilities** for interviews: checkpointing, HITL pause/resume interrupts, branching/subgraphs, standardized streaming/tracing (Week 3 Q6)
  - Backlog cleanup: `edge_ambiguous` assertion in [evals/prompts/eval_cases.py](evals/prompts/eval_cases.py)
- **Repo Rules to Remember:**
  - Learning-first: **concept → discussion → code → test → weekly in-depth test → update `tracker.md`**.
  - Quota: **500 req/day hard cap** (Tier 1: `pytest` / `make eval-dry` = 0 calls; Tier 2: single prompt = ~2 calls; Tier 3: full 25-case `make eval` = milestones only).

---

## Legend

- **Status:** `✅ Done` · `🟡 In Progress` · `⬜ Not Started` · `⏸ Blocked`
- **Confidence (1–5):**
  - `1` = Heard the term, fuzzy on how it works
  - `2` = Recognize it when reading code
  - `3` = Understand the flow and can build with references
  - `4` = Can implement and debug independently
  - `5` = Can teach it and defend trade-offs in an interview

---

## 1. 12-Week Overview Dashboard

| Week | Topic | Build Status | Knowledge Confidence (1–5) | Milestone Eval / Evidence | Notes |
|---:|---|---|---:|---|---|
| 1 | Pydantic, Trustworthy Evals & Baseline Metrics | ✅ Done | **4.0/5** (Test: 64/100 → MCQ: 5/5) | **24/25 (96.0%)** on `gemini-3.5-flash-lite` | [docs/notes_week1.md](docs/notes_week1.md) |
| 2 | Capstone Setup & Multi-Asset APIs | ✅ Done | **4.0/5** (Test: 89/100) | Live E2E ✓ (`gemini-3.5-flash-lite`, `get_portfolio_valuation`, `PRICE_SOURCE=live`) · `pytest` 30/30 | [docs/notes_week2.md](docs/notes_week2.md) |
| 3 | Manual ReAct Loop | ✅ Done | **3.3/5** (Test: 76.5/100) | Live 3-turn E2E ✓ (`ReActAgent`, Option C reused Turn 1 tool output) · `pytest` 37/37 | [docs/notes_week3.md](docs/notes_week3.md) |
| 4 | Secure MCP Server for Ledger | 🟡 Up Next | _/5 | — | Concept discussion first |
| 5 | MCP Integration & Advanced Evals | ⬜ Not Started | _/5 | — | — |
| 6 | Golden Evals & `pgvector` | ⬜ Not Started | _/5 | — | — |
| 7 | RRF Hybrid Search | ⬜ Not Started | _/5 | — | — |
| 8 | Reranking, Deterministic Math & Citations | ⬜ Not Started | _/5 | — | — |
| 9 | Observability & Prefix Caching | ⬜ Not Started | _/5 | — | — |
| 10 | Idempotent Writes & Injection Defenses | ⬜ Not Started | _/5 | — | — |
| 11 | Streaming Responses (SSE) | ⬜ Not Started | _/5 | — | — |
| 12 | Final Polish & System Design Review | ⬜ Not Started | _/5 | — | — |

---

## 2. Eval Metrics History

Source of truth: [evals/results/eval_log.csv](evals/results/eval_log.csv)

| Date (UTC) | Git Commit | Model | Temp | Cases | Passed | Pass Rate | Notes |
|---|---|---|---|---:|---:|---:|---|
| 2026-11-10 | `84240f7` | `gemini-3.5-flash` | 0.0 | 25 | 5 | 20% | Initial run (early rate-limit/model test) |
| 2026-11-10 | `84240f7` | `gemini-3.5-flash` | 0.0 | 25 | 0 | 0% | Run hit errors / 429s |
| 2026-11-10 | `84240f7` | `gemini-3.5-flash` | 0.0 | 25 | 0 | 0% | Run hit errors / 429s |
| 2026-11-10 | `84240f7` | `gemini-3.5-flash` | 0.0 | 25 | 0 | 0% | Run hit errors / 429s |
| 2026-11-10 | `84240f7` | `gemini-3.5-flash-lite` | 0.0 | 25 | **24** | **96%** | **Week 1 baseline** (`edge_ambiguous` false negative; old lenient scorer) |
| 2026-12-22 | `4818460` | `gemini-3.5-flash-lite` | 0.0 | 46 | **44** | **95.7%** | **Post-Week 3 hardened eval** (strict tool/args/all-answer checks, `multi_turn` 6/6, `no_tool` 6/6, `holdings` 4/4, `valuation` 3/4, `edge` 4/5) |

---

## 2b. Weekly Knowledge Test Log

| Week | Date | Score | Avg Confidence | Strongest Areas | Gaps to Revisit |
|---:|---|---:|---:|---|---|
| 1 | 2026-12-21 | **64 / 100** → **5/5 MCQ** | **4.0 / 5** | All 5 Week 1 areas locked in after gap review & MCQ re-check | Minor follow-up: practice explaining `dispatch_tool_call` + defense-in-depth out loud for interviews (4→5) |
| 2 | 2026-12-21 | **89 / 100** | **4.0 / 5** | Multi-tool chaining (**25/25**), Provider abstraction & DI (**21.5/25**), Mock boundaries & silent failures (**18/20**), Week 1 defense-in-depth callback (**13.5/15**) | Remember `resp.raise_for_status()` (Q7), tie `mock` default directly to eval reproducibility (Q1/Q8), surface fallback flags/errors instead of silent `average_cost` (Q6) |
| 3 | 2026-12-22 | **76.5 / 100** | **3.3 / 5** | ReAct loop & termination (**15/15**), exact multi-turn message trace (**14/15**), tokens-vs-calls eval design (**9/10**), `average_cost` silent-failure callback (**5/5**) | Compact turn on `repeated_tool_call` abort & malformed JSON `seen_calls` skip (Q3), `max_turns` evicts oldest turn (doesn't stop loop) (Q4), concrete framework features (Q6), `resp.raise_for_status()` (Q7), `PRICE_SOURCE=mock` = price API reproducibility NOT LLM quota (Q8) |

---

## 3. Knowledge Mastery Matrix

Use this after each week to verify you *learned* the concept rather than just shipping code.

| Week | Core Concept | Can Explain Why It Exists? | Can Trace Data Flow? | Knows Trade-offs / Failure Modes? | Confidence (1–5) | Study Note / Link |
|---:|---|:-:|:-:|---|---:|---|
| 1 | Structured tool calling (`strict: True`, JSON Schema via Pydantic) | [x] | [x] | [x] | 4/5 | [notes_week1.md](docs/notes_week1.md) — Req/Resp flow + `currency` check verified |
| 1 | Dispatcher pattern (`TOOL_REGISTRY` + `model_validate`) | [x] | [x] | [x] | 4/5 | [notes_week1.md](docs/notes_week1.md) — local execution verified via MCQ |
| 1 | 2-pass tool-calling loop & stateless message history | [x] | [x] | [x] | 4/5 | [notes_week1.md](docs/notes_week1.md) — `thought_signature` verified via MCQ |
| 1 | Reproducible evals (temp 0, commit SHA, eval false negatives) | [x] | [x] | [x] | 4/5 | [notes_week1.md](docs/notes_week1.md) — 3 scoring checks verified via MCQ |
| 1 | Rate limits (429), pacing & backoff | [x] | [x] | [x] | 4/5 | [notes_week1.md](docs/notes_week1.md) — 0-call Tier 1 verified via MCQ |
| 2 | Provider abstraction (`PriceProvider` ABC, `LivePriceProvider` routing) | [x] | [x] | [x] | 4/5 | [notes_week2.md](docs/notes_week2.md) — link `mock` default directly to eval reproducibility |
| 2 | Multi-tool chaining ("compute" tool vs. raw lookup / LLM-chained) | [x] | [x] | [x] | 5/5 | [notes_week2.md](docs/notes_week2.md) — interview-ready (`25/25`) |
| 2 | API sandboxing & mock-vs-live boundaries | [x] | [x] | [x] | 4/5 | [notes_week2.md](docs/notes_week2.md) — great silent-failure intuition |
| 2 | HTTP client trade-offs (`urllib.request` vs. `requests`) | [x] | [x] | [ ] | 3/5 | [notes_week2.md](docs/notes_week2.md) — revisit `resp.raise_for_status()` + stdlib zero-dep trade-off |
| 3 | Manual ReAct loop (plan → act → observe → repeat) | [x] | [x] | [x] | 4/5 | [notes_week3.md](docs/notes_week3.md) — Q1 `15/15`, Q2 `14/15` |
| 3 | Conversation state memory & safety caps | [x] | [x] | [ ] | 3/5 | [notes_week3.md](docs/notes_week3.md) — revisit compact abort turn & `max_turns` eviction |
| 3 | Custom loop vs. framework (LangGraph / Claude SDK) | [x] | [ ] | [ ] | 3/5 | [notes_week3.md](docs/notes_week3.md) — learn 2–3 concrete framework triggers |
| 4 | MCP protocol (resources, tools, host/client/server) | [ ] | [ ] | [ ] | _/5 | — |
| 4 | Read-only DB roles & parameterized SQL queries | [ ] | [ ] | [ ] | _/5 | — |
| 4 | `stdio` vs. HTTP MCP transports | [ ] | [ ] | [ ] | _/5 | — |
| 5 | Dynamic tool discovery via MCP client | [ ] | [ ] | [ ] | _/5 | — |
| 5 | Measuring tool-selection error deltas on vague prompts | [ ] | [ ] | [ ] | _/5 | — |
| 6 | Chunking strategies & document ingestion | [ ] | [ ] | [ ] | _/5 | — |
| 6 | Vector embeddings & `pgvector` schema/indexing | [ ] | [ ] | [ ] | _/5 | — |
| 6 | Designing golden Q&A retrieval datasets | [ ] | [ ] | [ ] | _/5 | — |
| 7 | BM25 lexical search vs. dense vector similarity | [ ] | [ ] | [ ] | _/5 | — |
| 7 | Reciprocal Rank Fusion (RRF) math & tuning | [ ] | [ ] | [ ] | _/5 | — |
| 8 | Cross-encoder reranking vs. bi-encoder retrieval | [ ] | [ ] | [ ] | _/5 | — |
| 8 | Deterministic citation & math verification | [ ] | [ ] | [ ] | _/5 | — |
| 8 | Calibrating LLM-as-a-judge against human labels | [ ] | [ ] | [ ] | _/5 | — |
| 9 | Tracing & span latency analysis (LangSmith / OTel) | [ ] | [ ] | [ ] | _/5 | — |
| 9 | Prefix caching (min prefix size, TTL, token math) | [ ] | [ ] | [ ] | _/5 | — |
| 10 | Idempotency keys & separate write-scoped DB roles | [ ] | [ ] | [ ] | _/5 | — |
| 10 | Indirect prompt injection & post-retrieval tool restriction | [ ] | [ ] | [ ] | _/5 | — |
| 11 | Server-Sent Events (SSE) vs. blocking / WebSockets | [ ] | [ ] | [ ] | _/5 | — |
| 11 | TTFT & streaming intermediate tool statuses | [ ] | [ ] | [ ] | _/5 | — |
| 12 | End-to-end architecture trade-offs & bottlenecks | [ ] | [ ] | [ ] | _/5 | — |
| + | Supplemental: LLM mechanics (tokens, embeddings, attention, temp/top-p) | [ ] | [ ] | [ ] | _/5 | Do later (see [plan.md](plan.md)) |
| + | Supplemental: Context management & compaction | [ ] | [ ] | [ ] | _/5 | Do later (see [plan.md](plan.md)) |
| + | Supplemental: Model routing & provider fallbacks | [ ] | [ ] | [ ] | _/5 | Do later (see [plan.md](plan.md)) |
| + | Supplemental: Deployment basics (Docker, `asyncio`, rate limiting) | [ ] | [ ] | [ ] | _/5 | Do later (see [plan.md](plan.md)) |
| + | Supplemental: Skills (`SKILL.md` / progressive disclosure) | [ ] | [ ] | [ ] | _/5 | Do later (see [plan.md](plan.md)) |
| + | Supplemental: Rules (`GEMINI.md` / `AGENTS.md`) | [ ] | [ ] | [ ] | _/5 | Do later (see [plan.md](plan.md)) |
| + | Supplemental: Hooks (lifecycle scripts) | [ ] | [ ] | [ ] | _/5 | Do later (see [plan.md](plan.md)) |
| + | Supplemental: Subagents / Multi-agent orchestration | [ ] | [ ] | [ ] | _/5 | Do later (see [plan.md](plan.md)) |

---

## 4. Week-by-Week Checklist

### Week 1: Pydantic, Trustworthy Evals & Baseline Metrics — `✅ Done`
**Project tasks:**
- [x] Strict Pydantic JSON schemas for asset prices ([src/tools/schemas.py](src/tools/schemas.py))
- [x] Mock price book & dispatcher ([src/tools/mock_data.py](src/tools/mock_data.py))
- [x] LLM client with tool-call loop & 429 retry ([src/agent/llm_client.py](src/agent/llm_client.py))
- [x] Eval harness with 25 prompts + `make eval` at temp 0 ([src/evals/run_eval.py](src/evals/run_eval.py), [evals/prompts/eval_cases.py](evals/prompts/eval_cases.py))
- [x] Log git commit, model, and temperature per eval run ([evals/results/eval_log.csv](evals/results/eval_log.csv))
- [x] Draft architecture doc ([docs/architecture.md](docs/architecture.md)) & study notes ([docs/notes_week1.md](docs/notes_week1.md))
- [x] 18 unit tests written ([tests/test_schemas_and_tools.py](tests/test_schemas_and_tools.py))

**Knowledge check (explain in your own words):**
- [x] Why does `strict: True` + Pydantic validation beat trusting raw JSON from the LLM?
- [x] Why must the `assistant` message with `tool_calls` appear before `role: "tool"` messages?
- [x] Why was `edge_ambiguous` a false negative rather than a model failure?

---

### Week 2: Capstone Setup & Multi-Asset APIs — `✅ Done`
**Project tasks:**
- [x] Draft pluggable price provider interface ([src/tools/price_provider.py](src/tools/price_provider.py)) *(now includes Yahoo Finance, CoinGecko & composite `LivePriceProvider`)*
- [x] Draft mock brokerage holdings tool ([src/tools/holdings.py](src/tools/holdings.py))
- [x] Draft portfolio valuation chaining tool ([src/tools/valuation.py](src/tools/valuation.py))
- [x] Wire `holdings` and `valuation` into `schemas.py` (`get_tool_definitions()`) and `TOOL_REGISTRY`
- [x] Connect `mock_data.py` & `valuation.py` to `get_price_provider()` instead of reading `MOCK_PRICES` directly
- [x] Add live market data providers (`yfinance` for equities/bonds/gold + CoinGecko free API for crypto)
- [x] Write unit tests for `price_provider.py`, `holdings.py`, and `valuation.py` (30/30 passing)
- [x] Update [docs/architecture.md](docs/architecture.md) with the API chaining flow
- [x] Write [docs/notes_week2.md](docs/notes_week2.md)

**Knowledge check:**
- [x] What problem does the `PriceProvider` abstract interface solve for testing and evals?
- [x] When should you chain tools inside Python (`valuation.py`) vs. letting the LLM chain them?
- [x] When is `urllib.request` enough vs. reaching for `requests`? *(Revisit `raise_for_status()`)*

---

### Week 3: Manual ReAct Loop — `✅ Done`
- [x] Basic ~150-line ReAct loop ([src/agent/react_agent.py](src/agent/react_agent.py)) with `stop_reason`, `ReActStep` trace, malformed JSON recovery, warn-once duplicate guard, and graceful `max_steps` synthesis
- [x] Hybrid Option C conversation state memory (`ConversationMemory`, atomic `Turn` objects, `full_recent_turns=2`, `max_turns=10`) + multi-turn CLI ([src/agent/chat_demo.py](src/agent/chat_demo.py))
- [x] Backwards-compatible `run_agent()` wrapper in [src/agent/llm_client.py](src/agent/llm_client.py) + 0-call unit tests ([tests/test_react_agent.py](tests/test_react_agent.py)) (`37/37` passing) + live 3-turn Gemini E2E smoke test
- [ ] *(Optional)* Time-boxed 1–2 hour port to LangGraph or Claude SDK
- [x] Study notes ([docs/notes_week3.md](docs/notes_week3.md))
- [x] Week 3 In-Depth Knowledge Test *(76.5/100, 3.3/5)*

---

### Week 4: Secure MCP Server for Ledger — `⬜ Not Started`
- [ ] PostgreSQL instance with mock portfolio ledger & trade history
- [ ] MCP server with parameterized queries via read-only DB role
- [ ] Document `stdio` vs. HTTP transport comparison
- [ ] Study notes (`docs/notes_week4.md`)

---

### Week 5: MCP Integration & Advanced Evals — `⬜ Not Started`
- [ ] Connect agent client to MCP server for dynamic tool discovery
- [ ] Verify agent identifies and queries the SQL ledger
- [ ] Run prompt variations & log tool-selection error-rate deltas
- [ ] Study notes (`docs/notes_week5.md`)

---

### Week 6: Golden Evals & `pgvector` — `⬜ Not Started`
- [ ] Parse and chunk market news & macro transcripts
- [ ] Generate embeddings & load into `pgvector`
- [ ] Hand-write 30–50 golden Q&A pairs for retrieval baseline
- [ ] Add `pgvector` schema to [docs/architecture.md](docs/architecture.md)
- [ ] Study notes (`docs/notes_week6.md`)

---

### Week 7: RRF Hybrid Search — `⬜ Not Started`
- [ ] Implement BM25 keyword search (`rank_bm25` or Postgres extension)
- [ ] Combine vector + BM25 using Reciprocal Rank Fusion (RRF)
- [ ] Measure retrieval accuracy delta on golden set via `make eval`
- [ ] Study notes (`docs/notes_week7.md`)

---

### Week 8: Reranking, Deterministic Math & Citations — `⬜ Not Started`
- [ ] Integrate cross-encoder reranker (e.g., Cohere Rerank)
- [ ] Enforce & deterministically validate cited chunk IDs against retrieved set
- [ ] Compute expected rebalancing math deterministically in code
- [ ] Calibrate LLM-as-a-judge for groundedness against 10–15 hand-labeled answers
- [ ] Study notes (`docs/notes_week8.md`)

---

### Week 9: Observability & Prefix Caching — `⬜ Not Started`
- [ ] Integrate LangSmith or OpenTelemetry tracing
- [ ] Verify model's minimum cacheable prefix size & structure system prompt + tools + policy block
- [ ] Run `make eval` back-to-back to catch short cache TTLs & analyze token math
- [ ] Study notes (`docs/notes_week9.md`)

---

### Week 10: Idempotent Writes & Injection Defenses — `⬜ Not Started`
- [ ] Write tool inserting into `suggestions` (`pending approval`) via separate write-scoped DB role
- [ ] Implement idempotency keys & retry safety
- [ ] Restrict callable tools after untrusted retrieved text enters context
- [ ] Add poisoned PDF as strict pass/fail test case in `make eval`
- [ ] Study notes (`docs/notes_week10.md`)

---

### Week 11: Streaming Responses — `⬜ Not Started`
- [ ] SSE endpoints streaming generation tokens
- [ ] Stream intermediate agent thoughts/tool statuses & mock trade suggestions to UI
- [ ] Compare streaming vs. blocking UX and update [docs/architecture.md](docs/architecture.md)
- [ ] Study notes (`docs/notes_week11.md`)

---

### Week 12: Final Polish & System Design Review — `⬜ Not Started`
- [ ] Polish codebase & analyze full `eval_log.csv` history
- [ ] Finalize architecture diagram (agent, MCP server, `pgvector`)
- [ ] Rehearse system design trade-offs, failure modes, and scaling bottlenecks

---

## 5. Backlog / Open Questions

- [x] Fix `edge_ambiguous` assertion in [evals/prompts/eval_cases.py](evals/prompts/eval_cases.py) (uses `expected_any_symbols=["GLD", "XAUUSD"]` — passes in `44/46` eval!).
- [x] Fix silent `average_cost` fallback in [src/tools/valuation.py](src/tools/valuation.py) (`price_source`, `price_stale`, top-level `warnings`).
- [ ] Add `"not a recognized"` / `"unrecognized"` synonym to `edge_unknown` and tighten `SYSTEM_PROMPT` / `account_id` handling so `"retirement"` isn't silently mapped to `"default"` (`val_unknown_acct`).
- [ ] Align [.env.example](.env.example) and [docs/architecture.md](docs/architecture.md) with actual provider setup (`GEMINI_API_KEY` + OpenAI fallback).
- [x] Add `eval-dry` to `.PHONY` and header comment in [Makefile](Makefile).
- [x] Decide & wire free live market-data APIs (`yfinance` for equities/bonds/gold, CoinGecko via `requests` for crypto).
- [x] Run Week 2 In-Depth Knowledge Test and log scores in `tracker.md`. *(89/100, 4.0/5)*
- [ ] Check Week 1–12 progress against Supplemental blind-spot topics in [plan.md](plan.md).

---

## 6. How to Use This Tracker

1. **Before coding a task:** Understand the concept first and discuss trade-offs before writing code.
2. **After finishing a task:** Tick the build box **only** after verifying with unit tests / dry-run / demo.
3. **End of each week (In-Depth Knowledge Test):** I administer an in-depth test covering that week's concepts, data flow, debugging, and trade-offs. Based on your answers, I grade each area, explain gaps, and **update your Confidence (1–5) scores and Knowledge Matrix checkboxes directly here**.
4. **Milestones only:** Run full `make eval` sparingly to stay within the **500 requests/day** quota and log each result row in Section 2.
