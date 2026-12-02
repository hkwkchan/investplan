import unittest
from math import nan

from investplan import (
    DCAAnnualResult,
    DCARequest,
    project_dca,
)


class ProjectDCATests(unittest.TestCase):
    def test_annual_return_defaults_to_seven_percent(self) -> None:
        request = DCARequest(duration_years=1)

        self.assertEqual(request.annual_return, 0.07)

    def test_recurring_contributions_with_no_growth(self) -> None:
        result = project_dca(
            DCARequest(
                duration_years=1,
                annual_return=0,
                recurring_contribution=100,
            )
        )

        self.assertEqual(result.recurring_contributions, 1200)
        self.assertEqual(result.total_invested, 1200)
        self.assertEqual(result.ending_balance, 1200)
        self.assertEqual(result.ending_balance_pv, 1200)
        self.assertEqual(
            result.annual_results,
            (DCAAnnualResult(1, 1200, 1200, 0, 1200),),
        )

    def test_lump_sum_grows(self) -> None:
        result = project_dca(
            DCARequest(
                duration_years=1,
                annual_return=0.12,
                initial_investment=1000,
            )
        )

        self.assertAlmostEqual(result.ending_balance, 1120)

    def test_inflation_adjusts_monthly_contributions_and_balance(
        self,
    ) -> None:
        result = project_dca(
            DCARequest(
                duration_years=2,
                annual_return=0,
                recurring_contribution=100,
                annual_inflation_rate=0.1,
                inflation_adjust_contributions=True,
            )
        )

        self.assertAlmostEqual(result.recurring_contributions, 2520)
        self.assertAlmostEqual(result.ending_balance, 2520)
        self.assertEqual(len(result.annual_results), 2)
        self.assertAlmostEqual(result.annual_results[0].total_invested, 1200)
        self.assertAlmostEqual(result.annual_results[1].total_invested, 2520)
        self.assertAlmostEqual(
            result.annual_results[0].ending_balance_pv,
            1200 / 1.1,
        )
        self.assertAlmostEqual(
            result.annual_results[1].ending_balance_pv,
            2520 / 1.1 ** 2,
        )
        self.assertAlmostEqual(result.ending_balance_pv, 2520 / 1.1 ** 2)

    def test_annual_results_include_balances_and_gains(self) -> None:
        result = project_dca(
            DCARequest(
                duration_years=10,
                annual_return=0.07,
                recurring_contribution=500,
            )
        )

        self.assertEqual(
            tuple(annual.year for annual in result.annual_results),
            tuple(range(1, 11)),
        )
        for annual in result.annual_results:
            self.assertEqual(annual.total_invested, annual.year * 6000)
            self.assertAlmostEqual(
                annual.investment_gain,
                annual.ending_balance - annual.total_invested,
            )

        self.assertEqual(
            result.annual_results[-1].total_invested, result.total_invested)
        self.assertAlmostEqual(
            result.annual_results[-1].ending_balance, result.ending_balance)

    def test_invalid_inputs_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            DCARequest(duration_years=0, annual_return=0)
        with self.assertRaises(ValueError):
            DCARequest(duration_years=1, annual_return=nan)
        with self.assertRaises(ValueError):
            DCARequest(duration_years=1, annual_return=0,
                       recurring_contribution=True)


if __name__ == "__main__":
    unittest.main()
