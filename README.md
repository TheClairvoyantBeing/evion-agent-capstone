# Evion Agent Capstone

## E-Commerce Return & Refund Decision Agent

**Agent Track #4 — E-Commerce Return & Refund Decision Agent**

**Orchestration pattern:** Gatekeeper / policy-routing LangGraph
**Target local model in the design:** Ollama `qwen3:4b` (Q4), with `qwen2.5:3b` as a fallback option.

**GitHub:** [TheClairvoyantBeing/evion-agent-capstone](https://github.com/TheClairvoyantBeing/evion-agent-capstone)

This local-first demo accepts a natural-language return request. Ollama extracts
and validates the order ID and item condition; the app passes those fields to
the public graph API. The graph reads the order from SQLite through the
`mcp-server-sqlite` MCP server, applies deterministic policy checks through the
local FastMCP tools, routes the request to approval or human review, and writes
an audit ticket. LLM extraction does not decide eligibility or control the
final route. The Streamlit UI shows the extracted fields, order record, policy
result, decision, ticket ID, and graph session ID.

## Data source, attribution, and privacy

The database contains two clearly separated groups:

- Fourteen hand-authored USD synthetic fixtures in `data/seed_db.py`, including
  the orders used by the deterministic evaluation cases.
- Ten small, sanitized examples derived from the [Olist Brazilian E-Commerce
  Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce),
  stored as `data/olist_sample.json`. They use generated `OLIST-####` order
  aliases and generated demo customer aliases; source order/customer IDs and
  location fields are not retained.

The Olist dataset describes marketplace transactions from 2016–2018 and is
licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
The sample preserves payment totals in **BRL** and identifies its currency in
the database, policy response, and audit ticket. It does not convert BRL to
USD. For this demonstration only, the same numeric 200-unit review threshold
is applied in each order's native currency; this is a toy policy, not a claim
that the two thresholds are economically equivalent.

Category labels are conservatively mapped to the application's four supported
categories. Delivered dates are shifted uniformly so the latest source delivery
aligns with the project reference date; relative delivery-date gaps are
preserved, and original purchase/delivery dates are retained in the curated
JSON for context. Product names and customer return counts are generated demo
values (the Olist data does not provide return-condition/decision labels or
90-day return counts). The project does not claim Olist records are return
examples or labeled policy outcomes.

The data is not from AWS. The local SQLite database, evaluation output,
virtual environment, secrets, raw dataset archives, and any `/ignore/`
contents are excluded from Git. `.env.example` contains placeholders only.
See [`data/OLIST_ATTRIBUTION.md`](data/OLIST_ATTRIBUTION.md) for attribution and
the full list of transformations.

## Requirements and implementation note

- Python **3.11 or newer** and [uv](https://docs.astral.sh/uv/).
- SQLite is included with Python; the separate read-only SQLite MCP process is
  launched with `uvx` and MCP SDK 1.26.0. Pinning the SDK keeps the upstream
  server's current resource API compatible.
- Install and run [Ollama](https://ollama.com/) locally. Extraction uses
  `OLLAMA_MODEL` and `OLLAMA_BASE_URL` from `.env` (default endpoint:
  `http://localhost:11434`) and validates the model's structured response
  before calling the graph.
- The target hardware ceiling is an Intel i7-12650H, 16 GB RAM, and an RTX 3050
  Ti with 4 GB VRAM. `qwen3:4b` at an 8192-token context may be tight on this
  GPU; close other GPU/memory-heavy applications and monitor `ollama ps` and
  `nvidia-smi`. Set the Ollama server's context length to 8192 if it fits your
  setup (for example, set `OLLAMA_CONTEXT_LENGTH=8192` in the environment
  before starting `ollama serve`). Context length is configured by the Ollama
  server; the extraction request currently sends temperature 0 and relies on
  that server setting. `OLLAMA_NUM_CTX` in `.env.example` is not currently
  forwarded by the public extraction API. If the 4B model is too large or
  slow, use `OLLAMA_MODEL=qwen2.5:3b` in `.env` as the fallback.
  `OLLAMA_KEEP_ALIVE=2m` can also be set in the Ollama server environment to
  reduce idle memory use.
- Langfuse is optional. Without its credentials, the app runs without tracing.

## Setup and run

Run these commands from this project directory.

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then
   create the environment and install the project:

   ```powershell
   uv sync
   ```

2. Pull the primary model, or use the smaller fallback:

   ```powershell
   ollama pull qwen3:4b
   # If the 4B model is too large for your hardware:
   ollama pull qwen2.5:3b
   ```

   Ensure Ollama is running. If it uses a non-default host or port, configure
   `OLLAMA_BASE_URL` in the project `.env` in the next step.

3. Copy `.env.example` to `.env`. The example contains no credentials. Set
   `OLLAMA_MODEL=qwen2.5:3b` if using the fallback; otherwise keep
   `qwen3:4b`. Set `OLLAMA_BASE_URL` to the Ollama API base URL if it is not
   `http://localhost:11434`, and add any optional Langfuse keys.

   **Windows (PowerShell):**
   ```powershell
   Copy-Item .env.example .env
   ```
   **macOS / Linux:**
   ```bash
   cp .env.example .env
   ```

4. Seed or reset the local sample database:

   ```powershell
   uv run python data/seed_db.py
   ```

   This seeds 14 synthetic USD orders and 10 sanitized Olist-derived BRL
   examples; `ORD-9999` is intentionally absent. Reseeding clears existing
   refund tickets. The database is generated at `data/orders.db` and is
   excluded from Git.

The checked-in sanitized JSON is sufficient for normal use; downloading the
original dataset is optional. To regenerate it, download the dataset ZIP from
the [official Kaggle dataset page](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
and run:

```powershell
uv run python data/import_olist.py "C:\path\to\brazilian-ecommerce.zip"
uv run python data/seed_db.py
```

The importer needs the original dataset ZIP, which Kaggle may require an
account to download. It writes only the small curated sample to
`data/olist_sample.json`; it does not copy raw source IDs or location fields.
Keep the downloaded ZIP outside the repository.

5. Start the interface:

   ```powershell
   uv run streamlit run src/app.py
   ```

   Describe the order and condition in one request, for example: “I want to
   return order ORD-1004. The wrong item was delivered and it is unopened.”
   The app shows validated extraction before it submits the order ID and item
   condition to the graph. If Ollama is unreachable or cannot extract valid
   fields, the app reports the error and does not submit a decision. `uvx`
   downloads/launches `mcp-server-sqlite` on its first use, so the first review
   may take longer and requires network access. The local FastMCP policy server
   is launched by the graph using the active Python environment.

## Langfuse (optional)

Create a Langfuse Cloud project at <https://cloud.langfuse.com> and place its
public and secret keys in the ignored `.env` file:

```env
LANGFUSE_PUBLIC_KEY=pk-lf-your-project-key
LANGFUSE_SECRET_KEY=sk-lf-your-project-secret
LANGFUSE_BASE_URL=https://cloud.langfuse.com
```

The graph attaches a callback when both keys are present. The UI shows the
Langfuse dashboard link and session ID to search for. Never commit `.env` or
paste real credentials into `.env.example`.

## Evaluation

Seed the database first; the evaluation harness resets it for reproducible
cases and writes decisions/tickets while it runs:

```powershell
uv run --env-file .env python eval/run_eval.py
```

If `.env` has not been created, omit `--env-file .env`. To require Langfuse and
score traces when credentials are configured:

```powershell
uv run --env-file .env python eval/run_eval.py --langfuse
```

To save a local JSON report (ignored by Git):

```powershell
uv run --env-file .env python eval/run_eval.py --json-output eval/results.json
```

The 15-case dataset and scoring details are in `eval/dataset.json` and
`docs/EVAL_SPEC.md`. A verified live evaluation and its failure-to-fix notes
are recorded in `eval/failure_case.md`; the generated per-case report
`eval/results.json` is local and Git-ignored.

### Testing & Evaluation Results

Run these before submission and paste the actual output counts into the table:

```powershell
uv run pytest -q
uv run --env-file .env python eval/run_eval.py
```

| Suite | Cases | Passed | Failed | Notes |
| :--- | :---: | :---: | :---: | :--- |
| `pytest` unit tests | — | — | — | _run `uv run pytest -q` and fill in_ |
| `eval/run_eval.py` harness | 15 | — | — | _run eval and fill in_ |

## Demo Preview

![Return & Refund Gatekeeper UI](docs/screenshots/streamlit_decision.png)

> Record a 60–90 second walkthrough on Google Drive (**Anyone with the link can view**) and paste the URL here before submitting. If you have a video link, replace the screenshot line above with:
> `🎬 [Watch the demo](https://drive.google.com/your-link-here)`

## Demo submission

Follow `docs/DEMO_SCRIPT.md` for the 10-minute walkthrough, including the
approved boundary case (`ORD-1004`), escalation case (`ORD-1006` or `ORD-1014`),
natural-language extraction, evaluation, Langfuse, and the failure-to-fix
discussion. Record the demo, upload it to Google Drive with **Anyone with the
link can view** access enabled, and paste the resulting link under **Demo Preview**
above.

## Project layout

```text
data/seed_db.py                 Seed/reset local SQLite orders and tickets
data/import_olist.py            Regenerate the sanitized Olist sample from ZIP
data/olist_sample.json          Checked-in curated public-data examples
data/OLIST_ATTRIBUTION.md       Source license and transformation notes
src/app.py                      Streamlit request interface
src/agent/graph.py              Public graph API and routing
src/agent/mcp_server.py         Local policy and ticket tools
eval/run_eval.py                Deterministic evaluation harness
docs/                            PRD, technical design, lifecycle, demo guide
```

## Updating the GitHub repository

After reviewing the generated changes, stage only the intended project files.
Do not stage `.env`, `data/orders.db`, raw downloads, `.venv`, evaluation output,
or `/ignore/`.

```powershell
git status --short
git add README.md data/seed_db.py data/import_olist.py data/olist_sample.json data/OLIST_ATTRIBUTION.md data/sample_queries.json src/agent/graph.py src/agent/mcp_server.py src/prompts.py src/config.py eval/run_eval.py tests/test_policy_persistence.py pyproject.toml .env.example LICENSE
git diff --cached --check
git diff --cached --stat
git commit -m "Add sanitized Olist sample data"
git push origin main
```

If the current branch is not `main`, push its current name with
`git push -u origin <branch>`. Inspect `git diff --cached` before committing
to verify that no local database, credentials, raw dataset, or unrelated files
are staged.

