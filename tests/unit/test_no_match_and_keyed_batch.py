"""
Single-lookup no-match parity with batch, and keyed batch requests.
"""

import json

import httpx
import pytest

from geocodio.exceptions import InvalidRequestError
from geocodio.models import GeocodingResponse

NO_MATCH_BODY = {
    "error": "Could not geocode address. No matches found.",
    "reference": "https://www.geocod.io/geocodio-422-unprocessable-entity/",
}

MATCH = {
    "address_components": {"number": "1109", "city": "Arlington"},
    "formatted_address": "1109 N Highland St, Arlington, VA 22201",
    "location": {"lat": 38.886672, "lng": -77.094735},
    "accuracy": 1,
    "accuracy_type": "rooftop",
    "source": "Arlington",
}


# ──────────────────────────────────────────────────────────────────────────────
# Single lookup, no match
# ──────────────────────────────────────────────────────────────────────────────


def test_single_geocode_no_match_returns_unmatched_result(client, httpx_mock):
    query = "qwertyuiop asdfghjkl zxcvbnm"
    httpx_mock.add_response(
        url=httpx.URL("https://api.test/v2.2/geocode", params={"q": query}),
        status_code=422,
        json=NO_MATCH_BODY,
        headers={"X-RateLimit-Limit": "1000", "X-RateLimit-Remaining": "998"},
    )

    response = client.geocode(query)

    assert len(response.results) == 1
    result = response.results[0]
    assert result.matched is False
    assert result.location is None
    assert result.query == query
    assert result.formatted_address == ""
    assert result.fields is None
    # The API's answer stays available, and so does the rate limit state
    assert response.raw == NO_MATCH_BODY
    assert response.rate_limit.remaining == 998
    # A stored no-match rebuilds to the same thing
    assert GeocodingResponse.from_api(response.to_dict(), query=query).results == [
        result
    ]


def test_single_no_match_is_the_same_result_as_in_a_batch(client, httpx_mock):
    query = "qwertyuiop asdfghjkl zxcvbnm"
    httpx_mock.add_response(
        method="GET",
        url=httpx.URL("https://api.test/v2.2/geocode", params={"q": query}),
        status_code=422,
        json=NO_MATCH_BODY,
    )
    httpx_mock.add_response(
        method="POST",
        url="https://api.test/v2.2/geocode",
        json={
            "results": [{"query": query, "response": {**NO_MATCH_BODY, "results": []}}]
        },
    )

    single = client.geocode(query).results[0]
    batch = client.geocode([query]).results[0]

    assert single.matched is False
    assert batch.matched is False
    assert single == batch


def test_single_geocode_empty_results_returns_unmatched_result(client, httpx_mock):
    httpx_mock.add_response(
        url=httpx.URL("https://api.test/v2.2/geocode", params={"q": "nowhere"}),
        json={"results": []},
    )

    response = client.geocode("nowhere")

    assert [r.matched for r in response.results] == [False]
    assert response.results[0].query == "nowhere"


def test_single_reverse_empty_results_returns_unmatched_result(client, httpx_mock):
    httpx_mock.add_response(
        url=httpx.URL("https://api.test/v2.2/reverse", params={"q": "0.0,-140.0"}),
        json={"results": []},
    )

    response = client.reverse((0.0, -140.0))

    assert [r.matched for r in response.results] == [False]
    assert response.results[0].query == "0.0,-140.0"


def test_single_structured_geocode_no_match(client, httpx_mock):
    address = {"street": "qwertyuiop", "city": "asdfghjkl"}
    httpx_mock.add_response(
        url=httpx.URL("https://api.test/v2.2/geocode", params=address),
        status_code=422,
        json=NO_MATCH_BODY,
    )

    result = client.geocode(address).results[0]

    assert result.matched is False
    assert result.query == address


def test_single_match_carries_the_query(client, httpx_mock):
    httpx_mock.add_response(
        url=httpx.URL("https://api.test/v2.2/geocode", params={"q": "1109 N Highland"}),
        json={"results": [MATCH, MATCH]},
    )

    response = client.geocode("1109 N Highland")

    assert [r.matched for r in response.results] == [True, True]
    assert [r.query for r in response.results] == ["1109 N Highland"] * 2


