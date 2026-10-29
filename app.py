
import base64
import html
import io
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import pypdfium2 as pdfium
import streamlit as st

st.set_page_config(
    page_title="DocuMind",
    page_icon="📚",
    layout="wide"
)

ZOOM_LEVELS = [50, 75, 100, 125, 150, 200]

# Pane heights follow the window height so the toolbar and chat input
# always stay on screen.
st.markdown(
    """
    <style>
    [data-testid="stHeader"] { display: none; }
    .block-container { padding: 1.25rem 1.5rem 0.75rem; max-width: 100%; }
    .brand { font-size: 1.2rem; font-weight: 700; margin-bottom: 0.75rem; }
    .history-label {
        font-size: 0.72rem; font-weight: 600; letter-spacing: 0.04em;
        text-transform: uppercase; opacity: 0.55; margin: 0.9rem 0 0.2rem;
    }
    [class*="st-key-hist_"] button,
    [class*="st-key-hist_"] button > div { justify-content: flex-start; text-align: left; }
    :has(> .st-key-history_list) { --pane-h: max(300px, calc(100vh - 215px)); }
    :has(> .st-key-chat_scroll) { --pane-h: max(320px, calc(100vh - 193px)); }
    :has(> .st-key-upload_box) { --pane-h: max(360px, calc(100vh - 118px)); }
    :has(> .st-key-history_list), :has(> .st-key-chat_scroll),
    :has(> .st-key-upload_box) {
        height: var(--pane-h) !important; max-height: none !important;
        flex: 0 0 var(--pane-h) !important;
    }
    .st-key-history_list, .st-key-chat_scroll, .st-key-upload_box {
        height: 100% !important; max-height: none !important;
    }
    .doc-banner {
        background: rgba(128, 128, 128, 0.1); border-radius: 10px;
        padding: 0.55rem 1rem; text-align: center; font-size: 0.9rem;
        margin-bottom: 0.25rem;
    }
    .doc-view {
        height: calc(100vh - 215px); min-height: 320px; overflow: auto;
        border-radius: 12px; background: rgba(128, 128, 128, 0.1);
        padding: 16px; text-align: center;
    }
    .doc-view img {
        max-width: none; background: white;
        box-shadow: 0 1px 8px rgba(0, 0, 0, 0.18);
    }
    .page-label { font-weight: 600; white-space: nowrap; }
    .msg-time { font-size: 0.75rem; opacity: 0.55; margin-top: -0.4rem; }
    /* User messages: right-aligned dark bubbles */
    [class*="st-key-msg_user"] [data-testid="stChatMessage"] {
        flex-direction: row-reverse; background: #1f2128;
        margin-left: 18%; border-radius: 16px;
    }
    [class*="st-key-msg_user"] [data-testid="stChatMessage"] p { color: #fff; }
    [class*="st-key-msg_bot"] [data-testid="stChatMessage"] {
        border: 1px solid rgba(128, 128, 128, 0.25); border-radius: 16px;
        padding: 0.9rem; margin-right: 8%;
    }
    </style>
    """,
    unsafe_allow_html=True
)

SUGGESTED_QUESTIONS = [
    "Summarise this document",
    "What are the key points?",
    "List any dates or deadlines",
]


# ---------- PDF helpers ----------

@st.cache_data(show_spinner=False)
def get_page_count(file_bytes):
    pdf = pdfium.PdfDocument(file_bytes)
    try:
        return len(pdf)
    finally:
        pdf.close()


@st.cache_data(show_spinner=False, max_entries=64)
def render_page(file_bytes, index):
    """Render one page to a base64-encoded JPEG."""
    pdf = pdfium.PdfDocument(file_bytes)
    try:
        image = pdf[index].render(scale=2).to_pil().convert("RGB")
    finally:
        pdf.close()
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    return base64.b64encode(buffer.getvalue()).decode()


# ---------- Conversation state ----------

def now_time():
    return datetime.now().strftime("%I:%M %p").lstrip("0")


def new_conversation():
    conv_id = uuid.uuid4().hex[:8]
    st.session_state.conversations[conv_id] = {
        "title": "New conversation",
        "updated": datetime.now(),
        "file_name": None,
        "file_bytes": None,
        "page_count": 0,
        "page": 0,
        "messages": [],
    }
    st.session_state.active_id = conv_id


def start_new_conversation():
    # Reuse the current conversation if it is still empty
    if active_conversation()["file_bytes"] is not None:
        new_conversation()


