import httpx
import pytest

from geocodio.exceptions import (
    AuthenticationError,
    DefaultHTTPError,
    GeocodioServerError,
    InvalidRequestError,
    RateLimitError,
)


def _add_err(httpx_mock, status_code):
    # this should actually make the request and see and error response
    # but we are mocking it here for testing purposes
    httpx_mock.add_response(
        url=httpx.URL("https://api.test/v2.2/geocode", params={"q": "bad input"}),
        match_headers={"Authorization": "Bearer TEST_KEY"},
        json={"error": "boom"},
        status_code=status_code,
    )


@pytest.mark.parametrize(
    "code,exc",
    [
        (401, AuthenticationError),
        (402, DefaultHTTPError),
        (403, AuthenticationError),
        (404, DefaultHTTPError),
        (413, DefaultHTTPError),
        (422, InvalidRequestError),
        (500, GeocodioServerError),
        (502, GeocodioServerError),
        (503, GeocodioServerError),
    ],
)
def test_error_mapping(client, httpx_mock, code, exc):
    _add_err(httpx_mock, code)
    with pytest.raises(exc):
        client.geocode("bad input")


def test_rate_limit_with_html_body(client, httpx_mock):
    httpx_mock.add_response(status_code=429, text="<html>Too Many Requests</html>")

    with pytest.raises(RateLimitError):
        client.geocode("bad input")
