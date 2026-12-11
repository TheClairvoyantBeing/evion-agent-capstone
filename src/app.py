"""Streamlit interface for the e-commerce return decision graph."""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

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

# ── condition labels shown in the UI ──────────────────────────────────────────
_CONDITION_LABELS: dict[str, str] = {
    "unopened": "Unopened",
    "defective": "Defective",
    "wrong_item": "Wrong item delivered",
    "damaged_in_transit": "Damaged in transit",
    "opened_used": "Opened / used",
    "missing_parts": "Missing parts",
}

# ── reason-code plain-English labels ──────────────────────────────────────────
_REASON_LABELS: dict[str, str] = {
    "ELIGIBLE_STANDARD_RETURN": "Eligible for standard return",
    "ORDER_NOT_FOUND": "Order not found",
    "INVALID_ORDER_STATUS": "Order status invalid",
    "NON_RETURNABLE_CATEGORY": "Category is non-returnable",
    "RETURN_WINDOW_EXPIRED": "Return window has expired",
    "HIGH_VALUE_THRESHOLD_EXCEEDED": "High-value order — needs review",
    "CONDITION_REQUIRES_INSPECTION": "Condition requires inspection",
    "HIGH_RETURN_FREQUENCY_RISK": "High return frequency",
}

# ── provider display label ─────────────────────────────────────────────────────
def _provider_label(settings) -> str:  # type: ignore[return]
    if settings.llm_provider == "gemini":
        return f":material/star: Gemini · `{settings.gemini_model}`"
    return f":material/memory: Ollama · `{settings.ollama_model}`"


def _reason_label(code: str) -> str:
    return _REASON_LABELS.get(code, code)


# ── session-state initialisation ──────────────────────────────────────────────
def _init_state() -> None:
    if "messages" not in st.session_state:
        st.session_state.messages = []  # list[dict]  — chat history
    if "last_result" not in st.session_state:
        st.session_state.last_result = None


# ── render one assistant bubble from stored history ───────────────────────────
def _render_history_message(msg: dict) -> None:
    role = msg["role"]
    with st.chat_message(role, avatar=":material/robot:" if role == "assistant" else None):
        if role == "user":
            st.markdown(msg["content"])
            return

        kind = msg.get("kind", "text")

        if kind == "error":
            st.error(msg["content"], icon=":material/error:")
            if msg.get("hint"):
                st.info(msg["hint"], icon=":material/info:")
            return

        if kind == "result":
            _render_result_bubble(
                msg["content"],
                msg.get("decision"),
                msg.get("record"),
                msg.get("policy"),
                msg.get("ticket_id"),
                msg.get("step_count"),
                msg.get("session_id"),
                from_history=True,
            )
            return

        st.markdown(msg["content"])


# ── render the structured result card inside a chat bubble ────────────────────
def _render_result_bubble(
    final_response: str,
    decision: str | None,
    record: dict | None,
    policy: dict | None,
    ticket_id: str | None,
    step_count: int | None,
    session_id: str | None,
    *,
    from_history: bool = False,
) -> None:
    # ── decision banner ───────────────────────────────────────────────────────
    if decision == "approved":
        st.success(
            final_response or "Return **approved** ✓",
            icon=":material/check_circle:",
        )
    elif decision == "escalated":
        st.warning(
            final_response or "Sent for **human review** ↗",
            icon=":material/pending:",
        )
    else:
        st.error("No decision was returned.", icon=":material/cancel:")

    # ── two-column detail cards ───────────────────────────────────────────────
    left, right = st.columns(2, gap="medium")

    with left:
        with st.container(border=True):
            st.markdown("**:material/package: Order details**")
            if isinstance(record, dict):
                st.markdown(f"**Order ID** · `{record.get('order_id', '—')}`")
                st.markdown(f"**Product** · {record.get('product_name', '—')}")
                st.markdown(f"**Category** · `{record.get('category', '—')}`")
                amount = record.get("order_amount")
                currency = record.get("currency", "USD")
                if amount is not None:
                    st.markdown(f"**Amount** · {currency} {float(amount):.2f}")
                st.markdown(f"**Delivered** · {record.get('delivery_date', '—')}")
                st.markdown(f"**Status** · `{record.get('order_status', '—')}`")
                rc90 = record.get("customer_return_count_90d")
                if rc90 is not None:
                    st.markdown(f"**Returns (90 d)** · {rc90}")
            elif isinstance(policy, dict) and policy.get("reason_code") == "ORDER_NOT_FOUND":
                st.info("No matching order found in the database.", icon=":material/search_off:")
            else:
                st.warning("Order record unavailable.", icon=":material/warning:")

    with right:
        with st.container(border=True):
            st.markdown("**:material/policy: Policy result**")
            if isinstance(policy, dict):
                eligible = policy.get("eligible")
                badge = ":green[✓ Eligible]" if eligible else ":red[✗ Not eligible]"
                st.markdown(badge)
                reason_code = policy.get("reason_code", "UNKNOWN")
                st.markdown(f"**Reason** · {_reason_label(reason_code)}")
                notes = policy.get("policy_notes", "")
                if notes:
                    st.caption(notes)
            else:
                st.error("Policy result unavailable.", icon=":material/cancel:")

        st.markdown("")
        with st.container(border=True):
            st.markdown("**:material/receipt_long: Audit**")
            if ticket_id:
                st.markdown(f"**Ticket** · `{ticket_id}`")
            else:
                st.warning("No ticket ID returned.", icon=":material/warning:")
            if step_count is not None:
                st.markdown(f"**Graph steps** · {step_count}")
            if session_id:
                st.caption(f"Session `{session_id[:16]}…`")


