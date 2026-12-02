"""LangChain tools and agent helpers for investment projections."""

from dataclasses import asdict
from typing import Any

from investplan.dca import DCARequest, project_dca
from investplan.withdrawal import WithdrawalRequest, project_withdrawal


CHAT_MAX_TOKENS = 4000


def _safe_trim(messages: list[Any]) -> list[Any]:
    """Trim conversation messages while preserving the system prompt and recent context."""
    try:
        from langchain_core.messages.utils import (
            count_tokens_approximately,
            trim_messages,
        )
    except ImportError as error:
        raise ImportError(
            "Chat dependencies are missing. Install with "
            "`uv sync --extra langchain`."
        ) from error

    before_tokens = count_tokens_approximately(messages)
    trimmed = trim_messages(
        messages,
        strategy="last",
        token_counter=count_tokens_approximately,
        max_tokens=CHAT_MAX_TOKENS,
        start_on="human",
        end_on=("human", "tool"),
        include_system=True,
    )
    if not trimmed and messages:
        trimmed = [messages[-1]]

    after_tokens = count_tokens_approximately(trimmed)
    print(
        f"[chat context] messages={len(trimmed)} "
        f"tokens={after_tokens}/{CHAT_MAX_TOKENS} "
        f"(before: {len(messages)} messages, {before_tokens} tokens)",
        flush=True,
    )
    return trimmed


def _dca_projection(
    duration_years: int,
    annual_return: float = 0.07,
    recurring_contribution: float = 0.0,
    initial_investment: float = 0.0,
    annual_inflation_rate: float = 0.0,
    inflation_adjust_contributions: bool = False,
) -> dict[str, Any]:
    """Run a dollar-cost-averaging projection.

    Rates are decimal effective annual rates. For example, use 0.07 for 7%.
    """
    try:
        return asdict(project_dca(DCARequest(
            duration_years=duration_years,
            annual_return=annual_return,
            recurring_contribution=recurring_contribution,
            initial_investment=initial_investment,
            annual_inflation_rate=annual_inflation_rate,
            inflation_adjust_contributions=inflation_adjust_contributions,
        )))
    except (ValueError, OverflowError) as error:
        return {"error": str(error)}


def _withdrawal_projection(
    initial_balance: float,
    annual_withdrawal_rate: float,
    duration_years: int,
    annual_bond_return: float,
    annual_index_return: float,
    bond_weight: float = 0.4,
    index_weight: float = 0.6,
    annual_inflation_rate: float = 0.0,
    withdrawal_order: str = "proportional",
) -> dict[str, Any]:
    """Run a retirement-withdrawal projection.

    Rates are decimal effective annual rates. For example, use 0.04 for 4%.
    bond_weight and index_weight are decimal allocation weights.
    """
    try:
        return asdict(project_withdrawal(WithdrawalRequest(
            initial_balance=initial_balance,
            annual_withdrawal_rate=annual_withdrawal_rate,
            duration_years=duration_years,
            annual_bond_return=annual_bond_return,
            annual_index_return=annual_index_return,
            bonds_to_index_ratio=(bond_weight, index_weight),
            annual_inflation_rate=annual_inflation_rate,
            withdrawal_order=withdrawal_order,
        )))
    except (ValueError, OverflowError) as error:
        return {"error": str(error)}


def _get_investment_tools() -> list[Any]:
    """Create the LangChain tools used by the investment chat."""
    try:
        from langchain_core.tools import tool
    except ImportError as error:
        raise ImportError(
            "Chat dependencies are missing. Install with "
            "`uv sync --extra langchain`."
        ) from error

    dca_tool = tool("project_dca")(_dca_projection)
    withdrawal_tool = tool("project_withdrawal")(_withdrawal_projection)
    return [dca_tool, withdrawal_tool]


