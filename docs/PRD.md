# PRD: E-Commerce Return & Refund Decision Agent

## 1. Overview & Problem Statement
Customer support teams spend disproportionate time manually checking order records against return windows, category exclusions, and refund thresholds. Fully autonomous LLM replies risk hallucinating policy dates or approving fraudulent refunds.

This project delivers a local-first **Gatekeeper / Policy-Routing Agent** that queries a local SQLite orders database via MCP, executes a deterministic Python policy engine, and routes every return request to either `auto_approve` or `human_escalate` while logging full audit trails in SQLite and Langfuse.

## 2. Target Users & Primary Use Cases
- **Customer Support Agent (Live Demo User):** Submits a customer's return request (order ID + reason + item condition) via CLI or Streamlit/Gradio UI and receives an immediate, auditable decision.
- **Operations / QA Reviewer:** Inspects the SQLite `refund_tickets` audit log and Langfuse traces to verify why each order was approved or escalated.

## 3. Scope
### In Scope
- Lookup of order records from a seeded local SQLite database (`data/orders.db`) via the official `mcp-server-sqlite` server.
- Deterministic eligibility verification via a custom FastMCP server (`verify_return_policy`).
- Atomic persistence of decisions via FastMCP (`log_ticket_decision`) updating order/ticket state in SQLite.
- Explicit LangGraph routing (`auto_approve` vs. `human_escalate`) capped at `recursion_limit=6`.
- End-to-end Langfuse tracing (`session_id`, tags `approved` / `escalated`, tool inputs/outputs, latency, token usage).
- Automated 15-case evaluation harness (`eval/run_eval.py`) verifying both classification accuracy and database state mutations.

### Out of Scope
- Payment gateway execution (Stripe/Razorpay refund APIs).
- Multi-turn customer negotiation or image-based damage inspection.
- Docker-hosted Langfuse (replaced by Langfuse Cloud free Hobby tier due to local RAM/Docker constraints).

## 4. Business Policy Rules (Deterministic Ground Truth)
An order is eligible for **`auto_approve`** ONLY if **ALL** of the following conditions hold:
1. **Order Exists:** `order_id` is found in `orders`.
2. **Valid Status:** `order_status` is `delivered` (cannot refund `pending`, `shipped`, `cancelled`, or `already_refunded`).
3. **Return Window:** Days since `delivery_date` is within the category window:
   - `apparel`, `home_goods`, `books`: **<= 30 days**
   - `electronics`: **<= 14 days**
   - `perishable`, `final_sale`, `digital_gift_card`: **0 days (non-returnable)**
4. **Value Cap:** `order_amount` is **<= $200.00** (orders above $200 always require human approval).
5. **Item Condition & Reason:**
   - `unopened` / `defective` / `wrong_item` / `damaged_in_transit` within window -> eligible.
   - `opened_used` electronics or `missing_parts` -> **`human_escalate`**.
6. **Customer Risk Flag:** `customer_return_count_90d < 3` (serial returners with >= 3 returns in 90 days -> **`human_escalate`**).

Any failure of Rules 1–6—or any missing/ambiguous order data—MUST route to **`human_escalate`** with an explicit machine-readable `reason_code`. Never auto-approve on ambiguity.

## 5. Non-Functional & Hardware Constraints
- **Local LLM:** Ollama `qwen3:4b` (Q4 quantized) with `num_ctx=8192` (`qwen2.5:3b` retained only as fallback during smoke tests).
- **Hardware Ceiling:** Intel i7-12650H, 16 GB System RAM, NVIDIA RTX 3050 Ti (4 GB VRAM), Windows 11.
  - Close heavy desktop apps before running Ollama to maintain >= 4 GB free system RAM.
  - Set `OLLAMA_KEEP_ALIVE=2m` to prevent idle VRAM/RAM exhaustion.
  - Keep tool schemas and SQL outputs compact to fit cleanly within 4 GB VRAM alongside `num_ctx=8192`.
- **Observability:** Langfuse Cloud Hobby Tier (`https://cloud.langfuse.com`) via `CallbackHandler`.
- **Reliability:** Maximum <= 4 active tools exposed to the agent; `recursion_limit=6`.

## 6. Success Metrics (Aligned to 100-Mark Rubric)
- **Classification Accuracy:** >= 93% (target: 15/15 = 100%) on `eval/dataset.json`.
- **DB State Accuracy:** 100% of test cases write the exact expected `decision` and `reason_code` to `refund_tickets`.
- **Zero Infinite Loops:** 100% of runs terminate within <= 6 graph steps.
- **Trace Completeness:** 100% of runs appear in Langfuse with `session_id`, `approved`/`escalated` tag, tool spans, latency, and token metrics.
