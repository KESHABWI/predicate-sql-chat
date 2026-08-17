"""
PredicateLogicSQL — Streamlit Chat UI
A ChatGPT-class banking assistant powered by a predicate logic SQL pipeline.
"""

import uuid
import streamlit as st
from pathlib import Path

from streamlit_app.api_client import APIClient, APIConnectionError, APIResponseError

# ── Page Config ────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="PredicateLogicSQL · Banking Assistant",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS Injection ──────────────────────────────────────────────────────────
css_path = Path(__file__).parent / "streamlit_app" / "styles" / "theme.css"
if css_path.exists():
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# Inline critical overrides
st.markdown(
    """
<style>
/* Hard-override Streamlit defaults */
[data-testid="stAppViewContainer"] {
    background: linear-gradient(135deg, #0d0d0d 0%, #111827 100%) !important;
    min-height: 100vh;
}
[data-testid="stSidebar"] {
    background: rgba(15,15,20,0.95) !important;
    border-right: 1px solid rgba(255,255,255,0.06) !important;
    backdrop-filter: blur(20px);
}
[data-testid="stSidebar"] * { color: #e2e8f0 !important; }

/* Chat message containers */
.msg-wrapper { display: flex; gap: 12px; margin-bottom: 20px; align-items: flex-start; }
.msg-wrapper.user { flex-direction: row-reverse; }
.avatar {
    width: 36px; height: 36px; border-radius: 50%; display: flex;
    align-items: center; justify-content: center; font-size: 18px;
    flex-shrink: 0; margin-top: 4px;
}
.avatar.bot { background: linear-gradient(135deg, #3b82f6, #8b5cf6); }
.avatar.user { background: linear-gradient(135deg, #10b981, #059669); }
.bubble {
    max-width: 72%; padding: 14px 18px; border-radius: 18px;
    font-size: 15px; line-height: 1.6; position: relative;
}
.bubble.bot {
    background: rgba(30,35,50,0.9); border: 1px solid rgba(255,255,255,0.08);
    color: #e2e8f0; border-top-left-radius: 4px;
    box-shadow: 0 2px 15px rgba(0,0,0,0.3);
}
.bubble.user {
    background: linear-gradient(135deg, #3b82f6, #2563eb);
    color: #ffffff; border-top-right-radius: 4px;
    box-shadow: 0 2px 15px rgba(59,130,246,0.3);
}
.bubble.thinking {
    background: rgba(30,35,50,0.7); border: 1px dashed rgba(255,255,255,0.1);
    color: #64748b;
}
.meta-tag {
    display: inline-block; padding: 3px 10px; border-radius: 12px;
    font-size: 12px; font-weight: 500; margin: 4px 3px 0 0;
}
.meta-tag.predicate { background: rgba(59,130,246,0.15); color: #93c5fd; border: 1px solid rgba(59,130,246,0.2); }
.meta-tag.rows { background: rgba(16,185,129,0.15); color: #6ee7b7; border: 1px solid rgba(16,185,129,0.2); }
.meta-tag.no-data { background: rgba(245,158,11,0.15); color: #fcd34d; border: 1px solid rgba(245,158,11,0.2); }
.stTextInput > label { color: #94a3b8 !important; }
.stTextInput > div > div > input {
    background: rgba(20,25,40,0.9) !important;
    color: #e2e8f0 !important;
    border: 1px solid rgba(255,255,255,0.1) !important;
    border-radius: 12px !important;
    padding: 12px 16px !important;
}
.stTextInput > div > div > input:focus {
    border-color: #3b82f6 !important;
    box-shadow: 0 0 0 3px rgba(59,130,246,0.15) !important;
}
.stButton > button {
    border-radius: 10px !important;
    font-weight: 500 !important;
    transition: all 0.2s ease !important;
}
div[data-testid="stSidebarNav"] { display: none; }
</style>
""",
    unsafe_allow_html=True,
)


# ── API Client ─────────────────────────────────────────────────────────────
@st.cache_resource
def get_client() -> APIClient:
    return APIClient()


client = get_client()

# ── Session State Init ─────────────────────────────────────────────────────
if "active_session_id" not in st.session_state:
    st.session_state.active_session_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []  # list of {role, content, meta}
if "sessions" not in st.session_state:
    st.session_state.sessions = []
if "schema" not in st.session_state:
    st.session_state.schema = None


# ── Helpers ────────────────────────────────────────────────────────────────


def load_sessions():
    try:
        st.session_state.sessions = client.list_sessions()
    except APIConnectionError, APIResponseError:
        st.session_state.sessions = []


