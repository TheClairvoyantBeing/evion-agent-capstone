# ADLC: Agent Development Lifecycle & Build Plan

Unlike traditional SDLC, agentic systems fail probabilistically at tool boundaries, prompt edge cases, and loop termination. This 7-phase ADLC enforces deterministic guardrails, early observability, and measurable failure-to-fix iteration.

## Phase 0: Environment & Hardware Readiness
1. **Verify Python:** Confirm Python 3.11+ (`python --version`); if the Windows Store alias triggers, install Python 3.11/3.12 or `uv` and create `.venv`.
2. **Pull Target Model:** Run `ollama pull qwen3:4b` (matches the ~4B brief requirement) and verify tool-calling + `num_ctx=8192` VRAM fit via `ollama ps` and `nvidia-smi`.
3. **Provision Langfuse Cloud:** Create a free Hobby account at `cloud.langfuse.com`, generate `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY`, and store them in `.env` (never commit `.env`).
4. **Scaffold Standard Repo:** Initialize `<your-name>-agent-capstone/` matching the required directory layout (`data/`, `src/agent/`, `eval/`, `docs/langfuse_traces/`).

**Exit Gate:** `python -c "import langchain, langgraph, langfuse, fastmcp"` succeeds; Ollama responds to a 1-turn test prompt with >= 2 GB free system RAM.

## Phase 1: Data & MCP Tooling Layer (20 Marks)
1. Write `data/seed_db.py` to generate `data/orders.db` with `orders` and `refund_tickets` tables seeded with the 15 deterministic test cases.
2. Verify official `mcp-server-sqlite` launches cleanly over stdio (via `uvx mcp-server-sqlite --db-path data/orders.db` or `npx`/`python -m`).
3. Implement `src/agent/mcp_server.py` using `fastmcp` exposing strictly two narrowly typed tools:
   - `verify_return_policy(...)`
   - `log_ticket_decision(...)`
4. Connect both servers in `src/agent/graph.py` via `langchain-mcp-adapters` (`MultiServerMCPClient`) and **explicitly filter** `mcp-server-sqlite` tools down to `read_query` only so the agent sees **3 tools total** (<= 4 cap).

**Exit Gate:** Standalone unit script invokes all 3 MCP tools cleanly and verifies `refund_tickets` row creation.

## Phase 2: Gatekeeper Graph Orchestration (25 Marks)
1. Define typed `AgentState` in `src/agent/graph.py`.
2. Implement explicit LangGraph nodes (do NOT rely on an unconstrained ReAct loop):
   - `parse_and_fetch_order` -> calls `read_query`
   - `evaluate_policy` -> calls `verify_return_policy`
   - Conditional router (`route_decision`) -> branches purely on deterministic `eligible: bool`
   - `auto_approve` -> calls `log_ticket_decision(decision="approved", ...)` + drafts approval response
   - `human_escalate` -> calls `log_ticket_decision(decision="escalated", ...)` + drafts escalation response
3. Compile graph with `recursion_limit=6` enforced at invocation.

**Exit Gate:** Smoke tests on 1 happy-path order and 1 escalation order complete in <= 5 steps without malformed tool JSON.

## Phase 3: Prompt Management & Langfuse Observability (20 Marks)
1. Centralize system/node prompts in `src/prompts.py` with explicit version constants (e.g., `PROMPT_VERSION = "v1"`) and mirror in Langfuse Prompt Management.
2. Configure shared `CallbackHandler` in `src/config.py` attaching:
   - `session_id` (unique per user request / eval case)
   - Dynamic tags: `["agent-track", f"decision:{decision}", f"model:{OLLAMA_MODEL}"]`
   - Metadata: `order_id`, `prompt_version`, `reason_code`
3. Inspect trace tree in Langfuse UI to confirm SQL queries, FastMCP payloads, routing branches, token counts, and node latencies are captured.

**Exit Gate:** Every run produces a clean, readable trace tree in Langfuse with the exact `approved` or `escalated` tag.

## Phase 4: Deterministic Evaluation Harness (20 Marks — Part 1)
1. Create `eval/dataset.json` with all 15 edge-case scenarios and upload/sync to a **Langfuse Dataset**.
2. Build `eval/run_eval.py` to:
   - Reset `data/orders.db` before each eval run for reproducibility.
   - Run all 15 cases through the compiled graph with Langfuse callbacks.
   - Score each run programmatically on 3 binary metrics logged to Langfuse:
     - `decision_match` (`1.0` if `approved`/`escalated` matches ground truth, else `0.0`)
     - `reason_code_match` (`1.0` if policy reason matches)
     - `db_state_verified` (`1.0` if `refund_tickets` contains the exact matching row)

**Exit Gate:** Baseline evaluation run completes end-to-end and logs scores to the Langfuse Evaluation Dashboard.

## Phase 5: Failure-to-Fix Loop (20 Marks — Part 2)
1. Run `v1` baseline on all 15 cases (or intentionally capture an authentic 4B failure such as malformed `order_id` string, boundary-day date math confusion, or non-existent order hallucination).
2. Export the failing trace screenshot/JSON to `docs/langfuse_traces/before_fix_*`.
3. Diagnose root cause and implement a targeted fix (prompt hardening, Pydantic schema tightening, or deterministic fallback handling).
4. Re-run `eval/run_eval.py` as `v2`, confirm jump to 100% pass rate, export `docs/langfuse_traces/after_fix_*`, and document the post-mortem in `eval/failure_case.md`.

**Exit Gate:** Documented before/after Langfuse trace comparison showing measurable score improvement.

## Phase 6: UI, Packaging & 10-Minute Demo (15 Marks)
1. Build a crisp demo UI in `src/app.py` (Streamlit or CLI with Rich tables) showing: input form, live SQLite lookup, policy verdict, decision badge, updated DB row, and Langfuse trace link.
2. Verify clean reproduction from scratch using only the commands in `README.md`.
3. Record a structured 10-minute demo video, upload to Google Drive ("Anyone with the link"), and add link + trace screenshots to `README.md`.
