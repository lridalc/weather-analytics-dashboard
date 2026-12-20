"""Entry point for the 'weather' command (also python -m weather_analytics_dashboard).

Hands the CLI bootstrap(), so each command builds its container after its arguments
are validated. Settings are not checked here, unlike main.py: --help must work even
with an invalid configuration.
"""

from weather_analytics_dashboard.bootstrap import bootstrap
from weather_analytics_dashboard.presentation.cli.main import cli


def main() -> None:
    """Run the CLI with the container built by bootstrap()."""
    cli(obj=bootstrap)


if __name__ == "__main__":
    main()