# ── sidebar ───────────────────────────────────────────────────────────────────
def _render_sidebar(settings) -> None:  # type: ignore[return]
    with st.sidebar:
        st.markdown("## :material/settings: Runtime")
        with st.container(border=True):
            st.markdown(f"**LLM** · {_provider_label(settings)}")
            st.markdown(f"**Reference date** · `{settings.reference_date}`")
            st.caption(
                "LLM extracts order ID and condition from free text. "
                "Policy routing is fully deterministic."
            )

        st.markdown("### :material/database: Database")
        with st.container(border=True):
            st.caption(str(settings.sqlite_db_path))
            st.markdown(
                "**14 synthetic USD orders** (`ORD-1001` – `ORD-1014`, "
                "`ORD-9999` absent)\n\n"
                "**10 Olist-derived BRL examples** (`OLIST-0001` – `OLIST-0010`)\n\n"
                "All fixtures are hand-authored or sanitized public data. "
                "No real customer names, emails, or payment data."
            )

        st.markdown("### :material/list_alt: Policy rules")
        with st.expander("Return windows & limits", expanded=False):
            st.markdown(
                "| Category | Window |\n"
                "| :--- | :---: |\n"
                "| Apparel | 30 days |\n"
                "| Home goods | 30 days |\n"
                "| Books | 30 days |\n"
                "| Electronics | 14 days |\n"
                "| Perishable | ✗ no returns |\n"
                "| Final sale | ✗ no returns |\n"
                "| Digital gift card | ✗ no returns |\n"
            )
            st.markdown(
                "**Value cap:** orders above **\$200.00** escalate for review.\n\n"
                "**Return frequency:** ≥ 3 returns in 90 days → escalate.\n\n"
                "**Accepted conditions:** Unopened · Defective · Wrong item · "
                "Damaged in transit."
            )

        if settings.langfuse_public_key and settings.langfuse_secret_key:
            st.markdown("### :material/analytics: Tracing")
            st.link_button(
                "Open Langfuse dashboard",
                settings.langfuse_host,
                icon=":material/open_in_new:",
            )
        else:
            st.caption(":material/analytics: Langfuse tracing disabled (no credentials).")

        if st.button(
            "Clear conversation",
            icon=":material/delete_sweep:",
            type="tertiary",
            key="clear_btn",
        ):
            st.session_state.messages = []
            st.session_state.last_result = None
            st.rerun()


# ── example suggestion chips ──────────────────────────────────────────────────
_SUGGESTIONS = {
    ":blue[:material/assignment_return:] Wrong item, still sealed": (
        "I want to return order ORD-1004. The wrong item was delivered and it is still unopened."
    ),
    ":orange[:material/warning:] Escalation test": (
        "I need to return order ORD-1006. It arrived damaged in transit."
    ),
    ":red[:material/block:] Non-returnable": (
        "Return request for ORD-1007. It's a perishable item — the fruit box arrived bruised."
    ),
    ":violet[:material/person_alert:] High return frequency": (
        "Please process a return for ORD-1014. The wool sweater is defective."
    ),
}


