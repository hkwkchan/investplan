import json
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).resolve().parents[1] / "src" / "ui" / "web.py"
CHAT_APP_PATH = (
    Path(__file__).resolve().parents[1] / "src" / "ui" / "chat.py"
)


class DCAPageTests(unittest.TestCase):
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
        self.assertEqual(metrics[0].value, "800.00")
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
        self.assertEqual(app.tabs[1].get("metric")[0].value, "1.00M")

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
        self.assertEqual(app.tabs[1].get("metric")[0].value, "0.00")
        self.assertEqual(app.tabs[0].get("metric")[0].value, "0.00")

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
