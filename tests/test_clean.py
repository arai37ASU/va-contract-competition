import pandas as pd
import pytest

from vacontracts.clean import competition_class, set_aside_group, split_vehicle_records, vehicle_group


@pytest.mark.parametrize(
    ("code", "expected"),
    [("A", "Competed"), ("D", "Competed"), ("F", "Competed"), ("C", "Not competed"), ("G", "Not competed")],
)
def test_competition_class(code, expected):
    assert competition_class(pd.Series([code])).iloc[0] == expected


def test_not_competed_under_sap_is_never_counted_as_competed():
    """Code G always reports one offer, so this mistake would inflate the headline rate."""
    assert competition_class(pd.Series(["G"])).iloc[0] != "Competed"


def test_missing_competition_code_is_not_assumed():
    assert competition_class(pd.Series([None, "XYZ"])).tolist() == ["Not reported", "Not reported"]


def test_vehicle_group():
    groups = vehicle_group(
        pd.Series(["DEFINITIVE CONTRACT", "PURCHASE ORDER", "DELIVERY ORDER", "DELIVERY ORDER", "BPA CALL"]),
        pd.Series([None, None, "SINGLE AWARD", "MULTIPLE AWARD", None]),
    )
    assert groups.tolist() == [
        "Standalone award",
        "Standalone award",
        "Order, single-award vehicle",
        "Order, multiple-award vehicle",
        "Order, vehicle not reported",
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("SERVICE DISABLED VETERAN OWNED SMALL BUSINESS SET-ASIDE", "SDVOSB"),
        ("SDVOSB SOLE SOURCE", "Sole source"),
        ("VETERAN SET ASIDE", "Veteran-owned"),
        ("VETERAN SOLE SOURCE", "Sole source"),
        ("SMALL BUSINESS SET ASIDE - TOTAL", "Small business"),
        ("NO SET ASIDE USED.", "No set-aside"),
        ("WOMEN OWNED SMALL BUSINESS", "Other small business"),
        (None, "Not reported"),
    ],
)
def test_set_aside_group(text, expected):
    assert set_aside_group(pd.Series([text], dtype="object")).iloc[0] == expected


def test_vehicle_records_are_separated_from_awards():
    raw = pd.DataFrame({"award_or_idv_flag": ["AWARD", "IDV", "AWARD"], "amount": [1, 2, 3]})
    awards, vehicles = split_vehicle_records(raw)
    assert awards["amount"].tolist() == [1, 3]
    assert vehicles["amount"].tolist() == [2]
