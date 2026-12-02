"""Standalone AI chat for investment projections."""

import json

import streamlit as st


st.set_page_config(
    page_title="Investment projection chat",
    layout="centered",
)
st.title("Investment projection chat")
st.caption(
    "Ask for DCA or retirement withdrawal projections. "
    "Results are deterministic examples, not forecasts or advice."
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

CHAT_THREAD_ID = "investplan-chat"

prompt = st.chat_input("Ask about a DCA or retirement withdrawal projection")

for message in st.session_state.chat_history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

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
    from investplan.chat import InvestmentAgent

    if (
        st.session_state.chat_agent is None
        or st.session_state.chat_agent_model != model
    ):
        st.session_state.chat_agent = InvestmentAgent(
            model=model,
            thread_id=CHAT_THREAD_ID,
        )
        st.session_state.chat_agent_model = model

    final_text = ""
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
                    step = (
                        f"**Calling `{event['tool']}`**\n\n"
                        f"```json\n"
                        f"{json.dumps(event['input'], default=str)}\n"
                        f"```"
                    )
                    steps.append(step)
                    st.markdown(step)
                elif event_type == "tool_result":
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

        st.markdown(final_text)
    response = final_text
    st.session_state.chat_history.append(
        {"role": "assistant", "content": final_text}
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
