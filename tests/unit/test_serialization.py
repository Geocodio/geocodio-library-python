"""
Pickle / deepcopy round-trips for every model, and rebuilding results from a
stored raw response.
"""

import copy
import dataclasses
import inspect
import json
import pickle

import httpx
import pytest

import geocodio.models as models
from geocodio.models import (
    AddressComponents,
    GeocodingResponse,
    GeocodingResult,
    GeocodioFields,
    ListResponse,
    Location,
    RateLimit,
    Timezone,
)

NO_MATCH_BODY = {
    "error": "Could not geocode address. No matches found.",
    "reference": "https://www.geocod.io/geocodio-422-unprocessable-entity/",
}


def full_result() -> dict:
    """A single result carrying every append the models map."""
    return {
        "stable_address_key": "gcod_usndjrg9xn28uz888u3fkm6yusrdg",
        "address_components": {
            "number": "1109",
            "predirectional": "N",
            "street": "Highland",
            "suffix": "St",
            "formatted_street": "N Highland St",
            "city": "Arlington",
            "county": "Arlington County",
            "state_province": "VA",
            "postal_code": "22201",
            "country": "US",
            "something_new": "kept in extras",
        },
        "address_lines": ["1109 N Highland St", "", "Arlington, VA 22201"],
        "formatted_address": "1109 N Highland St, Arlington, VA 22201",
        "location": {"lat": 38.886672, "lng": -77.094735},
        "accuracy": 1,
        "accuracy_type": "rooftop",
        "match_type": "rooftop",
        "source": "Arlington",
        "_warnings": ["a result level warning"],
        "fields": {
            "timezone": {
                "name": "America/New_York",
                "utc_offset": -5,
                "observes_dst": True,
                "abbreviation": "EST",
            },
            "congressional_districts": [
                {"name": "Congressional District 8", "district_number": 8}
            ],
            "state_legislative_districts": {
                "house": [{"name": "House District 2", "district_number": "2"}],
                "senate": [{"name": "Senate District 40", "district_number": "40"}],
            },
            "school_districts": {
                "unified": {"name": "Arlington County Public Schools"}
            },
            "census": {
                "2020": {"census_year": 2020, "full_fips": "510131018012004"},
                "2023": {"census_year": 2023, "tract_code": "101801"},
            },
            "acs": {
                "demographics": {"total_population": 100},
                "economics": {"median_household_income": 1},
                "families": {"total_households": 2},
                "housing": {"total_housing_units": 3},
                "social": {"veterans": 4},
            },
            "zip4": {"plus4": ["2224"], "residential": True},
            "ffiec": {"collection_year": 2025},
            "riding": {
                "code": "35108",
                "name_english": "Toronto Centre",
                "name_french": "Toronto-Centre",
                "ocd_id": "ocd-division/country:ca/ed:35108-2013",
                "year": 2013,
                "source": "Statistics Canada",
            },
            "provriding": {
                "name_english": "Toronto Centre",
                "name_french": "Toronto-Centre",
                "ocd_id": "ocd-division/country:ca/province:on/ed:107",
                "is_upcoming_district": False,
                "source": "Elections Ontario",
            },
            "statcan": {
                "division": {"id": "3520"},
                "consolidated_subdivision": {"id": "3520005"},
                "subdivision": {"id": "3520005"},
                "economic_region": "Toronto",
                "statistical_area": {"code": "535"},
                "cma_ca": {"id": "535"},
                "tract": "5350035.00",
                "population_centre": {"id": "0944"},
                "dissemination_area": {"id": "35204819"},
                "dissemination_block": {"id": "35204819002"},
                "census_year": 2021,
            },
            "uk_westminster": [{"name": "Cities of London and Westminster"}],
            "uk_devolved": [{"name": "Cities of London and Westminster"}],
            "uk_local": [{"name": "St James's"}],
            "a_future_append": {"anything": [1, 2, 3]},
        },
    }


def single_payload() -> dict:
    return {"results": [full_result()], "_warnings": ["a response level warning"]}


def batch_payload() -> dict:
    return {
        "results": [
            {
                "query": "1109 N Highland St, Arlington VA",
                "response": {
                    "results": [full_result()],
                    "_warnings": ["a query level warning"],
                },
            },
            {
                "query": "qwertyuiop asdfghjkl zxcvbnm",
                "response": {**NO_MATCH_BODY, "results": []},
            },
        ]
    }


def keyed_batch_payload() -> dict:
    first, second = batch_payload()["results"]
    return {"results": {"home": first, "nowhere": second}}


# ──────────────────────────────────────────────────────────────────────────────
# Pickle / deepcopy
# ──────────────────────────────────────────────────────────────────────────────


def all_model_classes():
    return [
        cls
        for _, cls in inspect.getmembers(models, inspect.isclass)
        if dataclasses.is_dataclass(cls) and cls.__module__ == models.__name__
    ]


def build_instance(cls):
    """Build an instance of any model, filling required fields with a value."""
    kwargs = {
        f.name: "x"
        for f in dataclasses.fields(cls)
        if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING
    }
    if "extras" in {f.name for f in dataclasses.fields(cls)}:
        kwargs["extras"] = {"extra_key": {"nested": [1, 2]}}
    return cls(**kwargs)


