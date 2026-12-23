import copy
import pickle

import httpx
import pytest

from geocodio.exceptions import (
    AuthenticationError,
    DefaultHTTPError,
    GeocodioError,
    GeocodioServerError,
    InvalidRequestError,
    RateLimitError,
)
from geocodio.models import Balance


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


def _error_for(client, httpx_mock, **response):
    httpx_mock.add_response(**response)
    with pytest.raises(GeocodioError) as exc_info:
        client.geocode("bad input")
    return exc_info.value


def test_string_error(client, httpx_mock):
    error = _error_for(
        client,
        httpx_mock,
        status_code=403,
        json={
            "error": "You are out of credits.",
            "code": "credits_exhausted",
            "reference": "https://example.com/docs",
            "resets_at": "2027-01-01T00:00:00+00:00",
            "action_url": "https://example.com/billing",
        },
    )

    assert str(error) == "You are out of credits."
    assert error.detail.message == "You are out of credits."
    assert error.code == error.detail.code == "credits_exhausted"
    assert error.status_code == 403
    assert error.reference == "https://example.com/docs"
    assert error.resets_at == "2027-01-01T00:00:00+00:00"
    assert error.action_url == "https://example.com/billing"
    assert error.detail.errors is None


def test_object_error(client, httpx_mock):
    error = _error_for(
        client,
        httpx_mock,
        status_code=422,
        json={
            "message": "The name field is required.",
            "error": {"name": ["The name field is required."]},
            "code": "validation_failed",
        },
    )

    assert str(error) == "The name field is required."
    assert error.detail.errors == ["The name field is required."]
    assert error.code == "validation_failed"
    assert error.reference is None
    assert error.resets_at is None
    assert error.action_url is None


def test_html_rate_limit_message(client, httpx_mock):
    error = _error_for(
        client, httpx_mock, status_code=429, text="<html>Slow down</html>"
    )

    assert isinstance(error, RateLimitError)
    assert str(error) == "The API returned HTTP 429 Too Many Requests"
    assert error.status_code == 429
    assert error.code is None


@pytest.mark.parametrize("body", [b"", b"[]", b"{}", b'{"error": null}'])
def test_body_without_text(client, httpx_mock, body):
    error = _error_for(client, httpx_mock, status_code=503, content=body)

    assert str(error) == "The API returned HTTP 503 Service Unavailable"


def test_unknown_code_is_passed_through(client, httpx_mock):
    error = _error_for(
        client,
        httpx_mock,
        status_code=409,
        json={"error": "New kind of error.", "code": "something_new"},
    )

    assert error.code == "something_new"


def test_error_pickles_and_copies(client, httpx_mock):
    error = _error_for(
        client,
        httpx_mock,
        status_code=422,
        json={
            "message": "Invalid.",
            "error": {"name": ["Invalid."]},
            "code": "validation_failed",
            "_warnings": ["careful"],
        },
    )

    for clone in (pickle.loads(pickle.dumps(error)), copy.deepcopy(error)):
        assert type(clone) is InvalidRequestError
        assert str(clone) == "Invalid."
        assert clone.detail == error.detail


def test_balance_is_none_without_headers(client, httpx_mock):
    httpx_mock.add_response(json={"results": []})

    client.geocode("1109 N Highland St")

    assert client.balance is None


def test_balance_seen_and_kept(client, httpx_mock):
    httpx_mock.add_response(
        json={"results": []},
        headers={
            "X-Included-Lookups-Remaining": "0",
            "X-Credits-Remaining": "120",
            "X-Usage-Reset": "2027-01-01T00:00:00+00:00",
        },
    )
    httpx_mock.add_response(status_code=403, json={"error": "Out of credits."})

    client.geocode("1109 N Highland St")
    seen = client.balance
    assert seen == Balance(
        included_lookups_remaining=0,
        credits_remaining=120,
        usage_reset="2027-01-01T00:00:00+00:00",
    )

    with pytest.raises(AuthenticationError):
        client.geocode("1109 N Highland St")
    assert client.balance == seen


def test_balance_is_replaced_as_a_whole_by_an_error_response(client, httpx_mock):
    httpx_mock.add_response(
        json={"results": []}, headers={"X-Credits-Remaining": "120"}
    )
    httpx_mock.add_response(
        status_code=422,
        json={"error": "Invalid."},
        headers={"X-Usage-Limit-Remaining": "5"},
    )

    client.geocode("1109 N Highland St")
    with pytest.raises(InvalidRequestError):
        client.geocode("")

    assert client.balance == Balance(usage_limit_remaining=5)
