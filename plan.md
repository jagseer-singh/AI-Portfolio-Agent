# Portfolio Management Agent — 12-Week Learning Plan

> **Core Goal:** Learn AI engineering and its tools deeply — **not just to write code**.
>
> **Learning Loop:** `Concept → Discussion → Code → Test → Weekly In-Depth Knowledge Test → Score Logged`
>
> **Weekly Knowledge Test Rule:** At the end of every week, I must give you an **in-depth knowledge test** (covering *why* things work, data flow, edge cases, trade-offs, and interview-style scenarios—not syntax memorization). After you answer, I will grade it, teach any gaps, and **update your scores and checkboxes in [tracker.md](tracker.md) myself**.
>
> **API Quota Constraint:** Hard limit of **500 requests/day**. Conserve calls using unit tests (`pytest`), dry-runs (`make eval-dry`), and targeted single-prompt demos. Reserve full 25-case eval runs (`make eval`) for milestone verification.

---

## Companion Docs
- Progress & knowledge tracking: [tracker.md](tracker.md)
- System design & living architecture: [docs/architecture.md](docs/architecture.md)
- Week 1 study notes: [docs/notes_week1.md](docs/notes_week1.md)

---

## Week 1: Pydantic, Trustworthy Evals & Baseline Metrics
Establish deterministic tool calling by forcing the LLM to output strict JSON using Pydantic schemas for fetching mock asset prices. Set up a trustworthy `make eval` command that eliminates LLM noise by running at temperature 0 (or running each case 3 times) and logging the git commit, model name, and temperature alongside each score row. Start writing your architecture document incrementally this week.

- [ ] Call LLM APIs enforcing strict Pydantic JSON schemas to fetch asset prices.
- [ ] Build an evaluation loop with 20+ varied prompts, tracking baseline scores via `make eval` at temperature 0.
- [ ] Log git commits and model parameters per eval run, and start drafting the architecture doc.

**Key learning focus:** Structured tool calling, request/response schemas, dispatcher pattern, 2-pass LLM flow, reproducible evals, rate-limit handling, and distinguishing model failures from eval-spec bugs.

---

## Week 2: Capstone Setup & Multi-Asset APIs
Scaffold the core Portfolio Management Agent and chain multiple API tools in a single execution flow. The agent will use static mock data (or manually provided snapshot values) to fetch holdings, then pull live prices for equities, bonds, gold, and crypto to calculate current valuations, ensuring it never connects to your actual live brokerage accounts.

- [ ] Scaffold the project environment and connect basic market data APIs.
- [ ] Chain a holdings-fetch tool directly into a live-price tool for diverse asset classes.
- [ ] Document the API chaining flow in your growing architecture doc.

**Key learning focus:** Provider abstraction pattern, multi-tool chaining ("compute" tools vs. raw data tools), safe mock boundaries (never touching live brokerage credentials), and isolating external API volatility behind deterministic defaults.

---

## Week 3: Manual ReAct Loop
Write a manual ReAct loop from scratch to see how an agent independently plans multi-step calculations. Once you have a basic 100-line working version, either stick with it or do a fast 1–2 hour port to LangGraph or the Claude SDK — do not get stuck trying to make the manual loop flawless before moving on.

- [ ] Write a basic ReAct loop (call model, execute tool, append result, repeat).
- [ ] Implement simple conversation state memory to persist context.
- [ ] *(Optional)* Do a light, time-boxed port of the loop to an agent framework.

**Key learning focus:** How Reason + Act loops actually work under the hood, stop conditions / safety caps, conversation state & tool message ordering, and when a framework adds value vs. raw code.

---

## Week 4: Secure MCP Server for Ledger
Build a custom Model Context Protocol (MCP) server to securely expose a mock SQL portfolio ledger and trade history. This implements the 2026 open standard to give the agent secure internal data access via a strictly read-only role.

