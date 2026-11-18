"""Statistical code is tested on simulated awards where the true answer is known."""

import numpy as np
import pandas as pd
import pytest

from vacontracts import analysis


def simulated_awards(offices=20, per_office=400, set_aside_odds=0.25, growth_odds=1.0, seed=1):
    rng = np.random.default_rng(seed)
    size = offices * per_office
    set_aside = rng.choice(["No set-aside", "SDVOSB"], size)
    product = rng.choice(["65", "70", "J0", "R4"], size)
    base_odds = np.select([product == "65", product == "70"], [1.5, 1.0], 0.5)
    odds = base_odds * np.where(set_aside == "SDVOSB", set_aside_odds, 1.0)
    one_offer = rng.random(size) < odds / (1 + odds)
    grew = rng.random(size) < (0.1 * growth_odds ** one_offer) / (1 + 0.1 * growth_odds ** one_offer)
    return pd.DataFrame(
        {
            "is_one_offer": one_offer,
            "office_code": np.repeat([f"O{number}" for number in range(offices)], per_office),
            "office_name": np.repeat([f"Office {number}" for number in range(offices)], per_office),
            "psc_group": product,
            "set_aside_group": set_aside,
            "size_band": rng.choice(["1. Under $25K", "2. $25K to $250K"], size),
            "base_fiscal_year": rng.choice([2024, 2025], size),
            "initial_value": 100.0,
            "value_change": np.where(grew, 50.0, 0.0),
            "latest_end_date": pd.Timestamp("2024-06-01"),
        }
    )


def test_set_aside_effect_recovers_the_true_odds_ratio():
    effect, rate_without, rate_with = analysis.set_aside_effect(simulated_awards(set_aside_odds=0.25))
    assert effect.low < 0.25 < effect.high
    assert rate_with < rate_without


def test_set_aside_effect_finds_nothing_when_there_is_nothing():
    effect, _, _ = analysis.set_aside_effect(simulated_awards(set_aside_odds=1.0))
    assert effect.low < 1 < effect.high


def test_value_growth_recovers_a_real_effect():
    effect = analysis.value_growth_effect(simulated_awards(growth_odds=3.0), "2025-09-30")
    assert effect.low > 1.5


def test_value_growth_finds_no_effect_when_none_exists():
    effect = analysis.value_growth_effect(simulated_awards(growth_odds=1.0), "2025-09-30")
    assert effect.low < 1 < effect.high


def test_value_growth_ignores_awards_still_running():
    awards = simulated_awards(growth_odds=1.0)
    awards.loc[awards.index[:len(awards) // 2], "latest_end_date"] = pd.Timestamp("2030-01-01")
    assert analysis.value_growth_effect(awards, "2025-09-30").value == pytest.approx(1, abs=0.5)


def test_office_comparison_adjusts_for_what_an_office_buys():
    awards = simulated_awards(set_aside_odds=0.25)
    # This office never sets aside, so its raw rate is high, but it behaves like any
    # other office would on the same work and should not be flagged.
    is_office = awards["office_code"] == "O0"
    product_odds = np.select(
        [awards["psc_group"] == "65", awards["psc_group"] == "70"], [1.5, 1.0], 0.5
    )
    rolls = np.random.default_rng(2).random(len(awards))
    awards.loc[is_office, "set_aside_group"] = "No set-aside"
    awards.loc[is_office, "is_one_offer"] = (rolls < product_odds / (1 + product_odds))[is_office]

    offices = analysis.office_comparison(awards).set_index("office_code")
    assert offices.at["O0", "one_offer_rate"] > offices["one_offer_rate"].median()
    assert offices.at["O0", "observed_to_expected"] == pytest.approx(1, abs=0.1)


def test_funnel_limits_narrow_as_offices_get_larger():
    large = simulated_awards(offices=2, per_office=2000)
    small = simulated_awards(offices=2, per_office=100)
    assert (
        analysis.office_comparison(large)["upper_95%"].iloc[0]
        < analysis.office_comparison(small)["upper_95%"].iloc[0]
    )
