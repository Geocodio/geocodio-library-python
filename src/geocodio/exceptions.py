"""
src/geocodio/exceptions.py
Structured exception hierarchy for the Geocodio Python client.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Union

# ──────────────────────────────────────────────────────────────────────────────
# Data container
# ──────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class GeocodioErrorDetail:
    """
    A typed record returned by Geocodio on errors.
    """

    message: str
    code: Optional[str] = None  # the API's error code, e.g. "credits_exhausted"
    errors: Optional[List[str]] = None  # field‑specific validation messages
    warnings: List[str] = field(default_factory=list)  # from ``_warnings``
    status_code: Optional[int] = None  # HTTP status
    reference: Optional[str] = None  # documentation URL
    resets_at: Optional[str] = None  # ISO 8601, when the block lifts
    action_url: Optional[str] = None  # dashboard page that resolves the error


# ──────────────────────────────────────────────────────────────────────────────
# Base + specific exceptions
# ──────────────────────────────────────────────────────────────────────────────


class GeocodioError(Exception):
    """Root of the library’s exception hierarchy."""

    def __init__(
        self,
        detail: Union[str, GeocodioErrorDetail],
        warnings: Optional[List[str]] = None,
    ):
        if isinstance(detail, str):
            self.detail = GeocodioErrorDetail(
                message=detail, warnings=list(warnings or [])
            )
        else:
            self.detail = detail
        super().__init__(self.detail.message)

    @property
    def warnings(self) -> List[str]:
        """
        Non-fatal advisories the API returned alongside the error.

        The API appends a ``_warnings`` key to error responses just as it does
        to successful ones, e.g. to point out a misspelled field name in a
        request that failed for an unrelated reason.
        """
        return self.detail.warnings

    @property
    def code(self) -> Optional[str]:
        """The API's error code, passed through as sent."""
        return self.detail.code

    @property
    def status_code(self) -> Optional[int]:
        return self.detail.status_code

    @property
    def reference(self) -> Optional[str]:
        return self.detail.reference

    @property
    def resets_at(self) -> Optional[str]:
        return self.detail.resets_at

    @property
    def action_url(self) -> Optional[str]:
        return self.detail.action_url

    def __str__(self) -> str:  # prettier default printing
        return self.detail.message


class BadRequestError(GeocodioError):
    """400 Bad Request – invalid input / validation failure."""


class InvalidRequestError(GeocodioError):
    """422 Unprocessable Entity – invalid input / validation failure."""


class AuthenticationError(GeocodioError):
    """401/403 – missing or incorrect API key, or insufficient permissions."""


class RateLimitError(GeocodioError):
    """429 Too Many Requests."""


class GeocodioServerError(GeocodioError):
    """5xx – Geocodio internal error."""


class DefaultHTTPError(GeocodioError):
    """Other HTTP error – 4xx or 5xx, but not one of the above."""


__all__ = [
    "GeocodioErrorDetail",
    "GeocodioError",
    "BadRequestError",
    "InvalidRequestError",
    "AuthenticationError",
    "RateLimitError",
    "GeocodioServerError",
    "DefaultHTTPError",
]
