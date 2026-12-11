# 10-Minute Video Demo Script & Rubric Checklist

## Timestamped Walkthrough Plan (Target: 9:30 – 10:00)
1. **0:00 – 1:15 | Problem Statement & Architecture**
   - State track (**Agent Track #4 — E-Commerce Return & Refund Decision Agent**), pattern (**Gatekeeper / Policy-Routing Graph**), and local model (`qwen3:4b`, `num_ctx=8192`).
   - Walk through the architecture diagram: why 4B models need deterministic tool filtering (<= 4 tools) and `recursion_limit=6`.
2. **1:15 – 3:00 | GitHub Repo Walkthrough**
   - Show clean folder layout (`src/config.py`, `src/prompts.py`, `src/agent/mcp_server.py`, `src/agent/graph.py`, `eval/dataset.json`, `eval/run_eval.py`).
   - Highlight MCP tool filtering (keeping `read_query` + 2 FastMCP tools = 3 total) and conditional routing code.
3. **3:00 – 5:30 | Live App Run (2 Contrast Cases)**
   - Run **Case A (`ORD-1004` — Approved):** Show exact boundary pass ($200, day 30) and verify the newly written row in `orders.db`.
   - Run **Case B (`ORD-1006` or `ORD-1014` — Escalated):** Show deterministic rejection and escalation ticket logged in SQLite.
4. **5:30 – 7:15 | Automated Evaluation Run**
   - Execute `python eval/run_eval.py` live (or show live summary output) across all 15 edge-case orders, highlighting classification accuracy and SQLite state verification.
5. **7:15 – 8:45 | Langfuse Trace Walkthrough**
   - Open Langfuse Cloud dashboard: show `session_id` grouping, `approved`/`escalated` tags, exact SQL query input/output, FastMCP tool spans, latency, and token usage.
6. **8:45 – 10:00 | Failure-to-Fix Post-Mortem**
   - Compare the `before_fix` vs. `after_fix` Langfuse traces and explain the concrete engineering fix that eliminated the 4B failure mode.

## Pre-Submission Checklist (100 Marks)
- [ ] `README.md` declares Track, Topic, Orchestration Pattern, and Ollama 4B model.
- [ ] `README.md` has exact one-command setup/run steps (`ollama pull`, install deps, `seed_db.py`, launch `app.py`).
- [ ] `README.md` links to Google Drive demo video set to **"Anyone with the link can view"**.
- [ ] `docs/langfuse_traces/` contains exported screenshots/JSON for trace tree, latency, token usage, eval dashboard, and before/after fix.
- [ ] `.env.example` committed; `.env` is in `.gitignore` (no leaked Langfuse keys).
- [ ] Total active MCP tools exposed to agent is strictly <= 4 and `recursion_limit=6` is verified in code.
