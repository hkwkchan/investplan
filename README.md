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

### Setup

Install the chat dependencies:

```sh
uv sync --extra app
```

Set the API key for the provider you want to use. Create a Google API key in
[Google AI Studio](https://aistudio.google.com/apikey).

```sh
# Google Gemini
export GOOGLE_API_KEY="your-google-api-key"
# If using OpenAI
export OPENAI_API_KEY="your-openai-api-key"
# If using Anthropic
export ANTHROPIC_API_KEY="your-anthropic-api-key"
```

For Wikipedia RAG, `GOOGLE_API_KEY` is also used to generate embeddings.
Optionally select another Google Gemini embedding model:

```sh
export GOOGLE_EMBEDDING_MODEL="models/gemini-embedding-2"
```

If `GOOGLE_EMBEDDING_MODEL` is unset, the app defaults to
`models/gemini-embedding-2`.

Start the Streamlit app:

```sh
uv run --extra app streamlit run src/ui/chat.py
```

### Chat

Enter a provider-qualified AI model in the sidebar. Example model names include
`google_genai:gemini-3.5-flash-lite`, G`openai:gpt-6.1-sol` or `claude-sonnet-4-6`.

The AI chat app shows an expandable thinking and tool-activity panel while it
answers DCA or withdrawal questions in plain language. The chat uses LangChain
tools `DCA` (Dollar-cost averaging), `4% Withdrawal Rule`, and
`search_investment_wiki`.
Successful DCA and withdrawal tool calls also show their projection graph beside
the assistant response.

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
You: Is index fund a good investment
 AI: Summarizes based on related Wikipedia articles
You: Do it fit modern investment profolio
 AI: Summarizes based on related Wikipedia articles
...
```

Note: To use another provider, add its LangChain integration package to the `app`
dependencies in `pyproject.toml` and update `uv.lock` before running the chat.

### Wikipedia RAG and vector database

The Wikipedia investment knowledge base uses a local Chroma vector database
built with Google Gemini embeddings through LangChain's
`GoogleGenerativeAIEmbeddings` integration. Using an embedding model from a
different provider requires changing the embedding integration in
`src/investplan/wiki.py` and
adding the corresponding LangChain package to the `app` dependencies.
See LangChain's [Select an embeddings model](https://docs.langchain.com/oss/python/deepagents/rag#select-an-embeddings-model)
guide for provider and integration options.

Example investment topics you can ask about:

| Title | Desc |
|---|---|
| Investment | The commitment of resources, usually money, expecting growth or income over time through gains, dividends, interest, or rent. |
| Asset allocation | Dividing a portfolio among asset classes to balance risk and reward according to an investor's tolerance, goals, and time horizon. |
| Diversification (finance) | Spreading investments across assets or risks to reduce portfolio volatility and limit the impact of any one investment. |
| Modern portfolio theory | A framework for maximizing expected returns at a chosen risk level by considering asset correlations across the entire portfolio. |
| Rebalancing investments | Restoring a portfolio to its target allocation by selling overweight assets and buying underweight ones. |
| Efficient-market hypothesis | The theory that asset prices reflect available information, making consistent risk-adjusted market outperformance difficult. |
| Dollar cost averaging | Investing a fixed amount regularly, buying more shares when prices are low and fewer when prices are high. |
| Buy and hold | A long-term strategy that retains investments despite volatility rather than frequently trading or timing the market. |
| Value investing | Buying securities that appear underpriced relative to their intrinsic value through fundamental analysis. |
| Index fund | A mutual fund or ETF that replicates a market index through low-cost, passive holdings and minimal stock selection. |

## Web UI

Run the interactive DCA and withdrawal projections with:

```sh
uv run --extra app streamlit run src/ui/web.py
```