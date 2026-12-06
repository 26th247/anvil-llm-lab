"""Streamlit chat UI for the documentation agent.

Run from the repo root:
    uv run streamlit run app.py
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import logfire
import streamlit as st
from dotenv import load_dotenv
from jaxn import JSONParserHandler, StreamingJSONParser
from pydantic_ai import Agent
from pydantic_ai.messages import FunctionToolCallEvent

# Agent modules live under testing_agents/ (lab is not an installable package).
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "testing_agents"))

from doc_agent import DocumentationAgentConfig, create_agent  # noqa: E402
from models import RAGResponse  # noqa: E402
from tools import create_documentation_tools_cached  # noqa: E402

load_dotenv(ROOT / ".env")

GITHUB_BASE = "https://github.com/evidentlyai/docs/blob/main/"

st.set_page_config(
    page_title="Evidently Docs Assistant",
    page_icon="📚",
    layout="wide",
)

if not os.getenv("OPENAI_API_KEY"):
    st.error(
        "No OPENAI_API_KEY found. Add it to .env in the repo root "
        "(OPENAI_API_KEY=sk-...) and rerun."
    )
    st.stop()


@st.cache_resource(show_spinner=False)
def setup_logfire():
    # if-token-present keeps local runs working without a Logfire account.
    logfire.configure(send_to_logfire="if-token-present")
    logfire.instrument_pydantic_ai()


setup_logfire()

st.markdown(
    """
