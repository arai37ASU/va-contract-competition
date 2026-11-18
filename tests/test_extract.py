from unittest.mock import Mock

import pytest
import requests

from vacontracts import extract


def test_archive_file_name_pins_the_snapshot(monkeypatch):
    monkeypatch.setattr(extract, "ARCHIVE_SNAPSHOT", "20261006")
    assert extract.archive_file_name(2024) == "FY2024_036_Contracts_Full_20261006.zip"


def published_response():
    payload = {"results": [{"category": "grants", "aggregated_amount": 1.0}, {"category": "contracts", "aggregated_amount": 2.5}]}
    return Mock(raise_for_status=Mock(), json=Mock(return_value=payload))


def test_published_total_survives_a_brief_outage(monkeypatch):
    responses = iter([requests.ConnectTimeout("down"), published_response()])

    def fake_get(*_args, **_kwargs):
        response = next(responses)
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(extract.requests, "get", fake_get)
    monkeypatch.setattr(extract.time, "sleep", lambda _seconds: None)
    assert extract.published_contract_total(2024) == 2.5


def test_published_total_gives_up_with_a_clear_error(monkeypatch):
    def always_down(*_args, **_kwargs):
        raise requests.ConnectTimeout("down")

    monkeypatch.setattr(extract.requests, "get", always_down)
    monkeypatch.setattr(extract.time, "sleep", lambda _seconds: None)
    with pytest.raises(extract.ExtractError):
        extract.published_contract_total(2024)
