import unittest
from unittest.mock import patch

from investplan.agent import (
    InvestmentAgent,
    _create_investment_agent,
    _dca_projection,
    _get_investment_tools,
    _safe_trim,
    _withdrawal_projection,
)


class ChatToolTests(unittest.TestCase):
    def test_safe_trim_returns_recent_context_and_fallback(self) -> None:
        from langchain_core.messages import HumanMessage

        messages = [
            HumanMessage(content="first message"),
            HumanMessage(content="second message"),
        ]
        with patch("builtins.print") as stdout:
            trimmed = _safe_trim(messages)

        self.assertEqual(trimmed, messages)
        stdout.assert_called_once()
        self.assertIn("[chat context]", stdout.call_args.args[0])

    def test_investment_agent_initializes_once_and_reuses_agent(self) -> None:
        class ReusableAgent:
            def stream(self, *args, **kwargs):
                yield {
                    "model": {
                        "messages": [
                            type(
                                "Message",
                                (),
                                {"type": "ai", "content": "Projection complete"},
                            )()
                        ]
                    }
                }

        raw_agent = ReusableAgent()
        with patch(
            "investplan.agent._create_investment_agent",
            return_value=raw_agent,
        ) as create_agent:
            investment_agent = InvestmentAgent(
                model="google_genai:test",
                thread_id="test-thread",
            )
            first_events = list(investment_agent.chat("First prompt"))
            second_events = list(investment_agent.chat("Second prompt"))

        create_agent.assert_called_once_with(
            model="google_genai:test",
            checkpointer=None,
        )
        self.assertEqual(first_events[-1]["text"], "Projection complete")
        self.assertEqual(second_events[-1]["text"], "Projection complete")
        self.assertIs(investment_agent._agent, raw_agent)

    def test_agent_accepts_in_memory_checkpointer(self) -> None:
        checkpointer = object()

        with (
            patch("investplan.agent._get_investment_tools", return_value=[]),
            patch("langchain.agents.create_agent") as create_agent,
        ):
            _create_investment_agent(
                model="google_genai:test",
                checkpointer=checkpointer,
            )

        create_agent.assert_called_once()
        self.assertIs(create_agent.call_args.kwargs["checkpointer"], checkpointer)

    def test_agent_uses_in_memory_checkpointer_by_default(self) -> None:
        with (
            patch("investplan.agent._get_investment_tools", return_value=[]),
            patch(
                "langgraph.checkpoint.memory.InMemorySaver",
            ) as in_memory_saver,
            patch("langchain.agents.create_agent") as create_agent,
        ):
            _create_investment_agent(model="google_genai:test")

        in_memory_saver.assert_called_once_with()
        self.assertIs(
            create_agent.call_args.kwargs["checkpointer"],
            in_memory_saver.return_value,
        )

    def test_chat_sends_only_new_message_with_thread_config(self) -> None:
        class CapturingAgent:
            def stream(self, payload, **kwargs):
                self.payload = payload
                self.kwargs = kwargs
                yield {
                    "model": {
                        "messages": [
                            type(
                                "Message",
                                (),
                                {"type": "ai", "content": "Projection complete"},
                            )()
                        ]
                    }
                }

        agent = CapturingAgent()
        with patch(
            "investplan.agent._create_investment_agent",
            return_value=agent,
        ):
            investment_agent = InvestmentAgent(
                model="google_genai:test",
                thread_id="test-thread",
            )
            list(investment_agent.chat("What about monthly 6000?"))

        self.assertEqual(agent.payload["messages"], [{
            "role": "user",
            "content": "What about monthly 6000?",
        }])
        self.assertEqual(
            agent.kwargs["config"]["configurable"]["thread_id"],
            "test-thread",
        )

    def test_tool_schema_has_no_tuple_array_parameter(self) -> None:
        tools = {tool.name: tool for tool in _get_investment_tools()}
        withdrawal_args = tools["project_withdrawal"].args

        self.assertIn("bond_weight", withdrawal_args)
        self.assertIn("index_weight", withdrawal_args)
        self.assertNotIn("bonds_to_index_ratio", withdrawal_args)

    def test_dca_projection_tool_returns_projection_data(self) -> None:
        result = _dca_projection(
            duration_years=2,
            annual_return=0.0,
            recurring_contribution=100.0,
            initial_investment=1000.0,
        )

        self.assertNotIn("error", result)
        self.assertEqual(result["ending_balance"], 3400.0)
        self.assertEqual(result["total_invested"], 3400.0)
        self.assertEqual(len(result["annual_results"]), 2)

    def test_dca_projection_tool_defaults_to_seven_percent(self) -> None:
        result = _dca_projection(
            duration_years=1,
            recurring_contribution=100.0,
        )

        self.assertNotIn("error", result)
        self.assertAlmostEqual(result["ending_balance"], 1238.03, places=2)

    def test_withdrawal_projection_tool_returns_projection_data(self) -> None:
        result = _withdrawal_projection(
            initial_balance=1000.0,
            annual_withdrawal_rate=0.10,
            duration_years=2,
            annual_bond_return=0.0,
            annual_index_return=0.0,
            bond_weight=0.5,
            index_weight=0.5,
            annual_inflation_rate=0.10,
        )

        self.assertNotIn("error", result)
        self.assertTrue(result["success"])
        self.assertEqual(result["total_withdrawn"], 210.0)
        self.assertEqual(result["ending_balance"], 790.0)
        self.assertAlmostEqual(
            result["ending_balance_pv"],
            790.0 / 1.10 ** 2,
        )

    def test_projection_tools_surface_validation_errors(self) -> None:
        dca_result = _dca_projection(duration_years=0, annual_return=0.07)
        withdrawal_result = _withdrawal_projection(
            initial_balance=-1,
            annual_withdrawal_rate=0.04,
            duration_years=10,
            annual_bond_return=0.03,
            annual_index_return=0.07,
        )

        self.assertIn("error", dca_result)
        self.assertIn("error", withdrawal_result)


if __name__ == "__main__":
    unittest.main()
