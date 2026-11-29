import asyncio
import logging
import re

import click

from weather_analytics_dashboard.bootstrap import bootstrap
from weather_analytics_dashboard.config.constants import MAX_LOCATION_LENGTH
from weather_analytics_dashboard.domain.exceptions import DomainError
from weather_analytics_dashboard.presentation.errors import (
    ErrorCode,
    error_code_for,
    error_message_for,
)

logger = logging.getLogger(__name__)

# 2 is click's own exit code for usage errors; 1 is the usual "general error".
EXIT_CODES: dict[ErrorCode, int] = {
    ErrorCode.INTERNAL_ERROR: 1,
    ErrorCode.INVALID_INPUT: 2,
    ErrorCode.LOCATION_NOT_FOUND: 3,
    ErrorCode.RATE_LIMITED: 4,
    ErrorCode.EXTERNAL_API_ERROR: 5,
}

# Built from EXIT_CODES so the help cannot drift from the table. "\b" stops click
# from rewrapping the list into one line.
_EXIT_CODES_HELP = "\b\nExit codes:\n  0  success\n" + "".join(
    f"  {exit_code}  {code}\n"
    for code, exit_code in sorted(EXIT_CODES.items(), key=lambda item: item[1])
)


def _validate_location(ctx, param, location):
    stripped = location.strip()
    if not 1 <= len(stripped) <= MAX_LOCATION_LENGTH:
        raise click.BadParameter(
            f"must have 1 to {MAX_LOCATION_LENGTH} characters, "
            "not counting surrounding spaces"
        )
    return stripped


def _validate_country_code(ctx, param, country_code):
    if country_code is None:
        return None
    if not re.fullmatch(r"[A-Za-z]{2}", country_code):
        raise click.BadParameter("must be a two-letter ISO-3166-1 code (e.g., ES)")
    return country_code.upper()


# The HTTP client is bound to the event loop that opened its connections, so the
# query and the closing must run in the same asyncio.run.
async def _get_weather(container, location, country_code):
    try:
        return await container.get_current_weather_service.execute(
            location, country_code=country_code
        )
    finally:
        await container.aclose()


def _fail(exc):
    click.echo(f"Error: {error_message_for(exc)}", err=True)
    raise click.exceptions.Exit(EXIT_CODES[error_code_for(exc)])


@click.group(invoke_without_command=True)
@click.pass_context
def cli(ctx):
    """Weather Analytics Dashboard CLI."""
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())
        # Implicit ctx.exit(0)


@cli.command(epilog=_EXIT_CODES_HELP)
@click.argument("location", callback=_validate_location)
@click.option(
    "--country-code",
    callback=_validate_country_code,
    help="Two-letter ISO-3166-1 country code to narrow the search (e.g., ES).",
)
@click.pass_obj
def now(container, location, country_code):
    """Show the current weather for LOCATION."""
    try:
        # Built here, after click has validated the arguments, so a rejected
        # command never opens the HTTP client. Tests hand in a double instead.
        if container is None:
            container = bootstrap()
        weather = asyncio.run(_get_weather(container, location, country_code))
    except DomainError as exc:
        logger.warning("Command failed with %s: %s", type(exc).__name__, exc)
        _fail(exc)
    except Exception as exc:
        logger.exception("Unexpected error while running the command")
        _fail(exc)
    place = weather.resolved_location
    parts = (place.name, place.region, place.country_code)
    click.echo(", ".join(part for part in parts if part))
    click.echo(f"Temperature: {weather.temperature} °C")
    click.echo(f"Time: {weather.timestamp:%Y-%m-%d %H:%M} UTC")
