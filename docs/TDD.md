# TDD: Technical Design & Architecture Specification

## 1. High-Level Architecture

```text
User Request (Order ID, Reason, Condition)
        │
        ▼
┌──────────────────────────────────────────────────────────┐
│  src/app.py (Streamlit / CLI)                            │
│  + Langfuse CallbackHandler (session_id, tags, metadata) │
└───────────────────────────┬──────────────────────────────┘
                            ▼
┌──────────────────────────────────────────────────────────┐
│  LangGraph Gatekeeper Workflow (recursion_limit = 6)     │
│                                                          │
│  [1. extract_and_fetch_order]                            │
│       └── MCP: mcp-server-sqlite :: read_query           │
│                     │                                    │
│                     ▼                                    │
│  [2. verify_eligibility]                                 │
│       └── FastMCP: verify_return_policy                  │
│                     │                                    │
│           (Conditional Router)                           │
│          ┌──────────┴──────────┐                         │
│     eligible==True       eligible==False                 │
│          ▼                     ▼                         │
│  [3a. auto_approve]    [3b. human_escalate]              │
│       └── FastMCP: log_ticket_decision                   │
│          └──────────┬──────────┘                         │
│                     ▼                                    │
│             [4. format_response]                         │
└──────────────────────────────────────────────────────────┘
                            │
                            ▼
                 Local SQLite (data/orders.db)
```

## 2. Database Schema (`data/orders.db`)

```sql
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,          -- apparel | electronics | home_goods | books | perishable | final_sale | digital_gift_card
    order_amount REAL NOT NULL,
    delivery_date TEXT,              -- ISO YYYY-MM-DD (NULL if not yet delivered)
    order_status TEXT NOT NULL,      -- delivered | shipped | pending | cancelled | already_refunded
    customer_return_count_90d INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS refund_tickets (
    ticket_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('approved', 'escalated')),
    reason_code TEXT NOT NULL,
    refund_amount REAL NOT NULL,
    explanation TEXT NOT NULL,
    created_at TEXT NOT NULL
);
```

## 3. MCP Tool Contracts (Strictly 3 Active Tools — Cap <= 4)

> **Critical Implementation Note:** `mcp-server-sqlite` exposes 6 tools by default. Filter the tools returned by `MultiServerMCPClient.get_tools()` to keep **only `read_query`** so total tools = 3.

### Tool 1: `read_query` (External stdio: `mcp-server-sqlite`)
- **Purpose:** Read-only SQL SELECT to fetch the order record by `order_id`.
- **Constraint:** Prompt instructs strict parameterized-style lookup (`SELECT * FROM orders WHERE order_id = 'ORD-XXXX' LIMIT 1;`).

### Tool 2: `verify_return_policy` (Local FastMCP: `src/agent/mcp_server.py`)
```python
@mcp.tool()
def verify_return_policy(
    order_found: bool,
    order_status: str,
    category: str,
    order_amount: float,
    days_since_delivery: int,
    item_condition: str,
    customer_return_count_90d: int,
) -> dict:
    """
    Deterministic policy checker.
    Returns:
      {
        "eligible": bool,
        "recommended_decision": "approved" | "escalated",
        "reason_code": str,
        "policy_notes": str
      }
    """
```
- **Standard `reason_code` values:**
  - `ELIGIBLE_STANDARD_RETURN`
  - `ORDER_NOT_FOUND`
  - `INVALID_ORDER_STATUS`
  - `NON_RETURNABLE_CATEGORY`
  - `RETURN_WINDOW_EXPIRED`
  - `HIGH_VALUE_THRESHOLD_EXCEEDED`
  - `CONDITION_REQUIRES_INSPECTION`
  - `HIGH_RETURN_FREQUENCY_RISK`

### Tool 3: `log_ticket_decision` (Local FastMCP: `src/agent/mcp_server.py`)
```python
@mcp.tool()
def log_ticket_decision(
    order_id: str,
    decision: Literal["approved", "escalated"],
    reason_code: str,
    refund_amount: float,
    explanation: str,
) -> dict:
    """
    Writes audit row into refund_tickets in data/orders.db.
    If decision == 'approved', sets refund_amount = order_amount;
    if decision == 'escalated', sets refund_amount = 0.0 (pending review).
    Returns: {"ticket_id": str, "status": "logged", "decision": str}
    """
```

## 4. LangGraph State Schema (`src/agent/graph.py`)

```python
from typing import TypedDict, Optional, Literal

class ReturnAgentState(TypedDict):
    session_id: str
    user_query: str
    reference_date: str              # Fixed date (e.g., "2026-12-11") for deterministic evals
    order_id: Optional[str]
    item_condition: Optional[str]    # unopened | defective | wrong_item | damaged_in_transit | opened_used | missing_parts
    order_record: Optional[dict]
    policy_result: Optional[dict]
    decision: Optional[Literal["approved", "escalated"]]
    ticket_id: Optional[str]
    final_response: Optional[str]
    step_count: int
```

### Routing Logic (Zero LLM Guesswork on Final Branch)
```python
def route_after_policy(state: ReturnAgentState) -> Literal["auto_approve", "human_escalate"]:
    if state.get("policy_result") and state["policy_result"].get("eligible") is True:
        return "auto_approve"
    return "human_escalate"
```
*Why this design wins on a 4B model:* The 4B LLM handles **natural language extraction** (`order_id`, `item_condition`), **SQL tool invocation**, and **customer-facing explanation**, while Python + LangGraph enforce **date math, policy rules, branching, and DB writes** deterministically.

## 5. Configuration & Environment (`.env.example`)

```env
OLLAMA_MODEL=qwen3:4b
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_NUM_CTX=8192
OLLAMA_TEMPERATURE=0.0

LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=https://cloud.langfuse.com

SQLITE_DB_PATH=data/orders.db
REFERENCE_DATE=2026-12-11
```

## 6. Repository Structure (Standard Capstone Layout)
```text
<student-name>-agent-capstone/
├── README.md
├── .env.example
├── pyproject.toml
├── data/
│   ├── seed_db.py
│   ├── orders.db
│   └── sample_queries.json
├── src/
│   ├── config.py
│   ├── prompts.py
│   ├── agent/
│   │   ├── mcp_server.py
│   │   └── graph.py
│   └── app.py
├── eval/
│   ├── dataset.json
│   ├── run_eval.py
│   └── failure_case.md
└── docs/
    ├── PRD.md
    ├── ADLC.md
    ├── TDD.md
    ├── EVAL_SPEC.md
    └── langfuse_traces/
```