@pytest.mark.parametrize(
    "error",
    [
        "The query parameter is an empty string. Please supply a valid address.",
        'Could not parse coordinate. Please ensure that the "q" parameter is set.',
        "boom",
    ],
)
def test_other_422s_still_raise(client, httpx_mock, error):
    httpx_mock.add_response(
        url=httpx.URL("https://api.test/v2.2/geocode", params={"q": "bad input"}),
        status_code=422,
        json={"error": error},
    )

    with pytest.raises(InvalidRequestError):
        client.geocode("bad input")


def test_non_json_422_still_raises(client, httpx_mock):
    httpx_mock.add_response(
        url=httpx.URL("https://api.test/v2.2/geocode", params={"q": "bad input"}),
        status_code=422,
        text="No matches found",
    )

    with pytest.raises(InvalidRequestError):
        client.geocode("bad input")


def test_batch_level_422_still_raises(client, httpx_mock):
    httpx_mock.add_response(
        method="POST",
        url="https://api.test/v2.2/geocode",
        status_code=422,
        json=NO_MATCH_BODY,
    )

    with pytest.raises(InvalidRequestError):
        client.geocode(["a", "b"])


# ──────────────────────────────────────────────────────────────────────────────
# Keyed batch
# ──────────────────────────────────────────────────────────────────────────────


def keyed_response(addresses: dict) -> dict:
    return {
        "results": {
            key: {
                "query": query,
                "response": (
                    {**NO_MATCH_BODY, "results": []}
                    if key == "nowhere"
                    else {"results": [MATCH, MATCH]}
                ),
            }
            for key, query in addresses.items()
        }
    }


def test_keyed_batch_of_strings(client, httpx_mock):
    addresses = {
        "MyId1": "1109 N Highland St, Arlington VA",
        "nowhere": "qwertyuiop asdfghjkl zxcvbnm",
        "MyId3": "525 University Ave, Toronto, ON, Canada",
    }
    httpx_mock.add_response(
        method="POST",
        url="https://api.test/v2.2/geocode",
        json=keyed_response(addresses),
    )

    response = client.geocode(addresses)

    # The API takes the keyed object as is
    request = httpx_mock.get_requests()[0]
    assert json.loads(request.content) == addresses

    assert [r.key for r in response.results] == ["MyId1", "nowhere", "MyId3"]
    assert [r.query for r in response.results] == list(addresses.values())
    assert [r.matched for r in response.results] == [True, False, True]
    assert response.results[0].formatted_address == MATCH["formatted_address"]
    by_key = {r.key: r for r in response.results}
    assert by_key["MyId3"].location.lat == 38.886672


def test_keyed_batch_of_structured_and_mixed_addresses(client, httpx_mock):
    addresses = {
        "a": {"street": "1109 N Highland St", "city": "Arlington", "state": "VA"},
        "b": "525 University Ave, Toronto, ON, Canada",
    }
    httpx_mock.add_response(
        method="POST",
        url="https://api.test/v2.2/geocode?fields=cd",
        json=keyed_response(addresses),
    )

    response = client.geocode(addresses, fields=["cd"])

    request = httpx_mock.get_requests()[0]
    assert json.loads(request.content) == addresses
    assert [r.key for r in response.results] == ["a", "b"]
    assert response.results[0].query == addresses["a"]


def test_keyed_batch_with_non_string_keys(client, httpx_mock):
    httpx_mock.add_response(
        method="POST",
        url="https://api.test/v2.2/geocode",
        json=keyed_response({"1": "first address", "2": "second address"}),
    )

    response = client.geocode({1: "first address", 2: "second address"})

    request = httpx_mock.get_requests()[0]
    assert json.loads(request.content) == {
        "1": "first address",
        "2": "second address",
    }
    assert [r.key for r in response.results] == ["1", "2"]


def test_structured_address_is_still_a_single_lookup(client, httpx_mock):
    address = {
        "street": "1109 N Highland St",
        "city": "Arlington",
        "state": "VA",
        "postal_code": "22201",
        "country": "US",
    }
    httpx_mock.add_response(
        method="GET",
        url=httpx.URL("https://api.test/v2.2/geocode", params=address),
        json={"results": [MATCH]},
    )

    response = client.geocode(address)

    assert response.results[0].matched is True
    assert response.results[0].key is None


def test_unkeyed_batch_results_have_no_key(client, httpx_mock):
    httpx_mock.add_response(
        method="POST",
        url="https://api.test/v2.2/geocode",
        json={"results": [{"query": "a", "response": {"results": [MATCH]}}]},
    )

    assert client.geocode(["a"]).results[0].key is None
