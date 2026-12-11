# Evaluation Failure-to-Fix

## Failure Summary

The first live 15-case graph evaluation treated every seeded order as missing.
Before the fix, the local scores were:

| Metric | Baseline |
|---|---:|
| Decision accuracy | 12/15 |
| Reason-code accuracy | 1/15 |
| SQLite audit verification | 1/15 |
| Within recursion limit | 15/15 |

## Before-Fix Evidence

The failure was reproduced with the real `mcp-server-sqlite` stdio process.
Its `read_query` response contained the order rows as Python-literal text
(for example, `"[{'order_id': 'ORD-1004', ...}]"`), which the graph's
JSON-only response decoder did not parse. The MCP server also required SDK
1.26.0: its latest unconstrained isolated environment failed at startup because
the current SDK did not provide the resource API it used.

## Root Cause

Two independent upstream compatibility assumptions were incorrect:

1. The graph assumed SQLite MCP result text was JSON, but the server returns a
   Python literal representation.
2. `uvx` resolved the SQLite server's MCP SDK independently of the project's
   pinned SDK, allowing an incompatible SDK version.

## Fix Implemented

- Pin the isolated SQLite MCP process to `mcp==1.26.0`.
- Decode JSON text first, then parse non-JSON tool result text with
  `ast.literal_eval`, which parses literals without executing code.
- Add a regression test for the exact MCP text-content response shape.

## After-Fix Evidence

The real 15-case evaluation passed every case in three graph steps:

| Metric | After fix |
|---|---:|
| Decision accuracy | 15/15 (100%) |
| Reason-code accuracy | 15/15 (100%) |
| SQLite audit verification | 15/15 (100%) |
| Within recursion limit | 15/15 (100%) |

The complete per-case report was written locally to the ignored
`eval/results.json`. The Streamlit UI was also exercised with live Ollama
extraction for an approval (`ORD-1004`) and an escalation (`ORD-1006`).

Langfuse credentials were not configured during validation, so there are no
Langfuse trace exports or screenshots to attach yet.
