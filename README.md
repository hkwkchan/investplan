# investplan

`investplan` provides deterministic DCA and withdrawal projections through an
AI chat and a Streamlit web UI.

## Development

### Formatting

Install development tools with `uv sync --extra dev`. The VS Code workspace uses
the `ms-python.autopep8` formatter and formats Python files on save with a
120-character line limit.

### Tests

Run all unit and UI tests with:

```sh
uv run --extra app --extra dev python -m unittest discover -s tests -p "test_*.py"
```

## AI chat

Install the chat dependencies and start the Streamlit app:

```sh
# Create the `GOOGLE_API_KEY` in Google AI Studio (https://aistudio.google.com/apikey).
export GOOGLE_API_KEY="your-api-key"
uv run --extra app streamlit run src/ui/chat.py
```

This standalone app shows an expandable thinking and tool-activity panel while
it answers DCA or withdrawal questions in plain language. The chat uses LangChain
tools `DCA` (Dollar-cost averaging) and
`4% Withdrawal Rule`; enter a provider-qualified AI model in the sidebar.
Successful DCA and withdrawal tool calls also show their projection graph beside
the assistant response.

Eample model providers include `google_genai:gemini-3.5-flash-lite`,
`openai:gpt-6.1-sol`, and `claude-sonnet-4-6`. Set the
matching provider API-key environment variable (`GOOGLE_API_KEY`,
`OPENAI_API_KEY`, or `ANTHROPIC_API_KEY`).
Example chat flow:

```text
You: Monthly invest HKD 5000 for 10 years with return 7%
 AI: Calculate the 10-year DCA projection using DCA tool
You: How about 25 years?
 AI: Update the DCA projection to 25 years
You: 4% withdraw from 10M for 30 years
 AI: Calculate the 30-year withdrawal projection using 4% Withdrawal Rule tool
You: How about 40 years?
 AI: Update the withdrawal projection to 40 years
...
```

Note: To use another provider, add its LangChain integration package to the `app`
dependencies in `pyproject.toml` and update `uv.lock` before running the chat.


## Web UI

Run the interactive DCA and withdrawal projections with:

```sh
uv run --extra app streamlit run src/ui/web.py
```