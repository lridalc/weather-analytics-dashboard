"""The 'weather' entry point hands the CLI the composition root.

Run in-process with the network mocked: the smoke test only checks that the
installed script starts, not that a command reaches the wired container.
"""

import sys

import pytest

from weather_analytics_dashboard.__main__ import main


def test_a_command_runs_through_the_container_built_by_bootstrap(
    monkeypatch, capsys, httpx_mock
):
    httpx_mock.add_response(
        json={
            "results": [
                {
                    "name": "Atlantis",
                    "latitude": 26.59,
                    "longitude": -80.05,
                    "admin1": "Florida",
                    "country_code": "US",
                }
            ]
        }
    )
    httpx_mock.add_response(
        json={"current": {"time": "2026-11-29T16:00", "temperature_2m": 20.3}}
    )
    monkeypatch.setattr(sys, "argv", ["weather", "now", "Atlantis"])

    # click ends the program itself, as it does when the script runs.
    with pytest.raises(SystemExit) as exit_info:
        main()

    assert exit_info.value.code == 0
    assert "Temperature: 20.3 °C" in capsys.readouterr().out
