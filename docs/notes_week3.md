# Week 3 Study Notes & Key Concepts

## 1. The Manual ReAct Loop (`src/agent/react_agent.py`)
**ReAct** (`Reason → Act → Observe → Repeat`) extends a basic single-turn tool wrapper into a controlled multi-step agent loop:
- **Reason:** Inspect conversation context + previous observations and decide what's still missing.
- **Act:** Emit structured tool calls (`get_portfolio_valuation`, `get_asset_price`, etc.).
- **Observe:** Read the tool output (or error/warning JSON) as a `role: "tool"` message.
- **Stop explicitly:** Every turn finishes with a structured `stop_reason` (`"completed"`, `"repeated_tool_call"`, or `"max_steps"`) and a `steps: list[ReActStep]` trace.

Routing `run_agent()` in `src/agent/llm_client.py` through `ReActAgent` keeps `make eval` and existing demos backwards-compatible with zero duplicated loop code.

---

## 2. Safety Guards & Stop Conditions
A naive `for _ in range(10):` loop fails in three predictable ways:
1. **Malformed JSON crash:** Moving `json.loads(tc.function.arguments)` *inside* `try/except` turns bad JSON into an error observation so the LLM can self-correct instead of crashing the turn.
2. **Duplicate / stuck loops (warn once):** Track `(tool_name, canonical_args_json)` per turn. On repeat #1 (`count == 2`), skip executing the tool and return a warning observation. On repeat #2 (`count >= 3`), hard-stop with `stop_reason="repeated_tool_call"` and store a **compact** turn so no unmatched `assistant(tool_calls)` message enters memory.
3. **Graceful cap at `max_steps`:** When the loop hits `max_steps`, make one final synthesis call with `tool_choice="none"` (falling back to a fixed message if that fails) so the turn always closes cleanly with an `assistant` message.

*(Subtle note: malformed JSON calls are NOT added to `seen_calls`, so two different broken strings don't falsely collide as `{}`.)*

---

## 3. Multi-Turn Conversation State Memory (Hybrid Option C)
LLMs are stateless — "memory" means re-sending prior `messages` on every call. Three common designs:
- **Option A (Full history):** Fast follow-ups, but token bloat + stale live-price risk + provider coupling (`thought_signature`).
- **Option B (Compact `(user, assistant)` only):** Tiny and provider-neutral, but follow-up questions often trigger extra tool + LLM calls.
- **Option C (Hybrid — what we built):** Keep full raw messages (including `tool_calls`, `role: "tool"`, and Gemini's `thought_signature`) for the most recent `full_recent_turns` (default `2`), compact older turns to `(user, final_assistant)`, and drop oldest turns past `max_turns` (default `10`).

**Tool-pairing invariant:** OpenAI and Gemini reject orphaned `role: "tool"` messages (HTTP 400). Storing history as atomic `Turn` objects makes it structurally impossible to slice in the middle of a `tool_calls` → `tool` sequence.

**Verified live (Gemini, 3 turns):**
- Turn 1 (`"What is my default portfolio worth?"`): 2 steps, 1 tool call (`get_portfolio_valuation`).
- Turn 2 (`"Which holding ... largest dollar unrealized gain?"`): **1 step, 0 tool calls** (reused Turn 1's tool JSON from memory).
- Turn 3 (`"Compare ... against my conservative portfolio."`): 2 steps, 1 tool call (reused `default`, fetched only `conservative`).

---

## 4. Manual Loop vs. Framework (LangGraph / Claude SDK)
- **Manual ~150-line loop wins** when learning, debugging, or running straightforward tool loops with minimal dependencies and fast mocked unit tests.
- **Frameworks earn their complexity** when you need built-in persistent checkpointing, human-in-the-loop pause/resume interrupts, complex branching/subgraphs, or standardized event streaming across teams.

---

## 5. Testing Strategy (0 LLM Quota)
- `tests/test_react_agent.py` injects a `FakeClient` and fake `tool_dispatcher` (same dependency-injection pattern as Week 2's `PriceProvider`) to test multi-step looping, malformed JSON recovery, warn-once duplicate stop + valid memory, `max_steps` synthesis (`tool_choice="none"`), and Option C compaction (`37/37` tests passing in `0.71s`).