- [ ] Set up a PostgreSQL instance with mock portfolio ledgers.
- [ ] Build an MCP server exposing parameterized queries via a read-only database role.
- [ ] Compare `stdio` versus HTTP transport protocols for MCP communication and document it.

**Key learning focus:** MCP architecture & contract, principle of least privilege (read-only DB roles), SQL injection prevention via parameterized queries, and transport trade-offs (`stdio` vs. HTTP/SSE/Streamable HTTP).

---

## Week 5: MCP Integration & Advanced Evals
Connect the agent framework to your MCP server so it can dynamically discover ledger queries. Use your `make eval` command to run prompt variations, tracking how accurately the agent maps vague user requests to the rigid database schema over time.

- [ ] Connect the agent client to the MCP server for dynamic tool discovery.
- [ ] Verify the agent successfully identifies and queries the SQL ledger.
- [ ] Run prompt variations, appending tool-selection error rate deltas to your log.

**Key learning focus:** Dynamic tool discovery vs. hardcoded tool registries, schema-grounding errors on ambiguous user prompts, and measuring eval deltas across prompt/tool changes.

---

## Week 6: Golden Evals & pgvector
Handle unstructured market data by parsing macroeconomic transcripts and market news. Chunk this data, generate vector embeddings, and store them via the `pgvector` extension. Hand-write 30–50 golden Q&A pairs on market impacts for your retrieval evaluation baseline.

- [ ] Parse market news and macro transcripts into manageable text chunks.
- [ ] Generate embeddings and insert them into a `pgvector`-enabled PostgreSQL database.
- [ ] Hand-write 30–50 golden Q&A pairs and add the `pgvector` schema to your architecture doc.

**Key learning focus:** Document ingestion & chunking trade-offs (size, overlap, metadata), vector embeddings & distance metrics, `pgvector` indexing, and why hand-crafted golden datasets matter.

---

## Week 7: RRF Hybrid Search
Upgrade the retrieval pipeline to hybrid search to overcome the limitations of pure vector similarity. Merge dense vector scores with BM25 keyword scores using Reciprocal Rank Fusion (RRF), then run `make eval` to measure the exact retrieval improvement against your golden set.

- [ ] Implement BM25 keyword matching using `rank_bm25` or a Postgres extension.
- [ ] Combine vector and BM25 scores using Reciprocal Rank Fusion (RRF).
- [ ] Evaluate the hybrid retrieval accuracy delta using your golden eval set.

**Key learning focus:** Where dense vector search fails (exact tickers, numbers, acronyms), how BM25 lexical scoring complements it, RRF rank-fusion math, and measuring retrieval precision/recall independently of generation.

---

## Week 8: Reranking, Deterministic Math & Citations
Add a cross-encoder to rerank hybrid results and force chunk citations. Verify these citations deterministically in code: every cited chunk ID must exist in the retrieved set to catch fabrications. Check rebalancing math deterministically by computing expected numbers in code, and calibrate an LLM-as-a-judge strictly for answer groundedness against your labels.

- [ ] Integrate a cross-encoder (like Cohere Rerank) to sort hybrid search results.
- [ ] Verify citations in code (fail if cited chunk ID is not in the retrieved set) and check math deterministically.
- [ ] Calibrate an LLM-as-a-judge for groundedness using 10–15 hand-labeled answers.

**Key learning focus:** Bi-encoder vs. cross-encoder trade-offs (latency vs. accuracy), deterministic guardrails over probabilistic outputs, hallucinated citation detection, and calibrating LLM-as-a-judge agreement against human labels.

---

## Week 9: Observability & Prefix Caching
Integrate tracing to monitor the agent's reasoning and latency. Check your specific model's actual minimum cacheable prefix size, load your tool definitions and policy block to exceed it, and run `make eval` back-to-back to catch the short cache TTLs.

- [ ] Integrate LangSmith or OpenTelemetry to trace agent execution and latency.
- [ ] Force caching by loading tool definitions and long policy blocks into the system prompt.
- [ ] Run `make eval` back-to-back to utilize short cache TTLs and analyze token math.