# ── main ──────────────────────────────────────────────────────────────────────
def main() -> None:
    st.set_page_config(
        page_title="Return Gatekeeper",
        page_icon=":material/assignment_return:",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    _init_state()

    try:
        settings = get_settings()
    except (OSError, ValueError) as error:
        st.error(f"Could not load settings: {error}", icon=":material/error:")
        st.info("Check `.env` against `.env.example`.", icon=":material/info:")
        return

    _render_sidebar(settings)

    # ── page header ───────────────────────────────────────────────────────────
    st.markdown("# :material/assignment_return: Return Gatekeeper")
    st.caption(
        "Describe your return request in plain language. "
        "The agent extracts order details, checks policy deterministically, "
        "and renders a decision — just like talking to a support agent."
    )
    st.divider()

    # ── replay chat history ───────────────────────────────────────────────────
    for msg in st.session_state.messages:
        _render_history_message(msg)

    # ── suggestion chips (shown only when chat is empty) ─────────────────────
    prompt: str | None = None
    if not st.session_state.messages:
        chip_slot = st.empty()
        with chip_slot.container():
            st.markdown("**Try one of these examples or type your own:**")
            selected = st.pills(
                "Suggestions",
                list(_SUGGESTIONS.keys()),
                label_visibility="collapsed",
                key="suggestion_chips",
            )
            if selected:
                prompt = _SUGGESTIONS[selected]
        if prompt:
            chip_slot.empty()

    # ── chat input ────────────────────────────────────────────────────────────
    typed = st.chat_input(
        "Describe your return — e.g. "I want to return ORD-1004, wrong item delivered"",
        key="chat_input",
    )
    if typed:
        prompt = typed.strip()

    if not prompt:
        return

    # ── show user bubble ──────────────────────────────────────────────────────
    user_msg_id = uuid.uuid4().hex
    st.session_state.messages.append(
        {"id": user_msg_id, "role": "user", "content": prompt}
    )
    with st.chat_message("user"):
        st.markdown(prompt)

    # ── agent processing inside assistant bubble ──────────────────────────────
    session_id = str(uuid.uuid4())
    assistant_msg_id = uuid.uuid4().hex

    with st.chat_message("assistant", avatar=":material/robot:"):
        try:
            # Step 1 — extraction ─────────────────────────────────────────────
            with st.status(":shimmer[Reading your request…]", type="compact") as thinking:
                with st.status(":material/manage_search: Extracting order details", type="step"):
                    extracted = extract_return_request(prompt, session_id=session_id)
                    order_id = extracted["order_id"]
                    item_condition = extracted["item_condition"]
                    st.markdown(
                        f"**Order ID** · `{order_id}`  \n"
                        f"**Condition** · {_condition_label(item_condition)}"
                    )

                # Step 2 — graph ──────────────────────────────────────────────
                with st.status(":material/policy: Checking return policy", type="step"):
                    result = invoke_return_request(
                        order_id,
                        item_condition,
                        reason=prompt,
                        session_id=session_id,
                    )
                    decision = result.get("decision")
                    record = result.get("order_record")
                    policy = result.get("policy_result")
                    st.markdown(
                        f"Decision · **{decision or 'unknown'}**  \n"
                        f"Reason · {_reason_label((policy or {}).get('reason_code', ''))}"
                    )

                with st.status(":material/receipt_long: Writing audit ticket", type="step"):
                    ticket_id = result.get("ticket_id")
                    if ticket_id:
                        st.markdown(f"Ticket `{ticket_id}` logged.")
                    else:
                        st.markdown("No ticket ID returned.")

                thinking.update(label="Done — policy checked", state="complete")

            # ── result card ───────────────────────────────────────────────────
            final_response = result.get("final_response", "")
            step_count = result.get("step_count")
            _render_result_bubble(
                final_response, decision, record, policy,
                ticket_id, step_count, session_id,
            )

            # persist to history
            st.session_state.messages.append({
                "id": assistant_msg_id,
                "role": "assistant",
                "kind": "result",
                "content": final_response,
                "decision": decision,
                "record": record,
                "policy": policy,
                "ticket_id": ticket_id,
                "step_count": step_count,
                "session_id": session_id,
            })

        # ── error handling ────────────────────────────────────────────────────
        except OllamaRequestError as error:
            _emit_error(
                assistant_msg_id,
                f"Could not reach the LLM or complete extraction: {error}",
                hint=(
                    "Make sure Ollama is running and the model is pulled, "
                    "or set `LLM_PROVIDER=gemini` with a valid `GOOGLE_API_KEY` in `.env`."
                ),
            )
        except ExtractionValidationError as error:
            _emit_error(
                assistant_msg_id,
                f"Could not extract a valid request: {error}",
                hint=(
                    "Include a recognizable order ID (e.g. `ORD-1004`) and one of: "
                    "unopened · defective · wrong item · damaged in transit · "
                    "opened/used · missing parts."
                ),
            )
        except RequestExtractionError as error:
            _emit_error(
                assistant_msg_id,
                f"Extraction failed: {error}",
                hint="Review the request text and LLM configuration, then retry.",
            )
        except DecisionAuditError as error:
            _emit_error(
                assistant_msg_id,
                f"Decision could not be confirmed in the audit log: {error}",
                hint="Inspect the SQLite database and MCP server output.",
            )
        except (ImportError, ModuleNotFoundError) as error:
            _emit_error(
                assistant_msg_id,
                f"A required package is unavailable: {error}",
                hint="Run `uv sync` from the project directory, then retry.",
            )
        except Exception as error:
            _emit_error(
                assistant_msg_id,
                f"Review could not be completed: {error}",
                hint=(
                    "Check that the orders database is seeded "
                    "(`uv run python data/seed_db.py`), the LLM is reachable, "
                    "and `uvx` is available."
                ),
            )


def _condition_label(code: str) -> str:
    return _CONDITION_LABELS.get(code, code)


def _emit_error(msg_id: str, text: str, hint: str = "") -> None:
    st.error(text, icon=":material/error:")
    if hint:
        st.info(hint, icon=":material/lightbulb:")
    st.session_state.messages.append({
        "id": msg_id,
        "role": "assistant",
        "kind": "error",
        "content": text,
        "hint": hint,
    })


if __name__ == "__main__":
    main()