def _create_investment_agent(
    model: str,
    checkpointer: Any = None,
) -> Any:
    """Create an agent with the DCA and withdrawal tools with default in-memory checkpointer."""
    try:
        from langchain.agents import create_agent
        from langchain.agents.middleware import AgentMiddleware
        from langchain_core.messages import RemoveMessage
    except ImportError as error:
        raise ImportError(
            "Chat dependencies are missing. Install with "
            "`uv sync --extra langchain`."
        ) from error

    class TrimConversationMiddleware(AgentMiddleware):
        def before_model(self, state: dict[str, Any], runtime: Any):
            messages = state.get("messages", [])
            if not isinstance(messages, list):
                messages = [messages]

            trimmed = _safe_trim(messages)
            kept_ids = {
                getattr(message, "id", None)
                for message in trimmed
                if getattr(message, "id", None) is not None
            }
            removals = [
                RemoveMessage(id=message_id)
                for message in messages
                if (message_id := getattr(message, "id", None)) is not None
                and message_id not in kept_ids
            ]
            if removals:
                return {"messages": removals}
            return None

    if checkpointer is None:
        try:
            from langgraph.checkpoint.memory import InMemorySaver

            checkpointer = InMemorySaver()
        except ImportError as error:
            raise ImportError(
                "Chat dependencies are missing. Install with "
                "`uv sync --extra langchain`."
            ) from error
    agent_kwargs = {
        "model": model,
        "tools": _get_investment_tools(),
        "system_prompt": """
You are an investment projection assistant for the investplan package. Use project_dca for accumulating investments
and project_withdrawal for retirement spending. Ask for missing required values instead of guessing. Treat annual rates
as decimal numbers in tool calls (7% is 0.07). Explain that results are deterministic nominal projections, not forecasts
or financial advice. For DCA requests containing one amount and a duration, interpret the amount as the recurring
monthly contribution unless the user explicitly says it is an initial investment or lump sum. For example, "DCA 50000
for 5 years" means recurring_contribution=50000, initial_investment=0. Preserve parameters from earlier turns
when the user asks a follow-up and only changes or adds a value. For example, 'what about monthly 5000' changes
recurring monthly contribution while preserving the prior duration and annual return.
For withdrawal projections, report the final balance as "Final balance: NOMINAL (Present Value: PV)" when
ending_balance_pv is available.
""",
        "checkpointer": checkpointer,
        "middleware": [TrimConversationMiddleware()],
    }
    return create_agent(**agent_kwargs)


class InvestmentAgent:
    """Manage one investment chat agent and its conversation state."""

    def __init__(
        self,
        model: str,
        checkpointer: Any = None,
        thread_id: str = "investplan-chat",
    ) -> None:
        self.model = model
        self.thread_id = thread_id
        self.checkpointer = checkpointer
        self._agent = _create_investment_agent(
            model=model,
            checkpointer=checkpointer,
        )

    def chat(
        self,
        prompt: str,
        thread_id: str | None = None,
    ) -> Any:
        """Stream visible agent steps and the final response."""
        return _stream_chat(
            self._agent,
            prompt,
            thread_id=thread_id or self.thread_id,
        )


def _stream_chat(
    agent: Any,
    prompt: str,
    thread_id: str,
) -> Any:
    """Stream visible agent steps and the final response."""
    final_content = ""
    messages = [{"role": "user", "content": prompt}]
    config = {"configurable": {"thread_id": thread_id}}

    stream_kwargs = {
        "stream_mode": "updates",
        "config": config,
    }

    for update in agent.stream({"messages": messages}, **stream_kwargs):
        if not isinstance(update, dict):
            continue

        for node_name, payload in update.items():
            messages: list[Any] = []
            if isinstance(payload, dict):
                messages = payload.get("messages", [])
            elif hasattr(payload, "messages"):
                messages = payload.messages
            if not isinstance(messages, list):
                messages = [messages]

            for message in messages:
                tool_calls = getattr(message, "tool_calls", None)
                if tool_calls:
                    for tool_call in tool_calls:
                        yield {
                            "type": "tool_call",
                            "node": node_name,
                            "tool": tool_call.get("name", "unknown"),
                            "input": tool_call.get("args", {}),
                        }
                    continue

                message_type = getattr(message, "type", "")
                content = getattr(message, "content", "")
                if message_type == "tool":
                    yield {
                        "type": "tool_result",
                        "node": node_name,
                        "tool": getattr(message, "name", "unknown"),
                        "output": content,
                    }
                    continue

                text = _message_text(content)
                if text:
                    final_content = text
                    yield {
                        "type": "model",
                        "node": node_name,
                        "text": text,
                    }

    yield {
        "type": "final",
        "text": final_content or "The model did not return a response.",
    }


def _message_text(content: Any) -> str:
    """Normalize common LangChain text content shapes."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        text_parts = [
            part.get("text", "")
            if isinstance(part, dict)
            else str(part)
            for part in content
        ]
        return "\n".join(part for part in text_parts if part)
    return str(content)
