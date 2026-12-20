"""Default configuration constants for Weather Analytics Dashboard."""

from pathlib import Path
from typing import Literal

# Rate limiting defaults
DEFAULT_RATE_LIMIT_RPM = 250  # Safety margin for geocoding with free tier (600 RPM)

# Caching defaults
DEFAULT_CACHE_TTL_WEATHER_SECONDS = 5 * 60
DEFAULT_CACHE_TTL_GEOCODING_SECONDS = 7 * 24 * 60 * 60
DEFAULT_CACHE_MAX_SIZE_WEATHER = 100
DEFAULT_CACHE_MAX_SIZE_GEOCODING = 100

# Resiliency defaults
DEFAULT_REQUEST_TIMEOUT_SECONDS = 10
DEFAULT_RETRY_MAX_ATTEMPTS = 2
DEFAULT_RETRY_INITIAL_WAIT_SECONDS = 1
# More retries only make a user at the terminal or behind the API wait longer.
MAX_RETRY_ATTEMPTS = 5
# Longest wait between attempts, and so the largest initial wait: doubling has no
# end, and past this the user has already given up.
MAX_RETRY_WAIT_SECONDS = 10

# Input validation
# Bounds abusive input; fits the longest real place name with a region (Bangkok's
# ceremonial name is 188 characters).
MAX_LOCATION_LENGTH = 256
# Open-Meteo accepts 0 to 16 forecast days; a forecast of 0 days is empty, so the
# minimum is 1.
MIN_FORECAST_DAYS = 1
MAX_FORECAST_DAYS = 16
DEFAULT_FORECAST_DAYS = 5

# History
# Entries kept per resolved place; the oldest query goes first (FIFO by queried_at).
MAX_HISTORY_ENTRIES_PER_PLACE = 10
# Relative to the working directory, like the .env file.
DEFAULT_HISTORY_DATABASE_PATH = Path("data/history.db")

# Observability defaults
type Environment = Literal["dev", "test", "prod"]
type LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

DEFAULT_ENVIRONMENT: Environment = "dev"
DEFAULT_LOG_LEVEL: LogLevel = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
