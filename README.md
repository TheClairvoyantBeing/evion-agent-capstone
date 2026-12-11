# Evion Agent Capstone

## E-Commerce Return & Refund Decision Agent

**Agent Track #4 — E-Commerce Return & Refund Decision Agent**

**Orchestration pattern:** Gatekeeper / policy-routing LangGraph
**LLM provider:** Google Gemini `gemini-2.5-flash` (default) or local Ollama `qwen3:4b`

**GitHub:** [TheClairvoyantBeing/evion-agent-capstone](https://github.com/TheClairvoyantBeing/evion-agent-capstone)

The app accepts a natural-language return request via a chat interface. The
configured LLM extracts the order ID and item condition; the graph reads the
order from SQLite through `mcp-server-sqlite`, applies deterministic policy
checks through the local FastMCP server, routes the request to approval or
human review, and writes an audit ticket. The LLM never decides eligibility —
it only extracts fields. The Streamlit UI shows the full agent step timeline,
order record, policy result, decision, ticket ID, and session ID.

## Demo Preview

![Return & Refund Gatekeeper UI](docs/screenshots/streamlit_decision.png)

> Record a 60–90 second walkthrough on Google Drive (**Anyone with the link can
> view**) and paste the URL here before submitting. If you have a video link,
> replace the screenshot above with:
> `🎬 [Watch the demo](https://drive.google.com/your-link-here)`

## Datasets

The app ships two switchable datasets. Switch between them with the segmented
control in the sidebar — the database re-seeds automatically and the
conversation clears.

### databasesample.com returns dataset (default)

150 clothing-return records from the
[Product Returns and Refund Resolutions with Reason Codes](https://databasesample.com/datasets/product-returns-and-refund-resolutions-with-reason-codes)
dataset, published by databasesample.com under **CC0 1.0 Public Domain** (no
attribution required, no restrictions). Order IDs: `DS-0001` – `DS-0150`.

The importer (`data/import_databasesample.py`) joins the 6 source CSV tables,
shifts delivery dates so the latest aligns with the project reference date
`2026-12-11`, derives `customer_return_count_90d` from actual prior requests
in the data, and maps source reason codes to the app's item condition codes:

| Source reason | Item condition | Policy outcome |
| :--- | :--- | :--- |
| `arrived_damaged` | `damaged_in_transit` | Auto-approved (if in window) |
| `wrong_item_sent` | `wrong_item` | Auto-approved (if in window) |
| `not_as_described` | `defective` | Auto-approved (if in window) |
| `too_small`, `too_large`, `changed_mind`, `arrived_late` | `opened_used` | Escalated — requires inspection |

The raw CSVs (`data/databasesample/*.csv`) are excluded from Git
(re-downloadable, CC0). The generated fixture `data/databasesample_orders.json`
is committed.

### Synthetic USD fixtures

14 hand-authored USD orders (`ORD-1001` – `ORD-1014`, `ORD-9999` intentionally
absent) that cover every policy edge case the evaluation suite exercises:
non-returnable categories, expired return windows, high-value threshold,
high return frequency, and missing orders.

## LLM provider

The app supports two providers, controlled by `LLM_PROVIDER` in `.env`:

| Provider | Config | Extra install |
| :--- | :--- | :--- |
| `gemini` (default) | `GEMINI_MODEL`, `GOOGLE_API_KEY` | `uv sync --extra gemini` |
| `ollama` | `OLLAMA_MODEL`, `OLLAMA_BASE_URL` | Ollama running locally |

For Gemini, extraction uses `with_structured_output` (Pydantic schema) so the
response is a guaranteed typed object — no string parsing, no JSON fence
stripping needed. For Ollama, the model is called with `format="json"` and the
string response is parsed.

## Requirements

- Python **3.11 or newer** and [uv](https://docs.astral.sh/uv/)
- SQLite (included with Python)
- Either a **Google AI Studio API key** (free tier works) or **Ollama** running
  locally with `qwen3:4b` or `qwen2.5:3b` pulled

## Setup and run

Run all commands from the project directory.

### 1 — Install dependencies

```powershell
uv sync
```

To use Gemini (recommended — no local GPU required):

```powershell
uv sync --extra gemini
```

### 2 — Configure environment

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```
**macOS / Linux:**
```bash
cp .env.example .env
```

Open `.env` and set your provider. For Gemini:

```env
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your-key-here
GEMINI_MODEL=gemini-2.5-flash
```

For Ollama (pull the model first with `ollama pull qwen3:4b`):

```env
LLM_PROVIDER=ollama
OLLAMA_MODEL=qwen3:4b
OLLAMA_BASE_URL=http://localhost:11434
```

### 3 — Download and import the databasesample dataset

Download the 6 CSVs (no login required, CC0):

```powershell
$base = "https://database-sample-website.s3.eu-north-1.amazonaws.com/datasets/product-returns-and-refund-resolutions-with-reason-codes/v1/csv"
$out  = "data\databasesample"
New-Item -ItemType Directory -Force -Path $out | Out-Null
foreach ($t in @("customers","orders","products","order_lines","return_requests","return_resolutions")) {
    Invoke-WebRequest -Uri "$base/$t.csv" -OutFile "$out\$t.csv" -UseBasicParsing
}
```

Build the fixture JSON:

```powershell
uv run python data/import_databasesample.py
```

### 4 — Seed the database

```powershell
uv run python data/seed_db.py
```

Seeds 150 databasesample orders by default. To seed the synthetic fixtures
instead, or both together:

```powershell
uv run python data/seed_db.py --dataset synthetic
uv run python data/seed_db.py --dataset all
```

### 5 — Start the app

```powershell
uv run streamlit run src/app.py
```

Open **http://localhost:8501** in your browser. The terminal may print
`Stopping...` — this is normal when Streamlit cannot auto-open a browser; the
server is running.

Try: *"I want to return DS-0001. It arrived damaged in transit."*

## Langfuse (optional)

Create a Langfuse Cloud project at <https://cloud.langfuse.com> and add its
keys to `.env`:

```env
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_BASE_URL=https://cloud.langfuse.com
```

The graph attaches a callback when both keys are present. Never commit `.env`
or paste real credentials into `.env.example`.

## Evaluation

Seed the synthetic dataset first (the eval harness uses `ORD-` order IDs):

```powershell
uv run python data/seed_db.py --dataset synthetic
uv run --env-file .env python eval/run_eval.py
```

To save a JSON report:

```powershell
uv run --env-file .env python eval/run_eval.py --json-output eval/results.json
```

### Testing & Evaluation Results

| Suite | Cases | Passed | Failed | Notes |
| :--- | :---: | :---: | :---: | :--- |
| `pytest` unit tests | — | — | — | *run `uv run pytest -q` and fill in* |
| `eval/run_eval.py` harness | 15 | — | — | *run eval and fill in* |

## Troubleshooting — issues encountered during development

A record of every significant issue hit during the build, and how each was
resolved.

### `uv` not on PATH after install

**Symptom:** `uv : The term 'uv' is not recognized` immediately after running
the `irm ... | iex` installer.

**Cause:** The installer adds `uv` to `~/.local/bin` (or `~/.cargo/bin`), but
the current PowerShell session does not reload `PATH` automatically.

**Fix:** Close and reopen PowerShell, or run:
```powershell
$env:PATH += ";$env:USERPROFILE\.local\bin"
```

---

### `.venv` Python interpreter inaccessible (`Access is denied`)

**Symptom:** After `uv sync`, the `.venv` Python trampoline fails with
`permission denied (os error 5)` when invoked from certain sandboxed
environments.

**Cause:** The uv trampoline EXE at `.venv\Scripts\python.exe` resolves to a
locked system Python at
`AppData\Local\Python\pythoncore-3.14-64\python.exe` that the sandbox
environment cannot execute.

**Fix:** Run all Python commands through `uv run <command>` from your own
terminal (not from within a sandboxed IDE process). `uv run` manages the
interpreter path itself.

---

### Streamlit prints `Stopping...` on startup

**Symptom:** Running `uv run streamlit run src/app.py` prints two
`Stopping...` lines and returns to the prompt.

**Cause:** Streamlit tries to open a browser automatically and prints
`Stopping...` for each attempt that fails. The server itself is running
correctly.

**Fix:** Open **http://localhost:8501** manually. This is cosmetic only.

---

### `SyntaxError: leading zeros in decimal integer literals`

**Symptom:**
```
SyntaxError: leading zeros in decimal integer literals are not permitted;
use an 0o prefix for octal integers
```
pointing at a string like `"DS-0001"` inside a `st.chat_input(...)` call.

**Cause:** Python's AST parser misreads the Unicode curly-quote characters
`"` / `"` (U+201C / U+201D) used as quotation marks inside a regular string
literal. The sequence `"DS-0001"` looks to the parser like a numeric
literal `0001` with leading zeros.

**Fix:** Replace curly quotes with straight single quotes inside Python string
literals:
```python
# Before (broken):
"Describe your return — e.g. "Return DS-0001, arrived damaged""
# After (fixed):
"Describe your return — e.g. 'Return DS-0001, arrived damaged'"
```

---

### Gemini dependency missing (`LLM_PROVIDER=gemini requires the 'gemini' optional dependency`)

**Symptom:** Setting `LLM_PROVIDER=gemini` in `.env` raises:
```
LLM_PROVIDER=gemini requires the 'gemini' optional dependency.
Install it with: uv sync --extra gemini
```

**Cause:** `langchain-google-genai` is an optional dependency not installed by
the default `uv sync`.

**Fix:**
```powershell
uv sync --extra gemini
```

---

### Gemini returns plain text instead of JSON (`LLM response did not contain a JSON object`)

**Symptom:** Requests fail with `Could not extract a valid request: LLM
response did not contain a JSON object or JSON string.`

**Cause:** Unlike Ollama (which accepts `format="json"`), Gemini ignores
JSON-mode hints in the prompt and returns natural-language text wrapping the
JSON, or structured content objects rather than a plain string.

**Fix:** Switch extraction for the Gemini provider to use
`model.with_structured_output(PydanticSchema)`. This binds a typed Pydantic
model to the call and returns a guaranteed typed object — no string parsing or
fence stripping needed:
```python
class _Extraction(BaseModel):
    order_id: str = ""
    item_condition: str = ""

structured = model.with_structured_output(_Extraction)
result_obj = await structured.ainvoke([SystemMessage(...), HumanMessage(...)])
extracted = {"order_id": result_obj.order_id, "item_condition": result_obj.item_condition}
```

---

### `UserWarning: Model 'gemini-2.5-flash' uses fixed sampling defaults; temperature will be ignored`

**Symptom:** A `UserWarning` on every extraction call about `temperature`
being ignored.

**Cause:** `gemini-2.5-flash` has fixed sampling and does not accept a
`temperature` parameter.

**Fix:** Removed `temperature=0` from the `ChatGoogleGenerativeAI` constructor
in `src/config.py`.

---

### `qwen3:4b` model not found (Ollama 404)

**Symptom:**
```
Ollama extraction failed using model 'qwen3:4b': model 'qwen3:4b' not found (status code: 404)
```

**Cause:** The model was not pulled before starting the app, or Ollama is not
running.

**Fix (option A — use Gemini instead, no GPU required):**
```env
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your-key-here
```
**Fix (option B — pull the model):**
```powershell
ollama pull qwen3:4b
# or the smaller fallback:
ollama pull qwen2.5:3b
```

---

### Olist dataset — missing fields make full import impractical

**Investigation:** The Olist Brazilian E-Commerce dataset (~100k orders) was
considered as the primary dataset. It was rejected for this use case because:

- It contains **no return requests**, no item conditions, and no refund
  decisions — the three fields the policy engine requires.
- Downloading requires a **Kaggle account** (no direct URL).
- License is **CC BY-NC-SA 4.0** (non-commercial, share-alike).

Importing it would have meant generating all policy-critical fields
synthetically on top of real order metadata — worse than being honest that
the data is synthetic.

**Resolution:** Replaced with the
[databasesample.com CC0 returns dataset](https://databasesample.com/datasets/product-returns-and-refund-resolutions-with-reason-codes),
which has real reason codes, real resolutions, and direct download URLs with
no login required.

## Project layout

```text
data/seed_db.py                  Seed/reset the SQLite database
data/import_databasesample.py    Build fixture JSON from the 6 source CSVs
data/databasesample_orders.json  Generated fixture (committed, CC0)
data/databasesample/             Raw source CSVs (git-ignored, re-downloadable)
data/import_olist.py             Legacy Olist importer (kept for reference)
data/olist_sample.json           Legacy Olist 10-sample (kept for reference)
src/app.py                       Streamlit chat interface
src/agent/graph.py               LangGraph policy-routing agent
src/agent/mcp_server.py          Local FastMCP policy and ticket tools
src/config.py                    Settings and LLM provider factory
src/prompts.py                   Extraction prompt and response templates
eval/run_eval.py                 Deterministic evaluation harness
eval/dataset.json                15-case evaluation dataset
docs/                            PRD, TDD, lifecycle, eval spec, demo guide
.streamlit/config.toml           Dual light/dark theme (shadcn-inspired)
```

## Updating the GitHub repository

Stage only the intended files. Never stage `.env`, `data/orders.db`,
`data/databasesample/*.csv`, `.venv`, or evaluation output.

```powershell
git status --short
git add README.md src/ data/seed_db.py data/import_databasesample.py \
        data/databasesample_orders.json pyproject.toml .env.example \
        .streamlit/config.toml LICENSE
git diff --cached --stat
git commit -m "your message"
git push origin main
```