def delete_conversation(conv_id):
    del st.session_state.conversations[conv_id]
    if st.session_state.active_id == conv_id:
        if st.session_state.conversations:
            st.session_state.active_id = max(
                st.session_state.conversations,
                key=lambda c: st.session_state.conversations[c]["updated"]
            )
        else:
            new_conversation()


def active_conversation():
    return st.session_state.conversations[st.session_state.active_id]


def answer_question(conv, question):
    return (
        "Your question has been received. "
        "AI answering will be added in the next step."
    )


def ask(conv, question):
    conv["messages"].append(
        {"role": "user", "content": question, "time": now_time()}
    )
    conv["messages"].append(
        {"role": "assistant", "content": answer_question(conv, question),
         "time": now_time()}
    )
    conv["updated"] = datetime.now()


def attach_document(conv, uploaded_file):
    file_bytes = uploaded_file.getvalue()
    try:
        page_count = get_page_count(file_bytes)
    except pdfium.PdfiumError:
        st.error("This file couldn't be opened. Please upload a valid PDF.")
        return
    conv.update(
        title=Path(uploaded_file.name).stem,
        file_name=uploaded_file.name,
        file_bytes=file_bytes,
        page_count=page_count,
        page=0,
        updated=datetime.now(),
        messages=[{
            "role": "assistant",
            "content": (
                "Hello, I am your document assistant. I'm here to answer "
                f"any questions you have about **{uploaded_file.name}** "
                f"({page_count} page{'s' if page_count != 1 else ''})."
            ),
            "time": now_time(),
            "greeting": True,
        }],
    )
    st.rerun()


def change_page(conv, step):
    conv["page"] = min(max(conv["page"] + step, 0), conv["page_count"] - 1)


def change_zoom(step):
    index = ZOOM_LEVELS.index(st.session_state.zoom) + step
    st.session_state.zoom = ZOOM_LEVELS[min(max(index, 0), len(ZOOM_LEVELS) - 1)]


def save_feedback(message, key):
    message["feedback"] = st.session_state[key]


if "conversations" not in st.session_state:
    st.session_state.conversations = {}
    new_conversation()
if "zoom" not in st.session_state:
    st.session_state.zoom = 100

conv = active_conversation()
conv_id = st.session_state.active_id
has_doc = conv["file_bytes"] is not None

history_col, main_col = st.columns([1, 4.2], gap="medium")

# ---------- History ----------
with history_col:
    st.markdown('<div class="brand">📚 DocuMind</div>', unsafe_allow_html=True)
    search = st.text_input(
        "Search",
        placeholder="Search for conversation",
        label_visibility="collapsed",
        icon=":material/search:"
    )
    st.button(
        "New Conversation",
        icon=":material/add:",
        type="primary",
        width="stretch",
        on_click=start_new_conversation
    )

    query = search.strip().lower()
    matches = [
        (cid, c) for cid, c in st.session_state.conversations.items()
        if not query
        or query in c["title"].lower()
        or any(query in m["content"].lower() for m in c["messages"])
    ]
    matches.sort(key=lambda item: item[1]["updated"], reverse=True)

    today = datetime.now().date()
    groups = {"Today": [], "Yesterday": [], "Earlier": []}
    for cid, c in matches:
        day = c["updated"].date()
        if day == today:
            groups["Today"].append((cid, c))
        elif day == today - timedelta(days=1):
            groups["Yesterday"].append((cid, c))
        else:
            groups["Earlier"].append((cid, c))

    with st.container(height=400, border=False, key="history_list"):
        if not matches:
            st.caption("No conversations found.")
        for label, items in groups.items():
            if not items:
                continue
            st.markdown(
                f'<div class="history-label">{label}</div>',
                unsafe_allow_html=True
            )
            for cid, c in items:
                title = c["title"]
                if len(title) > 26:
                    title = title[:25] + "…"
                with st.container(horizontal=True, gap="small",
                                  vertical_alignment="center"):
                    if st.button(
                        title,
                        key=f"hist_{cid}",
                        type="secondary" if cid == conv_id else "tertiary",
                        width="stretch"
                    ):
                        st.session_state.active_id = cid
                        st.rerun()
                    st.button(
                        "",
                        key=f"del_{cid}",
                        icon=":material/delete:",
                        type="tertiary",
                        help="Delete conversation",
                        on_click=delete_conversation,
                        args=(cid,)
                    )