@pytest.mark.parametrize("cls", all_model_classes(), ids=lambda cls: cls.__name__)
def test_every_model_pickles_and_deepcopies(cls):
    instance = build_instance(cls)

    for protocol in range(2, pickle.HIGHEST_PROTOCOL + 1):
        assert pickle.loads(pickle.dumps(instance, protocol=protocol)) == instance
    assert copy.deepcopy(instance) == instance
    assert copy.copy(instance) == instance


@pytest.mark.parametrize(
    "payload", [single_payload(), batch_payload(), keyed_batch_payload()]
)
def test_parsed_response_pickles_and_deepcopies(payload):
    response = GeocodingResponse.from_api(
        payload,
        rate_limit=RateLimit.from_headers({"X-RateLimit-Limit": "1000"}),
    )

    for clone in (pickle.loads(pickle.dumps(response)), copy.deepcopy(response)):
        assert clone == response
        assert clone is not response
        result = clone.results[0]
        # Dynamic attribute access still works on the clone
        assert result.fields.census2023.tract_code == "101801"
        assert result.fields.census.census_year == 2023
        assert result.fields.a_future_append == {"anything": [1, 2, 3]}
        assert result.fields.timezone.abbreviation == "EST"
        assert result.address_components.something_new == "kept in extras"


def test_deepcopy_does_not_share_state():
    response = GeocodingResponse.from_api(single_payload())
    clone = copy.deepcopy(response)

    clone.raw["results"][0]["formatted_address"] = "changed"
    clone.results[0].fields.extras["a_future_append"]["anything"].append(4)

    assert response.raw["results"][0]["formatted_address"].startswith("1109")
    assert response.results[0].fields.a_future_append == {"anything": [1, 2, 3]}


def test_list_response_with_http_response_pickles():
    http_response = httpx.Response(200, json={"id": 1})
    response = ListResponse(id="1", file={"name": "a.csv"}, http_response=http_response)

    clone = pickle.loads(pickle.dumps(response))
    assert clone.id == "1"
    assert clone.http_response.json() == {"id": 1}
    assert copy.deepcopy(response).http_response.json() == {"id": 1}


@pytest.mark.parametrize(
    "instance",
    [
        AddressComponents.from_api({"city": "Arlington", "new": 1}),
        Timezone.from_api({"name": "America/New_York", "utc_offset": -5}),
        GeocodioFields(extras={"new": 1}),
    ],
)
def test_unknown_attributes_still_raise_attribute_error(instance):
    with pytest.raises(AttributeError):
        instance.does_not_exist
    assert not hasattr(instance, "__setstate_does_not_exist__")


# ──────────────────────────────────────────────────────────────────────────────
# Rebuilding from a stored raw response
# ──────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "payload", [single_payload(), batch_payload(), keyed_batch_payload()]
)
def test_response_rebuilds_from_stored_json(payload):
    original = GeocodingResponse.from_api(payload)

    # What a cache does: serialize the raw payload, read it back later
    stored = json.dumps(original.to_dict())
    rebuilt = GeocodingResponse.from_api(json.loads(stored))

    assert rebuilt == original
    assert rebuilt.to_dict() == payload


def test_result_rebuilds_from_stored_json():
    original = GeocodingResponse.from_api(single_payload()).results[0]

    rebuilt = GeocodingResult.from_api(json.loads(json.dumps(original.to_dict())))

    assert rebuilt == original
    assert rebuilt.location == Location(lat=38.886672, lng=-77.094735)
    assert rebuilt.match_type == "rooftop"
    assert rebuilt.warnings == ["a result level warning"]
    assert rebuilt.fields.census.census_year == 2023
    assert [d.chamber for d in rebuilt.fields.state_legislative_districts] == [
        "house",
        "senate",
    ]


def test_result_from_api_takes_query_and_key():
    result = GeocodingResult.from_api(full_result(), query="1109 N Highland", key="a")

    assert result.query == "1109 N Highland"
    assert result.key == "a"


@pytest.mark.parametrize("data", [None, {}])
def test_result_from_api_without_data_is_unmatched(data):
    result = GeocodingResult.from_api(data, query="nowhere")

    assert result.matched is False
    assert result.location is None
    assert result.query == "nowhere"
    assert result.raw == {}
    assert result.to_dict() == {}


def test_client_and_from_api_parse_identically(client, httpx_mock):
    httpx_mock.add_response(
        url=httpx.URL("https://api.test/v2.2/geocode", params={"q": "1109 N Highland"}),
        json=single_payload(),
        headers={"X-RateLimit-Limit": "1000", "X-RateLimit-Remaining": "999"},
    )

    response = client.geocode("1109 N Highland")
    rebuilt = GeocodingResponse.from_api(
        response.to_dict(), query="1109 N Highland", rate_limit=response.rate_limit
    )

    assert rebuilt == response


def test_batch_warnings_survive_rebuild():
    response = GeocodingResponse.from_api(batch_payload())

    assert response.warnings == ["a query level warning"]
    assert response.results[0].warnings == [
        "a query level warning",
        "a result level warning",
    ]
    assert response.results[1].matched is False
    assert response.results[1].query == "qwertyuiop asdfghjkl zxcvbnm"
