"""Standalone AI chat for investment projections."""

import json

import streamlit as st
from ui.charts import _render_dca_chart, _render_withdrawal_chart


def _parse_tool_output(output: object) -> dict | None:
    if isinstance(output, dict):
        return output
    if isinstance(output, str):
        try:
            parsed = json.loads(output)
        except json.JSONDecodeError:
            return None
        return parsed if isinstance(parsed, dict) else None
    return None


def _render_projection(projection: dict) -> None:
    tool = projection.get("tool")
    result = projection.get("result")
    tool_input = projection.get("input", {})
    if not isinstance(result, dict) or not isinstance(tool_input, dict):
        return
    if tool == "project_dca":
        _render_dca_chart(result, tool_input)
    elif tool == "project_withdrawal":
        _render_withdrawal_chart(result, tool_input)


st.set_page_config(
    page_title="Investment projection chat",
    page_icon="assets/investplan-icon.svg",
    layout="wide",
)
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.5rem;
    }
    [data-testid="stAppViewContainer"] h1 {
        margin-top: 0;
        padding-top: 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)
st.title("Investment projection chat")
st.caption(
    "Ask about investing concepts, DCA, or retirement withdrawal projections. "
    "Projection results are deterministic examples, not forecasts or advice."
)

st.iframe("""
<script>
const focusChatInput = () => {
    try {
        const chatInput = window.parent.document.querySelector(
            '[data-testid="stChatInput"] textarea'
        );
        if (chatInput) {
            chatInput.focus();
            return true;
        }
    } catch (error) {
        return false;
    }
    return false;
};

if (!focusChatInput()) {
    const observer = new MutationObserver(() => {
        if (focusChatInput()) {
            observer.disconnect();
        }
    });
    observer.observe(window.parent.document.body, {
        childList: true,
        subtree: true,
    });
}
</script>
    """,
          height=1,
          )

model = st.sidebar.text_input(
    "AI model",
    value="google_genai:gemini-3.5-flash-lite",
    placeholder="google_genai:gemini-3.5-flash-lite",
)

if "chat_agent" not in st.session_state:
    st.session_state.chat_agent = None
    st.session_state.chat_agent_model = None
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "wiki_searcher" not in st.session_state:
    st.session_state.wiki_searcher = None
    st.session_state.wiki_error = None
if "wiki_initialized" not in st.session_state:
    st.session_state.wiki_initialized = False

CHAT_THREAD_ID = "investplan-chat"

if model:
    try:
        from investplan.agent import InvestmentAgent
        from investplan.wiki import WikiArticleSearcher

        if not st.session_state.wiki_initialized:
            with st.spinner("Preparing Wikipedia knowledge base..."):
                try:
                    st.session_state.wiki_searcher = WikiArticleSearcher()
                except (ImportError, ValueError, RuntimeError, OSError) as error:
                    st.session_state.wiki_searcher = None
                    st.session_state.wiki_error = str(error)
                st.session_state.wiki_initialized = True

        if (
            st.session_state.chat_agent is None
            or st.session_state.chat_agent_model != model
        ):
            st.session_state.chat_agent = InvestmentAgent(
                model=model,
                thread_id=CHAT_THREAD_ID,
                wiki_searcher=st.session_state.wiki_searcher,
            )
            st.session_state.chat_agent_model = model
        with st.sidebar:
            st.subheader("Available tools")
            for available_tool in st.session_state.chat_agent.available_tools:
                st.markdown(
                    f"**`{available_tool['name']}`**  \n"
                    f"{available_tool['description']}"
                )
            if st.session_state.wiki_error:
                st.warning(
                    "Wikipedia search unavailable: "
                    f"{st.session_state.wiki_error}"
                )
    except (ImportError, ValueError, RuntimeError, OSError) as error:
        with st.chat_message("assistant"):
            st.error(str(error))
        st.stop()