# ---------- Document + chat ----------
with main_col:
    if has_doc:
        banner = f'Ask me about <b>{html.escape(conv["file_name"])}</b>'
    else:
        banner = "Upload a PDF to start a conversation"
    st.markdown(f'<div class="doc-banner">{banner}</div>',
                unsafe_allow_html=True)

    doc_col, chat_col = st.columns([1.15, 1], gap="large")

    with doc_col:
        if not has_doc:
            with st.container(border=True, height=500, key="upload_box",
                              vertical_alignment="center"):
                st.markdown(
                    "<div style='text-align:center'>"
                    "<div style='font-size:2.5rem'>📄</div>"
                    "<h3>Upload a document</h3>"
                    "<p style='opacity:0.7'>Add a PDF to view it here "
                    "and start asking questions.</p></div>",
                    unsafe_allow_html=True
                )
                uploaded_file = st.file_uploader(
                    "Upload a PDF document",
                    type=["pdf"],
                    key=f"upload_{conv_id}",
                    label_visibility="collapsed"
                )
                if uploaded_file is not None:
                    attach_document(conv, uploaded_file)
        else:
            page = conv["page"]
            with st.container(horizontal=True, horizontal_alignment="right",
                              gap="small"):
                st.button(
                    "Explain page", icon=":material/lightbulb:",
                    type="tertiary", on_click=ask,
                    args=(conv, f"Explain page {page + 1}")
                )
                st.button(
                    "Summarise page", icon=":material/notes:",
                    type="tertiary", on_click=ask,
                    args=(conv, f"Summarise page {page + 1}")
                )

            with st.spinner("Rendering page…"):
                image = render_page(conv["file_bytes"], page)
            st.markdown(
                f'<div class="doc-view"><img src="data:image/jpeg;base64,{image}" '
                f'style="width:{st.session_state.zoom}%" '
                f'alt="Page {page + 1}"></div>',
                unsafe_allow_html=True
            )

            with st.container(horizontal=True, vertical_alignment="center",
                              gap="small"):
                st.button("", icon=":material/zoom_out:", key="zoom_out",
                          help="Zoom out", on_click=change_zoom, args=(-1,),
                          disabled=st.session_state.zoom == ZOOM_LEVELS[0])
                st.button("", icon=":material/zoom_in:", key="zoom_in",
                          help="Zoom in", on_click=change_zoom, args=(1,),
                          disabled=st.session_state.zoom == ZOOM_LEVELS[-1])
                st.caption(f"{st.session_state.zoom}%")
                st.space("stretch")
                st.markdown(
                    f'<span class="page-label">Page {page + 1} of '
                    f'{conv["page_count"]}</span>',
                    unsafe_allow_html=True
                )
                st.space("stretch")
                st.button("", icon=":material/chevron_left:", key="prev_page",
                          help="Previous page", on_click=change_page,
                          args=(conv, -1), disabled=page == 0)
                st.button("", icon=":material/chevron_right:", key="next_page",
                          help="Next page", on_click=change_page,
                          args=(conv, 1),
                          disabled=page >= conv["page_count"] - 1)

    with chat_col:
        with st.container(height=500, border=False, key="chat_scroll"):
            if not has_doc:
                st.caption("Upload a document to start chatting.")
            for i, message in enumerate(conv["messages"]):
                is_user = message["role"] == "user"
                with st.container(key=f"msg_{'user' if is_user else 'bot'}_{i}"):
                    with st.chat_message(message["role"],
                                         avatar=":material/person:" if is_user
                                         else "📚"):
                        st.markdown(message["content"])
                with st.container(horizontal=True, vertical_alignment="center",
                                  horizontal_alignment="right" if is_user
                                  else "left"):
                    st.markdown(
                        f'<div class="msg-time">{message["time"]}</div>',
                        unsafe_allow_html=True
                    )
                    if not is_user and not message.get("greeting"):
                        key = f"fb_{conv_id}_{i}"
                        if key not in st.session_state:
                            st.session_state[key] = message.get("feedback")
                        st.feedback("thumbs", key=key, on_change=save_feedback,
                                    args=(message, key))

            if has_doc and len(conv["messages"]) == 1:
                st.caption("Try asking:")
                for suggestion in SUGGESTED_QUESTIONS:
                    st.button(suggestion, key=f"suggest_{suggestion}",
                              on_click=ask, args=(conv, suggestion))

        question = st.chat_input(
            "Ask any question about your document",
            key=f"chat_{conv_id}",
            disabled=not has_doc
        )
        if question and question.strip():
            ask(conv, question.strip())
            st.rerun()