**Key learning focus:** Span-level tracing (LLM vs. tool latency bottlenecks), prompt/prefix caching mechanics (min prefix size, TTL, cache hits vs. misses), and real token-cost economics.

---

## Week 10: Idempotent Writes & Injection Defenses
Introduce a true write tool that inserts records into a `suggestions` table (`status: pending approval`) using a separate write-scoped DB role, making idempotency keys and retries functional. Defend against prompt injection by treating retrieved text as untrusted data and restricting which tools are callable post-retrieval.

- [ ] Add a write tool saving to a `suggestions` table using a separate write-scoped DB role, secured by idempotency keys.
- [ ] Implement a defense mitigation that restricts callable tools after untrusted text is retrieved.
- [ ] Plant a poisoned PDF and add it as a strict pass/fail case in `make eval`.

**Key learning focus:** Safe agent write paths (human-in-the-loop approval, separate DB roles, idempotency keys for retries), indirect prompt injection threat modeling, capability restriction post-retrieval, and adversarial eval testing.

---

## Week 11: Streaming Responses
Improve the system's perceived latency by streaming the agent's generation tokens and tool-execution statuses directly to the frontend using Server-Sent Events (SSE). Update your architecture doc with the streaming design.

- [ ] Implement SSE endpoints to stream token generation.
- [ ] Stream intermediate agent thoughts and mock trade suggestions to a UI.
- [ ] Compare the user experience of streaming versus blocking API calls.

**Key learning focus:** SSE protocol vs. WebSockets vs. polling, time-to-first-token (TTFT) vs. total latency, streaming tool-status events cleanly, and frontend state handling for incremental chunks.

---

## Week 12: Final Polish & System Design Review
Because you have been running `make eval` and documenting incrementally, this week is focused strictly on review. Analyze your historical eval metrics, finalize the architecture diagram, and practice articulating your system design for interviews.

- [ ] Polish the codebase and review the full history of your `make eval` metrics.
- [ ] Finalize the architecture diagram detailing the agent, MCP server, and `pgvector` database.
- [ ] Practice articulating system design choices, trade-offs, and scalability bottlenecks.

**Key learning focus:** Communicating architecture decisions, justifying trade-offs with eval evidence, identifying bottlenecks and failure modes, and interview-ready system storytelling.

---

## Supplemental Topics (Blind-Spot Fillers — Do Later / 1–2 Hours Each)
Lightweight conceptual add-ons to round out SDE interviews and day-to-day engineering without derailing the core 12 weeks:

- [ ] **High-level LLM mechanics:** Intuitive grasp of tokens, embeddings, attention, context windows, and sampling controls (`temperature` / `top-p`) — no heavy math required.
- [ ] **Context management & compaction:** Handling long conversations via truncation, summarization, and layered memory without overflowing context limits or blowing up token costs.
- [ ] **Model routing & fallbacks:** Picking cheap/fast models for simple turns vs. strong models for hard turns, plus graceful fallbacks during provider outages or rate limits.
- [ ] **Deployment basics:** Running the agent + PostgreSQL + MCP server cleanly (Docker, `asyncio` concurrency, multi-user rate limiting).
- [ ] **Skills (`SKILL.md` / progressive disclosure):** Reusable instruction playbooks loaded only when relevant. Only the short name/description sits in context; the full playbook loads on demand — saving tokens compared to stuffing everything into `SYSTEM_PROMPT`.
- [ ] **Rules (`GEMINI.md` / `AGENTS.md`):** Always-on instructions & guardrails (already in use in [`.agents/GEMINI.md`](.agents/GEMINI.md)).
- [ ] **Hooks:** Deterministic scripts that run automatically on agent lifecycle events (e.g., auto-run `ruff` or `pytest` after every file edit, or block unsafe commands).
- [ ] **Subagents / Multi-agent orchestration:** Spawning isolated helper agents with their own context window (useful for parallel work or keeping the main context clean — plus knowing when a single agent is simpler and cheaper).