def load_messages(session_id: str):
    try:
        msgs = client.get_messages(session_id)
        st.session_state.messages = [
            {"role": m["role"], "content": m["content"], "meta": None} for m in msgs
        ]
    except APIConnectionError, APIResponseError:
        st.session_state.messages = []


def start_new_chat():
    new_id = str(uuid.uuid4())
    st.session_state.active_session_id = new_id
    st.session_state.messages = []


def switch_session(session_id: str):
    st.session_state.active_session_id = session_id
    load_messages(session_id)


def delete_session(session_id: str):
    try:
        client.delete_session(session_id)
        if st.session_state.active_session_id == session_id:
            st.session_state.active_session_id = None
            st.session_state.messages = []
        load_sessions()
        st.rerun()
    except (APIConnectionError, APIResponseError) as e:
        st.error(f"Failed to delete session: {e}")


def _bubble_html(
    role: str, content: str, meta: dict | None = None, streaming: bool = False
) -> str:
    """Build the HTML string for a chat message bubble."""
    import html as html_lib

    safe_content = html_lib.escape(content).replace("\n", "<br>")

    if role == "user":
        return (
            '<div class="msg-wrapper user">'
            '<div class="avatar user">👤</div>'
            f'<div class="bubble user">{safe_content}</div>'
            "</div>"
        )
    else:
        meta_html = ""
        if meta:
            if meta.get("predicate"):
                pred = meta["predicate"]
                # PredicateExpression fields: table, conditions[{field, operator, value}]
                table = html_lib.escape(str(pred.get("table", "")))
                conditions = pred.get("conditions", [])
                if conditions:
                    first = conditions[0]
                    field = html_lib.escape(str(first.get("field", "")))
                    op = html_lib.escape(str(first.get("operator", "")))
                    # Show "table · field op" e.g. "customers · balance gt"
                    label = f"{table} · {field} {op}" if field else table
                else:
                    label = table
                # Add condition count badge if multiple conditions
                badge = f" +{len(conditions) - 1}" if len(conditions) > 1 else ""
                meta_html += (
                    f'<span class="meta-tag predicate">🔍 {label}{badge}</span>'
                )
            if meta.get("query_result") is not None:
                rows = meta["query_result"].get("row_count", 0)
                if rows > 0:
                    meta_html += f'<span class="meta-tag rows">📊 {rows} row{"s" if rows != 1 else ""}</span>'
                else:
                    meta_html += '<span class="meta-tag no-data">⚠ No data found</span>'

        cursor = '<span style="opacity:0.5">▌</span>' if streaming else ""
        meta_section = (
            f'<div style="margin-top:8px">{meta_html}</div>' if meta_html else ""
        )
        return (
            '<div class="msg-wrapper bot">'
            '<div class="avatar bot">🏦</div>'
            f'<div class="bubble bot">{safe_content}{cursor}{meta_section}</div>'
            "</div>"
        )


def render_message(role: str, content: str, meta: dict | None = None):
    """Render a single chat message bubble using st.html() to avoid markdown parser interference."""
    st.html(_bubble_html(role, content, meta))


