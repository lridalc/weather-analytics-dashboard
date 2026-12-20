"""Entry point for the Weather Analytics Dashboard API.

Validates the settings and creates the FastAPI app, handing it bootstrap() to build
its container when it starts. Run it with uvicorn, one process (see ADR-026).
"""

import sys

from weather_analytics_dashboard.config import ConfigurationError, get_settings

# Validate settings (fail-fast)
try:
    _ = get_settings()
except ConfigurationError:
    sys.exit(1)

from weather_analytics_dashboard.bootstrap import bootstrap
from weather_analytics_dashboard.presentation.api import create_app

# Create the FastAPI application instance
app = create_app(bootstrap)
