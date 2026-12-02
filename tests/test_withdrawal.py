import unittest
from math import nan

from investplan import (
    WithdrawalRequest,
    project_withdrawal,
)


class ProjectWithdrawalTests(unittest.TestCase):
    def test_constant_asset_returns_repeat_for_the_full_duration(self) -> None:
        result = project_withdrawal(
            WithdrawalRequest(
                initial_balance=1000,
                annual_withdrawal_rate=0,
                duration_years=2,
                annual_bond_return=0.1,
                annual_index_return=-0.5,
                bonds_to_index_ratio=(1, 0),
            )
        )

        self.assertAlmostEqual(result.annual_results[0].ending_balance, 1100)
        self.assertAlmostEqual(result.annual_results[1].ending_balance, 1210)

    def test_fixed_withdrawals_adjust_for_inflation(self) -> None:
        result = project_withdrawal(
            WithdrawalRequest(
                initial_balance=1000,
                annual_withdrawal_rate=0.1,
                duration_years=2,
                annual_bond_return=0,
                annual_index_return=0,
                bonds_to_index_ratio=(1, 0),
                annual_inflation_rate=0.1,
            )
        )

        first, second = result.annual_results
        self.assertAlmostEqual(first.requested_withdrawal, 100)
        self.assertAlmostEqual(first.ending_balance, 900)
        self.assertAlmostEqual(second.requested_withdrawal, 110)
        self.assertAlmostEqual(second.ending_balance, 790)
        self.assertAlmostEqual(
            first.ending_balance_pv, 900 / 1.1)
        self.assertAlmostEqual(
            second.ending_balance_pv, 790 / 1.1 ** 2)
        self.assertAlmostEqual(
            result.ending_balance_pv, 790 / 1.1 ** 2)
        self.assertAlmostEqual(result.total_withdrawn, 210)
        self.assertTrue(result.success)

    def test_bond_first_spending_preserves_index(self) -> None:
        result = project_withdrawal(
            WithdrawalRequest(
                initial_balance=1000,
                annual_withdrawal_rate=0.2,
                duration_years=1,
                annual_bond_return=0,
                annual_index_return=0,
                bonds_to_index_ratio=(1, 1),
                withdrawal_order="bond_first",
            )
        )

        annual = result.annual_results[0]
        self.assertEqual(annual.withdrawal, 200)
        self.assertEqual(annual.bonds_balance, 300)
        self.assertEqual(annual.index_balance, 500)

    def test_fixed_withdrawals_adjust_for_inflation_after_loss(self) -> None:
        result = project_withdrawal(
            WithdrawalRequest(
                initial_balance=1000,
                annual_withdrawal_rate=0.1,
                duration_years=2,
                annual_bond_return=0,
                annual_index_return=-0.5,
                bonds_to_index_ratio=(0, 1),
                annual_inflation_rate=0.1,
            )
        )

        self.assertEqual(result.annual_results[0].withdrawal, 100)
        self.assertAlmostEqual(
            result.annual_results[1].requested_withdrawal, 110)
        self.assertAlmostEqual(result.annual_results[1].ending_balance, 170)

    def test_withdrawal_at_start_of_year_and_remaining_balance_grows(self) -> None:
        result = project_withdrawal(
            WithdrawalRequest(
                initial_balance=1000,
                annual_withdrawal_rate=0.1,
                duration_years=2,
                annual_bond_return=0.1,
                annual_index_return=0.1,
                bonds_to_index_ratio=(1, 1),
            )
        )

        first, second = result.annual_results
        self.assertAlmostEqual(first.beginning_balance, 1000)
        self.assertAlmostEqual(first.withdrawal, 100)
        self.assertAlmostEqual(first.ending_balance, 990)
        self.assertAlmostEqual(second.beginning_balance, 990)
        self.assertAlmostEqual(second.withdrawal, 100)
        self.assertAlmostEqual(second.ending_balance, 979)

    def test_projection_stops_in_first_unfunded_year(self) -> None:
        for withdrawal_order in ("proportional", "bond_first"):
            with self.subTest(withdrawal_order=withdrawal_order):
                result = project_withdrawal(
                    WithdrawalRequest(
                        initial_balance=100,
                        annual_withdrawal_rate=0.4,
                        duration_years=10,
                        annual_bond_return=0,
                        annual_index_return=0,
                        bonds_to_index_ratio=(1, 2),
                        withdrawal_order=withdrawal_order,
                    )
                )

                self.assertEqual(len(result.annual_results), 3)
                self.assertEqual(result.annual_results[-1].year, 3)
                self.assertAlmostEqual(
                    result.annual_results[-1].withdrawal, 20)
                self.assertEqual(result.annual_results[-1].bonds_balance, 0)
                self.assertEqual(result.annual_results[-1].index_balance, 0)
                self.assertAlmostEqual(result.total_withdrawn, 100)
                self.assertEqual(result.ending_balance, 0)
                self.assertFalse(result.success)

    def test_exact_exhaustion_is_successful_if_funded(self) -> None:
        request = dict(
            initial_balance=100,
            annual_withdrawal_rate=1,
            annual_bond_return=0,
            annual_index_return=0,
            bonds_to_index_ratio=(1, 0),
        )
        result = project_withdrawal(
            WithdrawalRequest(duration_years=1, **request))
        self.assertTrue(result.success)
        self.assertEqual(result.ending_balance, 0)

        result = project_withdrawal(
            WithdrawalRequest(duration_years=3, **request))
        self.assertFalse(result.success)
        self.assertEqual(
            [annual.year for annual in result.annual_results], [1, 2])
        self.assertEqual(result.annual_results[-1].withdrawal, 0)

    def test_no_withdrawal_from_empty_portfolio_is_funded(self) -> None:
        result = project_withdrawal(
            WithdrawalRequest(
                initial_balance=0,
                annual_withdrawal_rate=0.1,
                duration_years=2,
                annual_bond_return=0,
                annual_index_return=0,
            )
        )
        self.assertTrue(result.success)
        self.assertEqual(len(result.annual_results), 2)

    def test_loss_exhausts_portfolio_after_beginning_withdrawal(self) -> None:
        result = project_withdrawal(
            WithdrawalRequest(
                initial_balance=100,
                annual_withdrawal_rate=0.1,
                duration_years=5,
                annual_bond_return=-1,
                annual_index_return=-1,
            )
        )
        self.assertFalse(result.success)
        self.assertEqual(len(result.annual_results), 2)
        self.assertEqual(result.annual_results[0].year, 1)
        self.assertEqual(result.annual_results[0].withdrawal, 10)
        self.assertEqual(result.total_withdrawn, 10)
        self.assertEqual(result.ending_balance, 0)

    def test_invalid_inputs_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            WithdrawalRequest(
                initial_balance=100,
                annual_withdrawal_rate=0.04,
                duration_years=0,
                annual_bond_return=0,
                annual_index_return=0,
            )
        with self.assertRaises(ValueError):
            WithdrawalRequest(
                initial_balance=100,
                annual_withdrawal_rate=nan,
                duration_years=1,
                annual_bond_return=0,
                annual_index_return=0,
            )
        with self.assertRaises(ValueError):
            WithdrawalRequest(
                initial_balance=100,
                annual_withdrawal_rate=0.04,
                duration_years=1,
                annual_bond_return=-1.1,
                annual_index_return=0,
            )


if __name__ == "__main__":
    unittest.main()