# ── Sidebar ────────────────────────────────────────────────────────────────
with st.sidebar:
    # Header
    st.markdown(
        """
    <div style="padding: 16px 0 24px; border-bottom: 1px solid rgba(255,255,255,0.08); margin-bottom: 20px;">
        <div style="font-size: 22px; font-weight: 700; letter-spacing: -0.5px; color: #f1f5f9;">
            🏦 PredicateSQL
        </div>
        <div style="font-size: 12px; color: #64748b; margin-top: 4px;">
            NL → Predicate Logic → SQL
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    # Backend health indicator
    is_healthy = client.check_health()
    status_color = "#22c55e" if is_healthy else "#ef4444"
    status_text = "Backend Online" if is_healthy else "Backend Offline"
    st.markdown(
        f"""
    <div style="display:flex;align-items:center;gap:8px;padding:8px 12px;background:rgba(255,255,255,0.04);
                border-radius:8px;margin-bottom:16px;border:1px solid rgba(255,255,255,0.06);">
        <div style="width:8px;height:8px;border-radius:50%;background:{status_color};
                    box-shadow:0 0 8px {status_color};flex-shrink:0;"></div>
        <span style="font-size:13px;color:#94a3b8;">{status_text}</span>
    </div>
    """,
        unsafe_allow_html=True,
    )

    # New Chat button
    if st.button("✨  New Chat", use_container_width=True, type="primary"):
        start_new_chat()
        st.rerun()

    st.markdown('<div style="height:8px"></div>', unsafe_allow_html=True)

    # Load sessions
    if not st.session_state.sessions:
        load_sessions()

    # Past sessions list
    if st.session_state.sessions:
        st.markdown(
            '<div style="font-size:11px;font-weight:600;color:#64748b;letter-spacing:1px;text-transform:uppercase;margin-bottom:8px;">Recent Chats</div>',
            unsafe_allow_html=True,
        )
        for sess in st.session_state.sessions[:20]:
            sid = sess["session_id"]
            title = sess.get("title", "Untitled")[:32]
            is_active = sid == st.session_state.active_session_id

            col1, col2 = st.columns([5, 1])
            with col1:
                btn_style = "primary" if is_active else "secondary"
                if st.button(
                    f"{'▶ ' if is_active else ''}{title}",
                    key=f"sess_{sid}",
                    use_container_width=True,
                    type=btn_style,
                ):
                    switch_session(sid)
                    st.rerun()
            with col2:
                if st.button("🗑", key=f"del_{sid}", help="Delete session"):
                    delete_session(sid)

    st.markdown('<div style="height: 16px;"></div>', unsafe_allow_html=True)

    # Schema Explorer
    with st.expander("🗄 Schema Explorer", expanded=False):
        if st.button("Refresh Schema", use_container_width=True):
            st.session_state.schema = None

        if st.session_state.schema is None and is_healthy:
            try:
                st.session_state.schema = client.get_schema()
            except Exception:
                pass

        if st.session_state.schema:
            import html as html_lib

            for tbl in st.session_state.schema.get("tables", []):
                # Build columns HTML
                cols_html = ""
                for col in tbl.get("columns", []):
                    flags = []
                    if col.get("is_primary_key"):
                        flags.append("PK")
                    if col.get("is_sensitive"):
                        flags.append("🔒")
                    flag_str = (
                        f" <small style='color:#f59e0b'>{' '.join(flags)}</small>"
                        if flags
                        else ""
                    )
                    col_name = html_lib.escape(col.get("column_name", ""))
                    data_type = html_lib.escape(col.get("data_type", ""))
                    cols_html += (
                        f'<div style="font-size:12px;color:#94a3b8;padding:2px 0 2px 8px;">'
                        f'· {col_name} <span style="color:#64748b">({data_type})</span>{flag_str}</div>'
                    )

                tbl_name = html_lib.escape(tbl.get("table_name", ""))
                row_count = tbl.get("row_count", 0)
                card_html = (
                    '<div style="padding:8px;background:rgba(255,255,255,0.04);border-radius:8px;'
                    'margin-bottom:8px;border:1px solid rgba(255,255,255,0.06);">'
                    f'<div style="font-weight:600;font-size:13px;color:#e2e8f0;">📋 {tbl_name}</div>'
                    f'<div style="font-size:11px;color:#64748b;margin-bottom:6px;">{row_count} records</div>'
                    f"{cols_html}"
                    "</div>"
                )
                st.html(card_html)
        elif not is_healthy:
            st.caption("Start the API server to view schema.")

    # Knowledge Graph Explorer
    with st.expander("🕸️ Knowledge Graph", expanded=False):
        st.markdown("<small style='color:#94a3b8;'>EAV Entity-Relationship Graph</small>", unsafe_allow_html=True)
        nodes = ["customers 👤", "accounts 💳", "loans 💰", "branches 🏦"]
        edges = [
            "customers ──(owns)──> accounts",
            "accounts ──(has)──> loans",
            "customers ──(belongs_to)──> branches",
        ]
        for n in nodes:
            st.markdown(f"<div style='font-size:12px;color:#e2e8f0;padding:2px 0;'>🔹 {n}</div>", unsafe_allow_html=True)
        st.markdown("<div style='margin-top:8px;font-size:11px;font-weight:600;color:#64748b;'>Relationships:</div>", unsafe_allow_html=True)
        for e in edges:
            st.markdown(f"<div style='font-size:11px;color:#94a3b8;padding:1px 0 1px 6px;'>🔗 {e}</div>", unsafe_allow_html=True)


# ── Main Chat Area ─────────────────────────────────────────────────────────

# Title bar
col_title, col_info = st.columns([3, 1])
with col_title:
    st.markdown(
        """
    <div style="padding: 8px 0 20px;">
        <h1 style="margin:0;font-size:28px;font-weight:700;letter-spacing:-0.5px;
                   background:linear-gradient(135deg,#60a5fa,#a78bfa);
                   -webkit-background-clip:text;-webkit-text-fill-color:transparent;">
            Banking Assistant
        </h1>
        <p style="margin:4px 0 0;color:#64748b;font-size:14px;">
            Ask questions about customers, accounts & loans in plain English.
        </p>
    </div>
    """,
        unsafe_allow_html=True,
    )

if not is_healthy:
    st.warning(
        "⚠ **Backend not reachable.** Start the API with: `uv run uvicorn app.main:app --reload`"
    )

# Example questions
if not st.session_state.messages:
    st.markdown(
        """
    <div style="text-align:center;padding:40px 0 20px;color:#64748b;">
        <div style="font-size:48px;margin-bottom:12px;">🏦</div>
        <div style="font-size:18px;font-weight:600;color:#94a3b8;margin-bottom:8px;">
            What would you like to know?
        </div>
        <div style="font-size:14px;">Try one of these questions to get started:</div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    example_questions = [
        "Show me all customers from Nepal",
        "Which accounts have a balance above 50000?",
        "List loans with an interest rate greater than 10%",
        "How many customers do we have?",
        "Show all savings accounts",
        "Which customers have overdue loans?",
    ]

    cols = st.columns(3)
    for i, q in enumerate(example_questions):
        with cols[i % 3]:
            if st.button(q, key=f"example_{i}", use_container_width=True):
                if st.session_state.active_session_id is None:
                    start_new_chat()
                st.session_state._pending_question = q
                st.rerun()

# Message history display
chat_container = st.container()
with chat_container:
    for msg in st.session_state.messages:
        render_message(msg["role"], msg["content"], msg.get("meta"))

# ── Input Area ─────────────────────────────────────────────────────────────
st.markdown('<div style="height:8px"></div>', unsafe_allow_html=True)

with st.form("chat_form", clear_on_submit=True):
    col_input, col_send = st.columns([8, 1])
    with col_input:
        question = st.text_input(
            "message",
            label_visibility="collapsed",
            placeholder="Ask anything about your banking data…",
            key="chat_input",
        )
    with col_send:
        submitted = st.form_submit_button(
            "Send →", use_container_width=True, type="primary"
        )

# Handle example question click
if hasattr(st.session_state, "_pending_question"):
    question = st.session_state._pending_question
    del st.session_state._pending_question
    submitted = True

# ── Send Message ───────────────────────────────────────────────────────────
if submitted and question and question.strip():
    if not is_healthy:
        st.error("Backend is offline. Please start the API server first.")
        st.stop()

    # Ensure a session exists
    if st.session_state.active_session_id is None:
        start_new_chat()
    session_id = st.session_state.active_session_id

    # Append user message
    st.session_state.messages.append(
        {"role": "user", "content": question, "meta": None}
    )
    render_message("user", question)

    # Stream bot response
    with chat_container:
        # Thinking placeholder — use st.html via empty() to avoid markdown parsing
        thinking_placeholder = st.empty()
        thinking_placeholder.html(
            '<div class="msg-wrapper bot">'
            '<div class="avatar bot">🏦</div>'
            '<div class="bubble thinking">'
            "<span>Analyzing your question</span>"
            '<span style="animation:blink 1s step-end infinite">...</span>'
            "</div></div>"
            "<style>@keyframes blink{0%,100%{opacity:1}50%{opacity:0}}</style>"
        )

        response_text = ""
        meta_info = None

        try:
            stream = client.stream_chat(session_id=session_id, question=question)
            response_placeholder = st.empty()

            for chunk in stream:
                chunk_type = chunk.get("type")

                if chunk_type == "metadata":
                    meta_info = {
                        "predicate": chunk.get("predicate"),
                        "query_result": chunk.get("query_result"),
                    }

                elif chunk_type == "token":
                    thinking_placeholder.empty()
                    response_text += chunk.get("token", "")
                    # Stream update — use _bubble_html with streaming=True for cursor
                    response_placeholder.html(
                        _bubble_html("assistant", response_text, streaming=True)
                    )

                elif chunk_type == "error":
                    thinking_placeholder.empty()
                    response_text = f"⚠ Error: {chunk.get('error', 'Unknown error')}"
                    break

            # Final render without cursor
            thinking_placeholder.empty()
            if response_text:
                response_placeholder.html(
                    _bubble_html("assistant", response_text, meta_info)
                )

        except APIConnectionError as e:
            thinking_placeholder.empty()
            response_text = f"❌ Connection error: {e}"
            render_message("assistant", response_text)

        except APIResponseError as e:
            thinking_placeholder.empty()
            # Render as plain text — do NOT pass raw API error detail as HTML
            response_text = f"❌ API error ({e.status_code}): {e.detail}"
            render_message("assistant", response_text)

    # Save to local session state
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": response_text,
            "meta": meta_info,
        }
    )

    # Refresh sidebar sessions list
    load_sessions()
