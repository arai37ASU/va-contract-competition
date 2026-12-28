"""Statistical questions that a rate alone cannot answer.

Each model compares like with like: the same kind of product, award size and year.
Standard errors are clustered by contracting office, because awards from one office
share staff, habits and supplier lists, so they are not independent.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

MIN_AWARDS_FOR_PRODUCT_GROUP = 100
SET_ASIDE_GROUPS = ["No set-aside", "SDVOSB", "Veteran-owned", "Small business"]
GROWTH_THRESHOLD = 0.10
# Column suffix -> z value. Kept in the mart so the limits Tableau draws can be checked.
FUNNEL_Z = {"95": 1.96, "998": 3.09}


@dataclass(frozen=True)
class OddsRatio:
    value: float
    low: float
    high: float
    p_value: float


def prepare_awards(awards: pd.DataFrame) -> pd.DataFrame:
    """Add model columns. Rare product groups are pooled so the model can estimate them."""
    counts = awards["psc_group"].map(awards["psc_group"].value_counts())
    return awards.assign(
        one_offer=awards["is_one_offer"].astype(int),
        year=awards["base_fiscal_year"].astype(str),
        product=awards["psc_group"].where(counts >= MIN_AWARDS_FOR_PRODUCT_GROUP, "other"),
    )


def _odds_ratio(fitted, term: str) -> OddsRatio:
    low, high = np.exp(fitted.conf_int().loc[term])
    return OddsRatio(float(np.exp(fitted.params[term])), float(low), float(high), float(fitted.pvalues[term]))


def _fit(formula: str, data: pd.DataFrame):
    groups = pd.factorize(data["office_code"])[0]
    return smf.logit(formula, data=data).fit(
        disp=0, maxiter=200, cov_type="cluster", cov_kwds={"groups": groups}
    )


def set_aside_effect(awards: pd.DataFrame) -> tuple[OddsRatio, float, float]:
    """Odds of one offer under an SDVOSB set-aside against none, with adjusted rates.

    This is an association. Whether to set aside depends on how many firms the buyer
    expects, so unrestricted awards may simply be thinner markets to begin with.
    """
    data = prepare_awards(awards[awards["set_aside_group"].isin(SET_ASIDE_GROUPS)])
    formula = "one_offer ~ C(set_aside_group, Treatment('No set-aside')) + C(size_band) + C(year) + C(product)"
    fitted = _fit(formula, data)
    term = "C(set_aside_group, Treatment('No set-aside'))[T.SDVOSB]"
    rate_without = float(fitted.predict(data.assign(set_aside_group="No set-aside")).mean())
    rate_with = float(fitted.predict(data.assign(set_aside_group="SDVOSB")).mean())
    return _odds_ratio(fitted, term), rate_without, rate_with


def value_growth_effect(awards: pd.DataFrame, data_end: str) -> OddsRatio:
    """Are one-offer awards likelier to grow by over 10% after award?

    Only finished awards are compared, because a running award has not had its
    full chance to grow.
    """
    finished = prepare_awards(awards[awards["latest_end_date"] <= pd.Timestamp(data_end)])
    finished = finished.assign(
        grew=(finished["value_change"] / finished["initial_value"] > GROWTH_THRESHOLD).astype(int),
        set_aside=finished["set_aside_group"].where(finished["set_aside_group"].isin(SET_ASIDE_GROUPS), "Other"),
    )
    fitted = _fit("grew ~ one_offer + C(set_aside) + C(size_band) + C(year) + C(product)", finished)
    return _odds_ratio(fitted, "one_offer")


def office_comparison(awards: pd.DataFrame) -> pd.DataFrame:
    """Each office's one-offer rate against what its own mix of work would predict.

    The model deliberately leaves out the office. An observed-to-expected ratio above
    1 means more one-offer awards than offices buying the same things typically get.
    Funnel limits widen for small offices, so random noise is not read as a signal.
    """
    data = prepare_awards(awards).assign(
        set_aside=lambda rows: rows["set_aside_group"].where(rows["set_aside_group"].isin(SET_ASIDE_GROUPS), "Other")
    )
    fitted = _fit("one_offer ~ C(set_aside) + C(size_band) + C(year) + C(product)", data)
    data = data.assign(expected=fitted.predict(data))
    offices = data.groupby("office_code").agg(
        office_name=("office_name", "first"),
        awards=("one_offer", "size"),
        one_offer_awards=("one_offer", "sum"),
        expected_one_offer=("expected", "sum"),
        no_set_aside_share=("set_aside", lambda values: (values == "No set-aside").mean()),
    )
    overall = data["one_offer"].mean()
    offices = offices.assign(
        one_offer_rate=offices["one_offer_awards"] / offices["awards"],
        expected_rate=offices["expected_one_offer"] / offices["awards"],
        observed_to_expected=offices["one_offer_awards"] / offices["expected_one_offer"],
    )
    # Limits on an observed-to-expected ratio, using the normal approximation to the binomial.
    standard_error = np.sqrt(overall * (1 - overall) / offices["awards"]) / overall
    for label, z_value in FUNNEL_Z.items():
        offices[f"lower_{label}"] = 1 - z_value * standard_error
        offices[f"upper_{label}"] = 1 + z_value * standard_error
    return offices.reset_index().sort_values("observed_to_expected", ascending=False, ignore_index=True)