<style>
[data-testid="stAppViewContainer"] { background: #0f1117; }
[data-testid="stSidebar"] {
    background: #161b22;
    border-right: 1px solid #30363d;
}
[data-testid="stChatMessage"] {
    border-radius: 12px;
    margin-bottom: 0.5rem;
}
.activity-box {
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 8px;
    padding: 0.6rem 1rem;
    margin: 0.4rem 0 0.8rem 0;
    font-size: 0.82rem;
    color: #8b949e;
}
.activity-item { padding: 2px 0; }
.activity-item a { color: #58a6ff; text-decoration: none; }
.activity-item a:hover { text-decoration: underline; }
.meta-row {
    display: flex;
    gap: 0.5rem;
    flex-wrap: wrap;
    margin-top: 0.5rem;
}
.badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 20px;
    font-size: 0.75rem;
    font-weight: 600;
    background: #21262d;
    border: 1px solid #30363d;
    color: #c9d1d9;
}
.badge-type  { border-color: #388bfd; color: #79c0ff; }
.badge-conf  { border-color: #3fb950; color: #56d364; }
.badge-found { border-color: #f78166; color: #ffa198; }
.badge-found-yes { border-color: #3fb950; color: #56d364; }
.references-label {
    font-size: 0.82rem;
    font-weight: 600;
    color: #c9d1d9;
    margin: 1rem 0 0.5rem 0;
}
.reference-item {
    font-size: 0.85rem;
    color: #8b949e;
    margin-bottom: 0.4rem;
    line-height: 1.4;
}
.reference-item a {
    color: #58a6ff;
    text-decoration: none;
    font-weight: 500;
}
.followup-label {
    font-size: 0.78rem;
    color: #8b949e;
    margin-bottom: 0.3rem;
}
</style>
""",
    unsafe_allow_html=True,
)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "agent_messages" not in st.session_state:
    st.session_state.agent_messages = []
if "pending_followup" not in st.session_state:
    st.session_state.pending_followup = None
if "logfire_context" not in st.session_state:
    with logfire.span("streamlit_session"):
        st.session_state.logfire_context = logfire.get_context()


@st.cache_resource(show_spinner=False)
def load_tools():
    return create_documentation_tools_cached()


def load_agent() -> Agent:
    # Fresh agent per run: its OpenAI client binds to this run's asyncio loop,
    # and asyncio.run closes that loop after every question.
    config = DocumentationAgentConfig(model="openai:gpt-4o-mini")
    return create_agent(config, load_tools())


with st.spinner("Loading index…"):
    agent: Agent = load_agent()


with st.sidebar:
    st.title("📚 Docs Assistant")
    st.caption("Powered by Evidently AI documentation")
    st.divider()
    if st.button("🗑️ Clear conversation", use_container_width=True):
        st.session_state.messages = []
        st.session_state.agent_messages = []
        st.session_state.pending_followup = None
        with logfire.span("streamlit_session"):
            st.session_state.logfire_context = logfire.get_context()
        st.rerun()


def render_activities(activities: list[str], status: str) -> str:
    label = "⚙️ Agent activity - " + status
    lines = "\n".join(f'<div class="activity-item">{a}</div>' for a in activities)
    return f'<div class="activity-box"><strong>{label}</strong><br>{lines}</div>'


def render_metadata(meta: dict) -> str:
    answer_type = meta.get("answer_type", "-")
    confidence = meta.get("confidence")
    found = meta.get("found_answer")

    conf_str = f"{confidence * 100:.0f}%" if isinstance(confidence, (int, float)) else "-"
    found_cls = "badge-found-yes" if found else "badge-found"
    found_str = "Found: Yes" if found else "Found: No"

    return (
        '<div class="meta-row">'
        f'<span class="badge badge-type">🏷 {answer_type}</span>'
        f'<span class="badge badge-conf">🎯 {conf_str}</span>'
        f'<span class="badge {found_cls}">{found_str}</span>'
        "</div>"
    )


def render_references(references: list[dict]) -> str:
    if not references:
        return ""
    html = '<div class="references-label">📚 References</div>'
    for ref in references:
        file_name = ref.get("file_path") or ref.get("file_name") or "unknown"
        explanation = ref.get("explanation", "")
        url = GITHUB_BASE + file_name
        html += (
            f'<div class="reference-item">📄 '
            f'<a href="{url}" target="_blank">{file_name}</a> - {explanation}</div>'
        )
    return html


def activity_html_for_tool(tool_name: str, args_str: str) -> str:
    try:
        args = json.loads(args_str) if isinstance(args_str, str) else (args_str or {})
    except Exception:
        args = {}

    if tool_name == "search":
        query = args.get("query", args_str)
        return f'🔍 <em>Search:</em> "{query}"'
    if tool_name == "get_file":
        filename = args.get("filename", args_str)
        url = GITHUB_BASE + str(filename)
        return f'📄 <em>File:</em> <a href="{url}" target="_blank">{filename}</a>'
    if tool_name == "final_result":
        return "✅ <em>Generating answer…</em>"
    return f"⚙️ {tool_name}({str(args_str)[:60]})"


class UIStreamHandler(JSONParserHandler):
    """Stream the answer field into Streamlit and capture meta / follow-ups."""

    def __init__(self, text_placeholder, ref_placeholder=None):
        self._placeholder = text_placeholder
        self._ref_placeholder = ref_placeholder
        self._answer_so_far = ""
        self.metadata: dict = {}
        self.followup_questions: list = []
        self.references: list = []

    def on_value_chunk(self, path: str, field_name: str, chunk: str) -> None:
        if path == "" and field_name == "answer":
            self._answer_so_far += chunk
            self._placeholder.markdown(self._answer_so_far + " ▌")

    def on_field_end(
        self, path: str, field_name: str, value: str, parsed_value=None
    ) -> None:
        if path != "":
            return
        if field_name == "answer":
            self._placeholder.markdown(self._answer_so_far)
        elif field_name in (
            "answer_type",
            "found_answer",
            "confidence",
            "confidence_explanation",
        ):
            try:
                self.metadata[field_name] = json.loads(value)
            except Exception:
                self.metadata[field_name] = value

    def on_array_item_end(self, path: str, field_name: str, item=None) -> None:
        if field_name == "followup_questions" and item is not None:
            self.followup_questions.append(item)
        elif field_name == "references" and item is not None:
            self.references.append(item)
            if self._ref_placeholder:
                self._ref_placeholder.markdown(
                    render_references(self.references),
                    unsafe_allow_html=True,
                )

    @property
    def answer(self) -> str:
        return self._answer_so_far


async def run_streaming(user_prompt: str, message_history: list, placeholders: list):
    text_ph = placeholders[0]
    act_ph = placeholders[1]
    ref_ph = placeholders[2] if len(placeholders) > 2 else None
    act_list: list[str] = []

    def _update_activities(status: str):
        act_ph.markdown(render_activities(act_list, status), unsafe_allow_html=True)

    _update_activities("Thinking…")

    parser = StreamingJSONParser(UIStreamHandler(text_ph, ref_ph))
    handler: UIStreamHandler = parser.handler  # type: ignore[assignment]
    args_so_far = ""

    async with agent.iter(
        user_prompt,
        message_history=message_history,
        output_type=RAGResponse,
    ) as agent_run:
        async for node in agent_run:
            if Agent.is_model_request_node(node):
                args_so_far = ""
                async with node.stream(agent_run.ctx) as stream:
                    # pydantic-ai 2.x: stream_response (was stream_responses)
                    async for response in stream.stream_response():
                        for part in response.parts:
                            if part.part_kind != "tool-call":
                                continue
                            if part.tool_name != "final_result":
                                continue
                            raw_args = part.args
                            if not isinstance(raw_args, str):
                                continue
                            new_chunk = raw_args[len(args_so_far) :]
                            args_so_far = raw_args
                            parser.parse_incremental(new_chunk)

            elif Agent.is_call_tools_node(node):
                async with node.stream(agent_run.ctx) as events:
                    async for event in events:
                        if not isinstance(event, FunctionToolCallEvent):
                            continue
                        tool_name = event.part.tool_name
                        raw_args = event.part.args
                        args_str = (
                            raw_args
                            if isinstance(raw_args, str)
                            else json.dumps(raw_args)
                        )
                        act_item = activity_html_for_tool(tool_name, args_str)
                        if act_item not in act_list and tool_name != "final_result":
                            act_list.append(act_item)
                            _update_activities("Thinking…")

        new_messages = agent_run.result.new_messages() if agent_run.result else []

        # Prefer structured final output if streaming missed fields.
        if agent_run.result and agent_run.result.output:
            out: RAGResponse = agent_run.result.output
            if not handler.answer and out.answer:
                handler._answer_so_far = out.answer
                text_ph.markdown(out.answer)
            if not handler.metadata:
                handler.metadata = {
                    "answer_type": out.answer_type,
                    "confidence": out.confidence,
                    "found_answer": out.found_answer,
                    "confidence_explanation": out.confidence_explanation,
                }
            if not handler.followup_questions:
                handler.followup_questions = list(out.followup_questions)
            if not handler.references:
                handler.references = [
                    {"file_path": r.file_path, "explanation": r.explanation}
                    for r in out.references
                ]
                if ref_ph and handler.references:
                    ref_ph.markdown(
                        render_references(handler.references),
                        unsafe_allow_html=True,
                    )

    _update_activities("Done ✓")

    return (
        handler.answer,
        handler.metadata,
        handler.followup_questions,
        handler.references,
        new_messages,
        act_list,
    )


# ── History ──────────────────────────────────────────────────────────────────
for idx, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"]):
        if msg["role"] == "assistant" and msg.get("activities"):
            st.markdown(
                render_activities(msg["activities"], "Done ✓"),
                unsafe_allow_html=True,
            )
        st.markdown(msg["content"])
        if msg["role"] == "assistant":
            if msg.get("references"):
                st.markdown(
                    render_references(msg["references"]),
                    unsafe_allow_html=True,
                )
            if msg.get("meta"):
                st.markdown(render_metadata(msg["meta"]), unsafe_allow_html=True)

            f1, f2, _ = st.columns([1, 1, 8])
            if f1.button("👍", key=f"upvote_{idx}"):
                with logfire.attach_context(st.session_state.logfire_context):
                    logfire.info("user_feedback", feedback=1)
                st.toast("Thanks for the feedback!", icon="👍")
            if f2.button("👎", key=f"downvote_{idx}"):
                with logfire.attach_context(st.session_state.logfire_context):
                    logfire.info("user_feedback", feedback=-1)
                st.toast("Thanks for the feedback!", icon="👎")


# ── Follow-ups for latest assistant turn ─────────────────────────────────────
last_followups: list[str] = []
for msg in reversed(st.session_state.messages):
    if msg["role"] == "assistant" and msg.get("followup_questions"):
        last_followups = msg["followup_questions"]
        break

if last_followups and st.session_state.pending_followup is None:
    st.markdown(
        '<div class="followup-label">💡 Suggested follow-ups</div>',
        unsafe_allow_html=True,
    )
    cols = st.columns(len(last_followups))
    for col, q in zip(cols, last_followups):
        if col.button(q, key=f"followup_{hash(q)}"):
            with logfire.attach_context(st.session_state.logfire_context):
                logfire.info("followup_question_clicked", question=q)
            st.session_state.pending_followup = q
            st.rerun()


user_input = st.chat_input("Ask about Evidently documentation…")

prompt = None
if user_input:
    prompt = user_input
    st.session_state.pending_followup = None
elif st.session_state.pending_followup:
    prompt = st.session_state.pending_followup
    st.session_state.pending_followup = None


if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        act_placeholder = st.empty()
        answer_placeholder = st.empty()
        ref_placeholder = st.empty()

        with logfire.attach_context(st.session_state.logfire_context):
            answer, metadata, followup_questions, references, new_messages, act_list = (
                asyncio.run(
                    run_streaming(
                        prompt,
                        st.session_state.agent_messages,
                        [answer_placeholder, act_placeholder, ref_placeholder],
                    )
                )
            )

        if metadata:
            st.markdown(render_metadata(metadata), unsafe_allow_html=True)

    st.session_state.agent_messages.extend(new_messages)
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": answer,
            "activities": act_list,
            "references": references,
            "meta": metadata,
            "followup_questions": followup_questions,
        }
    )
    st.rerun()
