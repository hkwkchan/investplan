import json
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).resolve().parents[1] / "src" / "ui" / "web.py"
CHAT_APP_PATH = (
    Path(__file__).resolve().parents[1] / "src" / "ui" / "chat.py"
)


class DCAPageTests(unittest.TestCase):
    def test_multiple_dca_tool_results_are_kept_in_order(self) -> None:
        from ui.chat import _parse_tool_output

        first_output = {
            "ending_balance": 5000.0,
            "annual_results": [
                {"year": 1, "ending_balance": 2500.0, "total_invested": 2400.0},
            ],
        }
        second_output = {
            "ending_balance": 7000.0,
            "annual_results": [
                {"year": 1, "ending_balance": 3500.0, "total_invested": 3400.0},
            ],
        }
        projections = [
            {
                "tool": "project_dca",
                "input": {"duration_years": 15},
                "result": _parse_tool_output(json.dumps(first_output)),
            },
            {
                "tool": "project_dca",
                "input": {"duration_years": 20},
                "result": _parse_tool_output(json.dumps(second_output)),
            },
        ]

        self.assertEqual(
            [projection["input"]["duration_years"] for projection in projections],
            [15, 20],
        )
        self.assertEqual(
            [projection["result"]["ending_balance"] for projection in projections],
            [5000.0, 7000.0],
        )

    def test_chat_projection_helpers_draw_dca_and_withdrawal_charts(self) -> None:
        from ui.chat import _render_dca_chart, _render_withdrawal_chart

        dca = {
            "annual_results": [
                {"year": 1, "ending_balance": 1120.0, "total_invested": 1100.0},
                {"year": 2, "ending_balance": 2240.0, "total_invested": 2200.0},
            ]
        }
        withdrawal = {
            "annual_results": [
                {
                    "year": 1,
                    "bonds_balance": 400.0,
                    "index_balance": 600.0,
                    "ending_balance": 1000.0,
                },
                {
                    "year": 2,
                    "bonds_balance": 300.0,
                    "index_balance": 500.0,
                    "ending_balance": 800.0,
                },
            ]
        }

        with patch("ui.chat.st.plotly_chart") as plotly_chart:
            _render_dca_chart(dca, {"initial_investment": 100.0})
            dca_figure = plotly_chart.call_args.args[0]
            self.assertEqual(dca_figure.data[0].x, (0, 1, 2))
            self.assertEqual(dca_figure.data[0].y, (100.0, 1120.0, 2240.0))

            _render_withdrawal_chart(
                withdrawal,
                {
                    "initial_balance": 1000.0,
                    "bond_weight": 0.4,
                    "index_weight": 0.6,
                },
            )
            withdrawal_figure = plotly_chart.call_args.args[0]
            self.assertEqual(withdrawal_figure.data[0].y, (400.0, 400.0, 300.0))

    def test_dca_chart_uses_recurring_annual_invested_totals(self) -> None:
        from ui.chat import _render_dca_chart

        dca = {
            "annual_results": [
                {"year": 1, "ending_balance": 61800.0, "total_invested": 600000.0},
                {"year": 2, "ending_balance": 123600.0, "total_invested": 1200000.0},
            ]
        }

        with patch("ui.charts.st.plotly_chart") as plotly_chart:
            _render_dca_chart(
                dca,
                {"initial_investment": 0.0, "recurring_contribution": 50000.0},
            )

            figure = plotly_chart.call_args.args[0]
            self.assertEqual(figure.data[0].y, (0.0, 61800.0, 123600.0))
            self.assertEqual(figure.data[1].y, (0.0, 600000.0, 1200000.0))

    def test_standalone_chat_app_has_no_projection_tabs(self) -> None:
        app = AppTest.from_file(str(CHAT_APP_PATH)).run(timeout=15)

        self.assertFalse(app.exception)
        self.assertEqual(app.title[0].value, "Investment projection chat")
        self.assertEqual(len(app.tabs), 0)
        self.assertEqual(len(app.chat_input), 1)

    def test_standalone_chat_app_prompts_for_model(self) -> None:
        app = AppTest.from_file(str(CHAT_APP_PATH)).run(timeout=15)
        app.text_input[0].set_value("").run(timeout=15)
        app.chat_input[0].set_value(
            "Project DCA for 5000 monthly over 17 years at 7%"
        ).run(timeout=15)

        self.assertFalse(app.exception)
        self.assertIn(
            "Enter a provider-qualified AI model",
            app.markdown[-1].value,
        )
        self.assertEqual(len(app.chat_message), 2)
        app.run(timeout=15)
        self.assertFalse(app.exception)
        self.assertEqual(len(app.chat_message), 2)
        self.assertEqual(
            app.session_state["chat_history"][0]["content"],
            "Project DCA for 5000 monthly over 17 years at 7%",
        )

    def test_both_tabs_place_inputs_and_results_in_30_70_panels(self) -> None:
        app = AppTest.from_file(str(APP_PATH)).run(timeout=15)

        self.assertFalse(app.exception)
        self.assertEqual(len(app.button), 0)
        for tab, input_count, metric_count, has_table in (
            (app.tabs[0], 5, 3, False),
            (app.tabs[1], 6, 2, True),
        ):
            with self.subTest(tab=tab.label):
                inputs, results = tab.get("column")[:2]
                self.assertAlmostEqual(inputs.weight, 0.3)
                self.assertAlmostEqual(results.weight, 0.7)
                self.assertEqual(len(inputs.get("number_input")), input_count)
                self.assertEqual(len(inputs.get("form")), 0)
                self.assertEqual(len(inputs.get("metric")), 0)
                self.assertEqual(len(results.get("form")), 0)
                self.assertEqual(len(results.get("metric")), metric_count)
                self.assertEqual(len(results.get("plotly_chart")), 1)
                self.assertEqual(len(results.get("dataframe")), int(has_table))

    def test_projection_uses_inputs_and_plots_annual_results(self) -> None:
        app = AppTest.from_file(str(APP_PATH)).run()
        app.number_input[0].set_value(1000.0)
        app.number_input[1].set_value(100.0)
        app.number_input[2].set_value(2)
        app.number_input[3].set_value(0.0)
        app.number_input[4].set_value(10.0)
        app.checkbox[0].check()
        app.run()

        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "3.52K")
        self.assertEqual(app.metric[1].value, "3.52K")
        self.assertEqual(app.metric[2].value, "0.00")
        chart = json.loads(app.get("plotly_chart")[0].proto.spec)
        self.assertEqual(chart["data"][0]["x"], [0, 1, 2])
        self.assertEqual(chart["data"][0]["y"], [1000.0, 2200.0, 3520.0])
        self.assertEqual(chart["data"][1]["y"], [1000.0, 2200.0, 3520.0])

    def test_negative_return_shows_loss(self) -> None:
        app = AppTest.from_file(str(APP_PATH)).run()
        app.number_input[0].set_value(1000.0)
        app.number_input[1].set_value(0.0)
        app.number_input[2].set_value(1)
        app.number_input[3].set_value(-100.0)
        app.run()

        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "0.00")
        self.assertEqual(app.metric[2].value, "-1.00K")

    def test_withdrawal_tab_shows_portfolio_results(self) -> None:
        app = AppTest.from_file(str(APP_PATH)).run(timeout=15)
        app.number_input[5].set_value(1000.0)
        app.number_input[6].set_value(2)
        app.number_input[7].set_value(10.0)
        app.number_input[8].set_value(0.0)
        app.number_input[9].set_value(0.0)
        app.number_input[10].set_value(0.0)
        app.slider[0].set_value(50)
        app.selectbox[0].select("Bond-first")
        app.run(timeout=15)
        self.assertFalse(app.exception)
        metrics = app.tabs[1].get("metric")
        self.assertEqual(
            metrics[0].value,
            "800.00",
        )
        self.assertEqual(
            metrics[0].delta,
            "Present Value: 800.00",
        )
        self.assertEqual(metrics[1].value, "200.00")
        self.assertEqual(
            app.success[0].value,
            "All planned withdrawals were funded.",
        )
        chart = json.loads(app.tabs[1].get("plotly_chart")[0].proto.spec)
        self.assertEqual(chart["data"][0]["x"], [0, 1, 2])

    def test_withdrawal_warning_stops_at_unfunded_year(self) -> None:
        app = AppTest.from_file(str(APP_PATH)).run(timeout=15)
        app.number_input[5].set_value(100.0)
        app.number_input[6].set_value(10)
        app.number_input[7].set_value(40.0)
        app.number_input[8].set_value(0.0)
        app.number_input[9].set_value(0.0)
        app.number_input[10].set_value(0.0)
        app.run(timeout=15)

        self.assertFalse(app.exception)
        self.assertEqual(
            app.warning[0].value,
            "The portfolio cannot fund the planned withdrawal in year 3; "
            "the balance is zero.",
        )
        chart = json.loads(app.tabs[1].get("plotly_chart")[0].proto.spec)
        self.assertEqual(chart["data"][0]["x"], [0, 1, 2, 3])
        table = app.tabs[1].get("dataframe")[0].value
        self.assertEqual(len(table), 3)
        self.assertNotIn("Planned withdrawal", table.columns)
        self.assertNotIn("Actual withdrawal", table.columns)
        self.assertIn("Withdrawal", table.columns)
        self.assertIn("(20.00 remaining)", table.iloc[-1]["Withdrawal"])

    def test_large_withdrawal_balance_uses_millions_suffix(self) -> None:
        app = AppTest.from_file(str(APP_PATH)).run(timeout=15)
        app.number_input[5].set_value(1_000_000.0)
        app.number_input[6].set_value(1)
        app.number_input[7].set_value(0.0)
        app.number_input[8].set_value(0.0)
        app.number_input[9].set_value(0.0)
        app.number_input[10].set_value(0.0)
        app.run(timeout=15)

        self.assertFalse(app.exception)
        self.assertEqual(
            app.tabs[1].get("metric")[0].value,
            "1.00M",
        )
        self.assertEqual(
            app.tabs[1].get("metric")[0].delta,
            "Present Value: 1.00M",
        )

    def test_results_update_on_each_input_change(self) -> None:
        app = AppTest.from_file(str(APP_PATH)).run(timeout=15)
        original_withdrawal = app.tabs[1].get("metric")[0].value
        app.number_input[0].set_value(0.0).run(timeout=15)
        self.assertFalse(app.exception)
        self.assertEqual(app.tabs[0].get("metric")[1].value, "120.00K")
        self.assertEqual(app.tabs[1].get("metric")[
                         0].value, original_withdrawal)

        app.number_input[1].set_value(0.0).run(timeout=15)
        self.assertFalse(app.exception)
        self.assertEqual(app.tabs[0].get("metric")[0].value, "0.00")

        app.number_input[5].set_value(0.0).run(timeout=15)
        self.assertFalse(app.exception)
        self.assertEqual(
            app.tabs[1].get("metric")[0].value,
            "0.00",
        )
        self.assertEqual(
            app.tabs[1].get("metric")[0].delta,
            "Present Value: 0.00",
        )
        self.assertEqual(app.tabs[0].get("metric")[0].value, "0.00")

    def test_withdrawal_rate_hint_updates_with_balance_and_rate(self) -> None:
        app = AppTest.from_file(str(APP_PATH)).run(timeout=15)
        withdrawal_rate = app.tabs[1].get("number_input")[2]
        self.assertIn("(~3.33K/month)", withdrawal_rate.label)

        app.tabs[1].get("number_input")[0].set_value(1000.0)
        app.tabs[1].get("number_input")[2].set_value(10.0)
        app.run(timeout=15)

        withdrawal_rate = app.tabs[1].get("number_input")[2]
        self.assertIn("(~8.33/month)", withdrawal_rate.label)

    def test_withdrawal_controls_update_without_submission(self) -> None:
        app = AppTest.from_file(str(APP_PATH)).run(timeout=15)
        app.number_input[5].set_value(1000.0)
        app.number_input[6].set_value(2)
        app.number_input[7].set_value(10.0)
        app.number_input[8].set_value(0.0)
        app.number_input[9].set_value(0.0)
        app.number_input[10].set_value(10.0)
        app.slider[0].set_value(50)
        app.run(timeout=15)
        self.assertEqual(app.tabs[1].get("metric")[1].value, "210.00")
        self.assertEqual(
            app.tabs[1].get("metric")[0].value,
            "790.00",
        )
        self.assertEqual(
            app.tabs[1].get("metric")[0].delta,
            "Present Value: 652.89",
        )

        app.number_input[10].set_value(0.0).run(timeout=15)
        self.assertEqual(app.tabs[1].get("metric")[1].value, "200.00")

        app.selectbox[0].select("Bond-first").run(timeout=15)
        chart = json.loads(app.tabs[1].get("plotly_chart")[0].proto.spec)
        self.assertEqual(chart["data"][0]["y"], [500.0, 400.0, 300.0])

        app.slider[0].set_value(20).run(timeout=15)
        self.assertFalse(app.exception)
        chart = json.loads(app.tabs[1].get("plotly_chart")[0].proto.spec)
        self.assertEqual(chart["data"][0]["y"], [200.0, 100.0, 0.0])


if __name__ == "__main__":
    unittest.main()
