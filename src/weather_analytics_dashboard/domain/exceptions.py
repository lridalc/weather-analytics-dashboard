"""Domain-specific exceptions."""


class DomainError(Exception):
    """Base class for all domain exceptions.

    This allows catching any domain-specific error with a single except clause.
    """


class ProviderError(DomainError):
    """Base class for errors of the data provider, in any of its APIs.

    One family for the weather and the geocoding APIs: the domain only sees the
    provider, and the geocoding is a step inside it.

    Infrastructure adapters should raise specific subclasses for this exception when
    internal API calls fail.
    """


class ProviderUnavailableError(ProviderError):
    """Raised when the provider is temporarily unavailable.

    This includes network timeouts, 5xx responses, and retry exhaustion.
    Infrastructure adapters should raise this after retries are exhausted.
    """

    def __init__(self, details: str = "Service temporarily unavailable") -> None:
        """Initialize the error.

        Args:
            details: What failed, for the logs; never shown to the user.
        """
        super().__init__(details)


class ProviderRateLimitError(ProviderError):
    """Raised when the provider rate limit has been exceeded."""

    def __init__(self, details: str = "Rate limit exceeded") -> None:
        """Initialize the error.

        Args:
            details: What failed, for the logs; never shown to the user.
        """
        super().__init__(details)


class ProviderInvalidRequestError(ProviderError):
    """Raised when the request to the provider is malformed.

    This includes 4xx errors other than location not found (e.g., unsupported or
    missing parameters). Unlike provider unavailable, retrying will not help.
    """

    def __init__(self, details: str = "Invalid request") -> None:
        """Initialize the error.

        Args:
            details: What failed, for the logs; never shown to the user.
        """
        super().__init__(details)


class ProviderInvalidResponseError(ProviderError):
    """Raised when the provider response cannot be understood.

    This includes non-JSON bodies and payloads without the expected fields. It may
    mean the provider changed its format, so the adapter should be reviewed.
    """

    def __init__(self, details: str = "Invalid provider response") -> None:
        """Initialize the error.

        Args:
            details: What failed, for the logs; never shown to the user.
        """
        super().__init__(details)


class LocationNotFoundError(ProviderError):
    """Raised when a location was not found.

    This is a domain exception. Infrastructure adapters should catch provider-specific
    errors and convert them to this domain exception.
    """

    def __init__(self, location: str) -> None:
        """Initialize the error.

        Args:
            location: The location as requested, kept for the user message.
        """
        self.location = location
        super().__init__(f"Location not found: {location}")


class HistoryStorageError(DomainError):
    """Raised when the history cannot be saved or read.

    Infrastructure adapters should wrap the errors of their storage in this one.
    It is not a provider error: no provider is involved, and retrying the
    provider would not help.
    """

    def __init__(self, details: str = "History storage failed") -> None:
        """Initialize the error.

        Args:
            details: What failed, for the logs; never shown to the user.
        """
        super().__init__(details)

    @property
    def root_cause(self) -> BaseException:
        """The error at the bottom of the chain, or this one if nothing caused it.

        It is the storage's own error (for example, a file that cannot be opened),
        which says what to fix in one line.
        """
        cause: BaseException = self
        while cause.__cause__ is not None:
            cause = cause.__cause__
        return cause
