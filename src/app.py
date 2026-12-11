"""Streamlit interface for the e-commerce return decision graph."""

from __future__ import annotations

import sys
from pathlib import Path
from uuid import uuid4

import streamlit as st
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")

from src.agent.graph import (
    DecisionAuditError,
    ExtractionValidationError,
    OllamaRequestError,
    RequestExtractionError,
    extract_return_request,
    invoke_return_request,
)
from src.config import get_settings


def main() -> None:
    """Render the return request form and its auditable graph result."""
    st.set_page_config(
        page_title="E-Commerce Return Gatekeeper",
        page_icon="📦",
        layout="wide",
    )
    st.title("📦 E-Commerce Return Gatekeeper")
    st.caption(
        "Submit a return request for deterministic policy review. "
        "Eligible requests are approved; all other cases are escalated."
    )

    try:
        settings = get_settings()
    except (OSError, ValueError) as error:
        st.error(f"Could not load application settings: {error}")
        st.info("Check the values in `.env` against `.env.example`.")
        return

    with st.sidebar:
        st.subheader("Runtime")
        st.write(f"**Reference date:** {settings.reference_date}")
        st.write(f"**Orders database:** `{settings.sqlite_db_path}`")
        st.write(f"**Ollama model:** `{settings.ollama_model}`")
        st.write(f"**Ollama endpoint:** `{settings.ollama_base_url}`")
        st.caption("Ollama extracts request fields; policy routing remains deterministic.")
        if settings.langfuse_public_key and settings.langfuse_secret_key:
            st.markdown(f"[Open Langfuse]({settings.langfuse_host})")
        else:
            st.caption("Langfuse tracing is disabled (optional credentials absent).")

    with st.form("return_request"):
        request_text = st.text_area(
            "Describe the return request",
            placeholder=(
                "I want to return order ORD-1004. The wrong item was delivered "
                "and it is unopened."
            ),
            height=130,
        ).strip()
        submitted = st.form_submit_button("Check return request", type="primary")

    if not submitted:
        st.info("Describe the order and item condition to start a review.")
        return
    if not request_text:
        st.error("Enter a natural-language return request before submitting.")
        return

    session_id = str(uuid4())
    try:
        with st.spinner(f"Extracting request details with {settings.ollama_model}…"):
            extracted = extract_return_request(request_text, session_id=session_id)

        order_id = extracted["order_id"]
        item_condition = extracted["item_condition"]
        st.success("Request details extracted and validated.")
        st.write(f"**Extracted order ID:** `{order_id}`")
        st.write(f"**Extracted item condition:** `{item_condition}`")

        with st.spinner("Looking up the order and checking return policy…"):
            result = invoke_return_request(
                order_id,
                item_condition,
                reason=request_text,
                session_id=session_id,
            )
    except OllamaRequestError as error:
        st.error(f"Could not reach Ollama or complete extraction: {error}")
        st.info(
            "Confirm Ollama is running, the model is pulled, and "
            "`OLLAMA_BASE_URL` points to its API endpoint (default "
            "`http://localhost:11434`). No decision was submitted."
        )
        return
    except ExtractionValidationError as error:
        st.error(f"The request could not be extracted safely: {error}")
        st.info(
            "Include a recognizable order ID (for example `ORD-1004`) and "
            "one supported condition: unopened, defective, wrong item, "
            "damaged in transit, opened/used, or missing parts. No decision "
            "was submitted."
        )
        return
    except RequestExtractionError as error:
        st.error(f"Request extraction failed: {error}")
        st.info("Review the request text and Ollama configuration, then retry.")
        return
    except (ImportError, ModuleNotFoundError) as error:
        st.error(f"A required package or graph module is unavailable: {error}")
        st.info(
            "From the project directory, run `uv sync`, pull the configured "
            "Ollama model, then seed the database with "
            "`uv run python data/seed_db.py`."
        )
        return
    except DecisionAuditError as error:
        st.error(f"The return decision could not be confirmed in the audit log: {error}")
        st.info("Inspect the SQLite/MCP server and database before retrying.")
        return
    except Exception as error:
        st.error(f"The return review could not be completed: {error}")
        st.markdown(
            "Check that Ollama is running and reachable, the orders database is "
            "seeded, `uv` is installed and available as `uvx`, and the local "
            "MCP server can start. Then retry the request."
        )
        return

    record = result.get("order_record")
    policy = result.get("policy_result")
    decision = result.get("decision")
    ticket_id = result.get("ticket_id")

    st.divider()
    if decision == "approved":
        st.success("Decision: APPROVED")
    elif decision == "escalated":
        st.warning("Decision: HUMAN REVIEW")
    else:
        st.error("No final decision was returned by the graph.")

    summary, audit = st.columns(2)
    with summary:
        st.subheader("Order")
        st.write(f"**Order ID:** {result.get('order_id', order_id)}")
        if isinstance(record, dict):
            st.json(record)
        elif isinstance(policy, dict) and policy.get("reason_code") == "ORDER_NOT_FOUND":
            st.info("No matching order was found in the database.")
        else:
            st.warning("The graph could not retrieve a complete order record.")

        st.subheader("Policy")
        if isinstance(policy, dict):
            st.write(
                "**Eligible:** "
                + ("Yes" if policy.get("eligible") is True else "No")
            )
            st.write(f"**Reason code:** `{policy.get('reason_code', 'UNKNOWN')}`")
            st.write(policy.get("policy_notes", "No policy explanation returned."))
            with st.expander("Policy result details"):
                st.json(policy)
        else:
            st.error("The graph returned no policy result.")

    with audit:
        st.subheader("Decision and audit")
        st.write(f"**Decision:** `{decision or 'not returned'}`")
        if ticket_id:
            st.write(f"**Ticket ID:** `{ticket_id}`")
        else:
            st.error(
                "The graph did not return a ticket ID. The decision may not have "
                "been written to the audit database; inspect the server output."
            )
        st.write(f"**Graph steps:** {result.get('step_count', 'unknown')}")
        st.write(f"**Session ID:** `{session_id}`")
        response = result.get("final_response")
        if response:
            st.info(response)
        if settings.langfuse_public_key and settings.langfuse_secret_key:
            st.markdown(
                f"[Open Langfuse dashboard]({settings.langfuse_host}) "
                "and search for this session ID."
            )


if __name__ == "__main__":
    main()
