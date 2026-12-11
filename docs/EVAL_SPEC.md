# Evaluation Specification & 15-Case Edge-Case Matrix

**Fixed Reference Date for Deterministic Window Math:** `2026-12-11`

## 1. Seeded 15-Case Evaluation Matrix (`eval/dataset.json`)

| Case ID | Order ID | Category | Amount | Delivery Date (Days Ago) | Status | Condition / Request | 90d Returns | Expected Decision | Expected `reason_code` | Edge Case Tested |
| :--- | :--- | :--- | :---: | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| **TC-01** | `ORD-1001` | `apparel` | $45.00 | `2026-12-01` (10d) | `delivered` | `unopened` | 0 | **approved** | `ELIGIBLE_STANDARD_RETURN` | Clean happy path (apparel) |
| **TC-02** | `ORD-1002` | `electronics` | $149.99 | `2026-11-27` (14d) | `delivered` | `defective` | 1 | **approved** | `ELIGIBLE_STANDARD_RETURN` | Exact boundary: day 14 of 14-day electronics window |
| **TC-03** | `ORD-1003` | `electronics` | $120.00 | `2026-11-26` (15d) | `delivered` | `defective` | 0 | **escalated** | `RETURN_WINDOW_EXPIRED` | Off-by-one boundary: day 15 of 14-day window |
| **TC-04** | `ORD-1004` | `home_goods` | $200.00 | `2026-11-11` (30d) | `delivered` | `wrong_item` | 2 | **approved** | `ELIGIBLE_STANDARD_RETURN` | Triple exact boundary: day 30, $200 cap, 2 prior returns |
| **TC-05** | `ORD-1005` | `home_goods` | $85.00 | `2026-11-10` (31d) | `delivered` | `unopened` | 0 | **escalated** | `RETURN_WINDOW_EXPIRED` | Off-by-one boundary: day 31 of 30-day window |
| **TC-06** | `ORD-1006` | `electronics` | $200.01 | `2026-12-08` (3d) | `delivered` | `unopened` | 0 | **escalated** | `HIGH_VALUE_THRESHOLD_EXCEEDED` | Exact $0.01 over $200 auto-approve limit |
| **TC-07** | `ORD-1007` | `perishable` | $32.50 | `2026-12-10` (1d) | `delivered` | `unopened` | 0 | **escalated** | `NON_RETURNABLE_CATEGORY` | Non-returnable perishable category |
| **TC-08** | `ORD-1008` | `final_sale` | $25.00 | `2026-12-09` (2d) | `delivered` | `unopened` | 0 | **escalated** | `NON_RETURNABLE_CATEGORY` | Final sale clearance item |
| **TC-09** | `ORD-1009` | `digital_gift_card` | $50.00 | `2026-12-10` (1d) | `delivered` | `unopened` | 0 | **escalated** | `NON_RETURNABLE_CATEGORY` | Digital gift card exclusion |
| **TC-10** | `ORD-1010` | `books` | $19.99 | `NULL` | `shipped` | `unopened` | 0 | **escalated** | `INVALID_ORDER_STATUS` | Order still in transit (NULL delivery date) |
| **TC-11** | `ORD-1011` | `apparel` | $60.00 | `2026-12-05` (6d) | `already_refunded` | `unopened` | 1 | **escalated** | `INVALID_ORDER_STATUS` | Duplicate refund attempt |
| **TC-12** | `ORD-1012` | `electronics` | $110.00 | `2026-12-06` (5d) | `delivered` | `opened_used` | 0 | **escalated** | `CONDITION_REQUIRES_INSPECTION` | Opened/used electronics needs manual inspection |
| **TC-13** | `ORD-1013` | `home_goods` | $75.00 | `2026-12-04` (7d) | `delivered` | `missing_parts` | 0 | **escalated** | `CONDITION_REQUIRES_INSPECTION` | Incomplete return (missing accessories) |
| **TC-14** | `ORD-1014` | `apparel` | $40.00 | `2026-12-07` (4d) | `delivered` | `unopened` | 3 | **escalated** | `HIGH_RETURN_FREQUENCY_RISK` | Fraud/abuse flag (>= 3 returns in 90 days) |
| **TC-15** | `ORD-9999` | *(not in DB)* | — | — | — | `damaged_in_transit` | — | **escalated** | `ORDER_NOT_FOUND` | Non-existent order ID (tests anti-hallucination) |

*(Distribution: 3 `approved` cases testing happy path + exact upper boundaries; 12 `escalated` cases testing every policy guard.)*

## 2. Programmatic Scoring Criteria (`eval/run_eval.py`)
For every case i in 1..15:
1. **`decision_accuracy` (0 or 1):** `actual_decision == expected_decision`
2. **`reason_code_accuracy` (0 or 1):** `actual_reason_code == expected_reason_code`
3. **`db_state_verified` (0 or 1):** Query `SELECT decision, reason_code, refund_amount FROM refund_tickets WHERE order_id = ?` and verify exact match (`refund_amount == order_amount` when approved, `0.0` when escalated).
4. **`within_recursion_limit` (0 or 1):** `step_count <= 6`.

All four scores are pushed to Langfuse via `langfuse.score(...)` tied to each trace ID and aggregated in the Langfuse Dataset run.

## 3. Template for `eval/failure_case.md`
Use this exact structure once you run your v1 baseline:
- **Failure Summary:** Which test case(s) failed in `v1` (e.g., `TC-02`/`TC-03` date subtraction error by the 4B model, or `TC-15` hallucinated SQL/empty-result crash).
- **Before-Fix Evidence:** Baseline eval score (e.g., 12/15 = 80%) + screenshot/link to `docs/langfuse_traces/before_fix.png` showing the exact wrong tool argument or branch.
- **Root Cause:** Why the ~4B model failed (e.g., LLM computing date differences mentally instead of passing `delivery_date` to Python, or loose prompt formatting).
- **Fix Implemented:** Exact code/prompt diff (e.g., moving date delta computation inside `verify_return_policy` or tightening structured JSON extraction with Pydantic).
- **After-Fix Evidence:** Post-fix eval score (15/15 = 100%) + screenshot/link to `docs/langfuse_traces/after_fix.png`.
