"""Command line interface: the 'weather' command and its subcommands.

Validates the arguments with the rules shared by every interface, runs the use case
of the container built by bootstrap(), and renders the result on stdout or the error
on stderr with its exit code. It never touches the infrastructure directly.
"""

import asyncio
import logging
from typing import NoReturn

import click

from weather_analytics_dashboard.application import QueryOutcome
from weather_analytics_dashboard.bootstrap import Container, bootstrap
from weather_analytics_dashboard.config import ConfigurationError
from weather_analytics_dashboard.config.constants import (
    DEFAULT_FORECAST_DAYS,
    MAX_FORECAST_DAYS,
    MAX_HISTORY_ENTRIES_PER_PLACE,
    MIN_FORECAST_DAYS,
)
from weather_analytics_dashboard.domain import (
    DailyForecast,
    DomainError,
    ForecastData,
    HistoryEntry,
    ResolvedLocation,
    WeatherData,
)
from weather_analytics_dashboard.presentation.errors import (
    ErrorCode,
    error_code_for,
    error_message_for,
)
from weather_analytics_dashboard.presentation.history import group_by_place
from weather_analytics_dashboard.presentation.validation import (
    InvalidInputError,
    normalize_country_code,
    normalize_days,
    normalize_location,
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

# Forecast table: an ISO date, then temperatures wide enough for a negative value
# with one decimal (-12.3) and a space.
_DATE_COLUMN_WIDTH = len("2026-12-06")
_TEMPERATURE_COLUMN_WIDTH = 6


def _validate_location(
    ctx: click.Context, param: click.Parameter, location: str
) -> str:
    try:
        return normalize_location(location)
    except InvalidInputError as exc:
        raise click.BadParameter(str(exc)) from exc


def _validate_country_code(
    ctx: click.Context, param: click.Parameter, country_code: str | None
) -> str | None:
    if country_code is None:
        return None
    try:
        return normalize_country_code(country_code)
    except InvalidInputError as exc:
        raise click.BadParameter(str(exc)) from exc


def _validate_days(ctx: click.Context, param: click.Parameter, days: str) -> int:
    try:
        return normalize_days(days)
    except InvalidInputError as exc:
        raise click.BadParameter(str(exc)) from exc


# The HTTP client is bound to the event loop that opened its connections, so the
# query and the closing must run in the same asyncio.run.
async def _get_weather(
    container: Container, location: str, country_code: str | None
) -> QueryOutcome[WeatherData]:
    try:
        return await container.get_current_weather_service.execute(
            location, country_code=country_code
        )
    finally:
        await container.aclose()


async def _get_forecast(
    container: Container, location: str, days: int, country_code: str | None
) -> QueryOutcome[ForecastData]:
    try:
        return await container.get_forecast_weather_service.execute(
            location, days, country_code=country_code
        )
    finally:
        await container.aclose()


async def _get_history(
    container: Container, location: str, country_code: str | None
) -> tuple[HistoryEntry, ...]:
    try:
        return await container.get_query_history_service.execute(
            location, country_code=country_code
        )
    finally:
        await container.aclose()


def _format_place(place: ResolvedLocation) -> str:
    parts = (place.name, place.region, place.country_code)
    return ", ".join(part for part in parts if part)


def _format_forecast_table(daily_forecasts: tuple[DailyForecast, ...]) -> list[str]:
    width = _TEMPERATURE_COLUMN_WIDTH
    header = (
        f"{'Date':<{_DATE_COLUMN_WIDTH}}  "
        f"{'Min':>{width}} {'Max':>{width}} {'Avg':>{width}} (°C)"
    )
    rows = [
        f"{day.date}  {day.min_temperature:>{width}.1f} "
        f"{day.max_temperature:>{width}.1f} {day.avg_temperature:>{width}.1f}"
        for day in daily_forecasts
    ]
    return [header, *rows]


def _note_not_saved() -> None:
    # On stderr, like the note on missing days: stdout keeps only the weather.
    click.echo("Note: this query could not be saved to the history.", err=True)


def _log_domain_error(exc: DomainError) -> None:
    """Log a domain error, with its traceback when it becomes INTERNAL_ERROR."""
    if error_code_for(exc) is ErrorCode.INTERNAL_ERROR:
        # The user only gets the generic message: the traceback, with the
        # chained cause, is what is left to find out what failed.
        logger.error(
            "Command failed with %s: %s", type(exc).__name__, exc, exc_info=exc
        )
    else:
        logger.warning("Command failed with %s: %s", type(exc).__name__, exc)


def _fail(exc: Exception) -> NoReturn:
    click.echo(f"Error: {error_message_for(exc)}", err=True)
    raise click.exceptions.Exit(EXIT_CODES[error_code_for(exc)])


@click.group(invoke_without_command=True)
@click.pass_context
def cli(ctx: click.Context) -> None:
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
def now(container: Container | None, location: str, country_code: str | None) -> None:
    """Show the current weather for LOCATION."""
    try:
        # Built here, after click has validated the arguments, so a rejected
        # command never opens the HTTP client. Tests hand in a double instead.
        if container is None:
            container = bootstrap()
        outcome = asyncio.run(_get_weather(container, location, country_code))
    except DomainError as exc:
        _log_domain_error(exc)
        _fail(exc)
    except ConfigurationError as exc:
        # get_settings() has already logged what is wrong; a traceback adds nothing.
        _fail(exc)
    except Exception as exc:
        logger.exception("Unexpected error while running the command")
        _fail(exc)
    weather = outcome.result
    click.echo(_format_place(weather.resolved_location))
    click.echo(f"Temperature: {weather.temperature} °C")
    click.echo(f"Time: {weather.timestamp:%Y-%m-%d %H:%M} UTC")
    if not outcome.saved:
        _note_not_saved()


@cli.command(epilog=_EXIT_CODES_HELP)
@click.argument("location", callback=_validate_location)
@click.option(
    "--days",
    # Read as text so that _validate_days, not click, rejects "abc" with the shared
    # message; the help still says what to type.
    type=str,
    metavar="INTEGER",
    default=str(DEFAULT_FORECAST_DAYS),
    show_default=True,
    callback=_validate_days,
    help=f"Number of days to forecast, from {MIN_FORECAST_DAYS} to "
    f"{MAX_FORECAST_DAYS}, starting today.",
)
@click.option(
    "--country-code",
    callback=_validate_country_code,
    help="Two-letter ISO-3166-1 country code to narrow the search (e.g., ES).",
)
@click.pass_obj
def forecast(
    container: Container | None, location: str, days: int, country_code: str | None
) -> None:
    """Show the daily forecast for LOCATION."""
    try:
        # Built here, after click has validated the arguments, so a rejected
        # command never opens the HTTP client. Tests hand in a double instead.
        if container is None:
            container = bootstrap()
        outcome = asyncio.run(_get_forecast(container, location, days, country_code))
    except DomainError as exc:
        _log_domain_error(exc)
        _fail(exc)
    except ConfigurationError as exc:
        # get_settings() has already logged what is wrong; a traceback adds nothing.
        _fail(exc)
    except Exception as exc:
        logger.exception("Unexpected error while running the command")
        _fail(exc)
    result = outcome.result
    click.echo(_format_place(result.resolved_location))
    for line in _format_forecast_table(result.daily_forecasts):
        click.echo(line)
    # On stderr, so the table on stdout stays clean when redirected (ADR-030).
    if len(result.daily_forecasts) < days:
        click.echo(
            f"Note: {len(result.daily_forecasts)} of the {days} days requested are "
            "shown; the provider has no data for the rest yet.",
            err=True,
        )
    if not outcome.saved:
        _note_not_saved()


@cli.command(
    # Given here and not taken from the docstring, so that it reads the limit
    # from its constant.
    help="Show the saved queries of every place LOCATION leads to.\n\n"
    f"Up to {MAX_HISTORY_ENTRIES_PER_PLACE} per place, grouped by place found.",
    epilog=_EXIT_CODES_HELP,
)
@click.argument("location", callback=_validate_location)
@click.option(
    "--country-code",
    callback=_validate_country_code,
    help="Two-letter ISO-3166-1 country code to narrow the search (e.g., ES).",
)
@click.pass_obj
def history(
    container: Container | None, location: str, country_code: str | None
) -> None:
    """Show the saved queries of every place LOCATION leads to, grouped by place."""
    try:
        # Built here, after click has validated the arguments, so a rejected
        # command never opens the HTTP client. Tests hand in a double instead.
        if container is None:
            container = bootstrap()
        entries = asyncio.run(_get_history(container, location, country_code))
    except DomainError as exc:
        _log_domain_error(exc)
        _fail(exc)
    except ConfigurationError as exc:
        # get_settings() has already logged what is wrong; a traceback adds nothing.
        _fail(exc)
    except Exception as exc:
        logger.exception("Unexpected error while running the command")
        _fail(exc)
    if not entries:
        click.echo(f"No saved queries found for '{location}'.")
        return
    for index, place in enumerate(group_by_place(entries)):
        if index > 0:
            click.echo()
        click.echo(_format_place(place.resolved_location))
        click.echo(f"{'Queried at (UTC)':<16}  {'Type':<8}  Result")
        for entry in place.entries:
            result = entry.result
            if isinstance(result, WeatherData):
                query_type = "current"
                summary = (
                    f"{result.temperature} °C at {result.timestamp:%Y-%m-%d %H:%M} UTC"
                )
            else:
                days = result.daily_forecasts
                query_type = "forecast"
                first, last = days[0].date, days[-1].date
                summary = (
                    f"1 day, {first}"
                    if len(days) == 1
                    else f"{len(days)} days, {first} to {last}"
                )
            click.echo(f"{entry.queried_at:%Y-%m-%d %H:%M}  {query_type:<8}  {summary}")