prompt = st.chat_input(
    "Ask about investing concepts, DCA, or retirement withdrawal projections"
)

for message in st.session_state.chat_history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        projections = message.get("projections")
        if not isinstance(projections, list):
            projection = message.get("projection")
            projections = [projection] if isinstance(projection, dict) else []
        for projection in projections:
            _render_projection(projection)

if not prompt or not prompt.strip():
    st.stop()
with st.chat_message("user"):
    st.markdown(prompt)
st.session_state.chat_history.append({"role": "user", "content": prompt})

response = "Enter a provider-qualified AI model to start the chat."
steps: list[str] = []
if not model:
    with st.chat_message("assistant"):
        st.markdown(response)
    st.session_state.chat_history.append(
        {"role": "assistant", "content": response}
    )
    st.stop()
try:
    final_text = ""
    withdrawal_result = None
    projections: list[dict] = []
    pending_tool_inputs: dict[str, list[dict]] = {
        "project_dca": [],
        "project_withdrawal": [],
    }
    with st.chat_message("assistant"):
        with st.expander(
            "Thinking and tool activity",
            expanded=True,
        ):
            for event in st.session_state.chat_agent.chat(
                prompt,
                thread_id=CHAT_THREAD_ID,
            ):
                event_type = event["type"]
                if event_type == "tool_call":
                    tool_input = event["input"]
                    if event["tool"] in pending_tool_inputs:
                        pending_tool_inputs[event["tool"]].append(tool_input)
                    step = (
                        f"**Calling `{event['tool']}`**\n\n"
                        f"```json\n"
                        f"{json.dumps(event['input'], default=str)}\n"
                        f"```"
                    )
                    steps.append(step)
                    st.markdown(step)
                elif event_type == "tool_result":
                    output = _parse_tool_output(event["output"])
                    if event["tool"] == "project_withdrawal" and output:
                        withdrawal_result = output
                        tool_inputs = pending_tool_inputs["project_withdrawal"]
                        tool_input = tool_inputs.pop(0) if tool_inputs else {}
                        projections.append({
                            "tool": "project_withdrawal",
                            "input": tool_input,
                            "result": output,
                        })
                    elif event["tool"] == "project_dca" and output:
                        tool_inputs = pending_tool_inputs["project_dca"]
                        tool_input = tool_inputs.pop(0) if tool_inputs else {}
                        projections.append({
                            "tool": "project_dca",
                            "input": tool_input,
                            "result": output,
                        })
                    step = (
                        f"**`{event['tool']}` returned**\n\n"
                        f"```json\n"
                        f"{json.dumps(event['output'], default=str)}\n"
                        f"```"
                    )
                    steps.append(step)
                    st.markdown(step)
                elif event_type == "model":
                    step = f"Model response from `{event['node']}`"
                    steps.append(step)
                    st.caption(step)
                elif event_type == "final":
                    final_text = event["text"]

        if (
            isinstance(withdrawal_result, dict)
            and "ending_balance" in withdrawal_result
            and "ending_balance_pv" in withdrawal_result
        ):
            final_text = (
                f"{final_text}\n\n"
                "**Final balance:** "
                f"{withdrawal_result['ending_balance']:,.2f} "
                "(Present Value: "
                f"{withdrawal_result['ending_balance_pv']:,.2f})"
            )

        st.markdown(final_text)
        for projection in projections:
            _render_projection(projection)
    response = final_text
    st.session_state.chat_history.append(
        {
            "role": "assistant",
            "content": final_text,
            "projections": projections,
        }
    )
except ImportError as error:
    response = str(error)
    with st.chat_message("assistant"):
        st.markdown(response)
    st.session_state.chat_history.append(
        {"role": "assistant", "content": response}
    )
except Exception as error:
    response = f"Could not run the chat: {error}"
    with st.chat_message("assistant"):
        st.markdown(response)
    st.session_state.chat_history.append(
        {"role": "assistant", "content": response}
    )
