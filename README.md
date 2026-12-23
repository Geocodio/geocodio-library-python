# geocodio

The official Python client for the Geocodio API.

Features
--------

- Forward geocoding of single addresses or in batches (up to 10,000 lookups).
- Reverse geocoding of coordinates (single or batch).
- Append additional data fields (e.g. congressional districts, timezone, census data).
- Distance calculations (single origin to multiple destinations, distance matrices).
- Async distance matrix jobs for large calculations.
- Automatic parsing of address components.
- Simple exception handling for authentication, data, and server errors.

Installation
------------

Install via pip:

    pip install geocodio-library-python

Usage
-----

> Don't have an API key yet? Sign up at [https://dash.geocod.io](https://dash.geocod.io) to get an API key. The first 2,500 lookups per day are free.

### Geocoding

```python
from geocodio import Geocodio

# Initialize the client with your API key
client = Geocodio("YOUR_API_KEY")
# client = Geocodio("YOUR_API_KEY", hostname="api-hipaa.geocod.io")  # optionally overwrite the API hostname

# Single forward geocode
response = client.geocode("1600 Pennsylvania Ave, Washington, DC")
print(response.results[0].formatted_address)

# Batch forward geocode
addresses = [
    "1600 Pennsylvania Ave, Washington, DC",
    "1 Infinite Loop, Cupertino, CA"
]
batch_response = client.geocode(addresses)
for result in batch_response.results:
    print(result.formatted_address)

# Single reverse geocode
rev = client.reverse("38.9002898,-76.9990361")
print(rev.results[0].formatted_address)

# Reverse with tuple coordinates
rev = client.reverse((38.9002898, -76.9990361))
```

> Note: You can read more about accuracy scores, accuracy types, input formats and more at https://www.geocod.io/docs/

### Batch geocoding

To batch geocode, simply pass a list of addresses or coordinates instead of a single string:

```python
response = client.geocode([
    "1109 N Highland St, Arlington VA",
    "525 University Ave, Toronto, ON, Canada",
    "10 Downing St, London, United Kingdom",
    "30 Pitt St, Sydney NSW 2000, Australia",
    "4410 S Highway 17 92, Casselberry FL",
    "15000 NE 24th Street, Redmond WA",
    "17015 Walnut Grove Drive, Morgan Hill CA"
])

response = client.reverse([
    "35.9746000,-77.9658000",
    "32.8793700,-96.6303900",
    "33.8337100,-117.8362320",
    "35.4171240,-80.6784760"
])

# Optionally supply a custom key that will be returned along with results
response = client.geocode({
    "MyId1": "1109 N Highland St, Arlington VA",
    "MyId2": "525 University Ave, Toronto, ON, Canada",
    "MyId3": "10 Downing St, London, United Kingdom",
    "MyId4": "30 Pitt St, Sydney NSW 2000, Australia",
    "MyId5": "4410 S Highway 17 92, Casselberry FL",
    "MyId6": "15000 NE 24th Street, Redmond WA",
    "MyId7": "17015 Walnut Grove Drive, Morgan Hill CA"
})

for result in response.results:
    print(result.key, result.formatted_address)  # "MyId1", "1109 N Highland St, ..."
```

Keyed addresses can be strings or dicts of address components. A dict is read
as a single structured address when every key is an address component name
(`street`, `street2`, `city`, `county`, `state`, `state_province`,
`postal_code`, `country`); any other dict is a keyed batch.

### Addresses with no match

A query the API finds no match for comes back as a result with `matched` set to
`False` and no `location`. This is the same for single lookups and batches, so
one check covers both:

```python
response = client.geocode("qwertyuiop asdfghjkl zxcvbnm")

result = response.results[0]
if not result.matched:
    print(f"No match for {result.query}")
```

In a batch, an unmatched query keeps its place in `response.results`, so
results stay aligned with the addresses you submitted. Invalid input, such as an
empty query or an unparseable coordinate on a single lookup, still raises
`InvalidRequestError`.

### Field appends

Geocodio allows you to append additional data points such as congressional districts, census codes, timezone, ACS survey results, UK constituencies and wards, Australian census data and electorates, and [much more](https://www.geocod.io/docs/#fields).

To request additional fields, simply supply them as a list:

```python
response = client.geocode(
    [
        "1109 N Highland St, Arlington VA",
        "525 University Ave, Toronto, ON, Canada"
    ],
    fields=["cd", "timezone"]
)

response = client.reverse("38.9002898,-76.9990361", fields=["census2010"])

# United Kingdom addresses support UK-specific appends such as Westminster and
# devolved parliament constituencies, and local authority wards
response = client.geocode(
    "10 Downing St, London, United Kingdom",
    fields=["uk-westminster", "uk-local"]
)
```

#### Census appends

Census data is keyed by vintage. `fields.census` gives you the append you
requested, and `fields.get_census(year)` picks a specific vintage when you
requested more than one:

```python
response = client.geocode("1109 N Highland St, Arlington VA", fields=["census2023"])
census = response.results[0].fields.census

print(census.full_fips)   # "510131018012004"
print(census.census_year)  # 2023

# When several vintages were requested
fields = response.results[0].fields
fields.get_census(2023)      # also accepts "2023" or "census2023"
fields.census_years          # [2023]
fields.census_data           # {"census2023": CensusData(...)}
```

`fields.census` returns the most recent vintage present. Accessing a vintage
directly (`fields.census2023`) continues to work.

### Raw API responses

Every geocoding response keeps the untouched JSON payload the API returned, so
you can cache the full response and derive new columns later without paying for
another lookup:

```python
response = client.geocode("1109 N Highland St, Arlington VA")

response.raw          # the full JSON payload, exactly as returned
response.to_dict()    # a deep copy of the same payload

result = response.results[0]
result.raw            # the JSON object for this result
result.match_type     # "rooftop", "unit", "building_centroid" or None
result.address_lines  # ["1109 N Highland St", "", "Arlington, VA 22201"]
```

#### Rebuilding results from a stored response

`from_api()` is the inverse of `to_dict()`. Use it to turn a payload you stored
earlier back into the same typed objects the client returns:

```python
import json

from geocodio.models import GeocodingResponse, GeocodingResult

# Store the raw payload
stored = json.dumps(client.geocode("1109 N Highland St, Arlington VA").to_dict())

# Later: rebuild the response without another lookup
response = GeocodingResponse.from_api(json.loads(stored))
response.results[0].location.lat     # 38.886672
response.results[0].fields           # appends are parsed as usual

# A single stored result works the same way
result = GeocodingResult.from_api(response.results[0].to_dict())
```

`GeocodingResponse.from_api()` accepts single, batch and keyed-batch payloads.
A single-lookup payload does not include the query, so pass
`query="1109 N Highland St, Arlington VA"` if you want it on the result.

All result models can also be pickled and deep-copied, so they can be passed
between processes or steps (for example in Dagster or `multiprocessing`) as is.

### Rate limits

The `X-RateLimit-*` response headers are parsed onto every geocoding response,
and the most recent values are kept on the client (including for requests that
raise):

```python
response = client.geocode("1109 N Highland St, Arlington VA")

response.rate_limit.limit      # 1000
response.rate_limit.remaining  # 999
response.rate_limit.period     # 60 (seconds), when sent by the API
response.rate_limit.reset      # unix timestamp, when sent by the API

client.rate_limit              # the most recent rate limit state seen
```

### Warnings

The API reports non-fatal advisories under a `_warnings` key — a misspelled
field name, an unexpected query parameter, a superseded API version, or an
append that had to be skipped. The request still succeeds, so nothing is raised
or logged; the warnings are parsed onto the response as a `warnings` list, which
is empty when the API sent none:

```python
response = client.geocode("1109 N Highland St, Arlington VA", fields=["congress"])

for warning in response.warnings:
    print(warning)
    # "The field congress is not recognized. Did you mean cd?"
```

Warnings show up in a few places, depending on what raised them:

| Where | Applies to |
| -- | -- |
| `response.warnings` | Single `geocode()` and `reverse()`. For batch requests, the de-duplicated warnings from every query |
| `response.results[i].warnings` | An individual result, e.g. an `ffiec` append skipped because the match is not street-level. For batch requests, this also includes the warnings attached to that query |
| `list_response.warnings` | `create_list()`, `get_list()` and `get_lists()` |
| `job.warnings` | `create_distance_matrix_job()`, `distance_matrix_job_status()` and `distance_matrix_jobs()` |
| `response.warnings` | `distance()`, `distance_matrix()` and `get_distance_matrix_job_results()` |

Warnings are also attached to error responses, where they are available on the
exception:

```python
from geocodio.exceptions import GeocodioError

try:
    response = client.geocode("1109 N Highland St", fields=["congress"])
except GeocodioError as e:
    for warning in e.warnings:
        print(warning)  # "The field congress is not recognized. Did you mean cd?"
```

> [!TIP]
> Warnings are worth logging during development — they are how the API tells
> you a field append was silently skipped, which otherwise looks like missing
> data.

### Address components

For forward geocoding requests it is possible to supply [individual address components](https://www.geocod.io/docs/#single-address) instead of a full address string:

```python
response = client.geocode({
    "street": "1109 N Highland St",
    "city": "Arlington",
    "state": "VA",
    "postal_code": "22201"
})

response = client.geocode([
    {
        "street": "1109 N Highland St",
        "city": "Arlington",
        "state": "VA"
    },
    {
        "street": "525 University Ave",
        "city": "Toronto",
        "state": "ON",
        "country": "Canada"
    },
    {
        "street": "10 Downing St",
        "city": "London",
        "postal_code": "SW1A 2AA",
        "country": "United Kingdom"
    },
    {
        "street": "55 Cable St",
        "city": "Wellington",
        "postal_code": "6011",
        "country": "New Zealand"
    }
])
```

### Limit results

Optionally limit the number of maximum geocoding results:

```python
# Only get the first result
response = client.geocode("1109 N Highland St, Arlington, VA", limit=1)

# Return up to 5 geocoding results
response = client.reverse("38.9002898,-76.9990361", fields=["timezone"], limit=5)
```

### Distance calculations

Calculate distances from a single origin to multiple destinations, or compute full distance matrices.

#### Coordinate format with custom IDs

You can add custom identifiers to coordinates using the `lat,lng,id` format. The ID will be returned in the response, making it easy to match results back to your data:

```python
from geocodio import Coordinate

# String format with ID
"37.7749,-122.4194,warehouse_1"

# Tuple format with ID
(37.7749, -122.4194, "warehouse_1")

# Using the Coordinate class
Coordinate(37.7749, -122.4194, "warehouse_1")

# The ID is returned in the response:
# DistanceDestination(
#     query="37.7749,-122.4194,warehouse_1",
#     location=(37.7749, -122.4194),
#     id="warehouse_1",
#     distance_miles=3.2,
#     distance_km=5.1
# )
```

#### Distance mode and units

The SDK provides constants for type-safe distance configuration:

```python
from geocodio import (
    DISTANCE_MODE_STRAIGHTLINE,  # Default - great-circle (as the crow flies)
    DISTANCE_MODE_DRIVING,       # Road network routing with duration
    DISTANCE_MODE_HAVERSINE,     # Alias for Straightline (backward compat)
    DISTANCE_UNITS_MILES,        # Default
    DISTANCE_UNITS_KM,
    DISTANCE_ORDER_BY_DISTANCE,  # Default
    DISTANCE_ORDER_BY_DURATION,
    DISTANCE_SORT_ASC,           # Default
    DISTANCE_SORT_DESC,
    DISTANCE_CALCULATION_TYPE_MATRIX,  # Default - every origin × every destination (distance matrix only)
    DISTANCE_CALCULATION_TYPE_PAIRS,   # Origin i to destination i only (distance matrix only)
)
```

> **Note:** The default mode is `straightline` (great-circle distance). Use `DISTANCE_MODE_DRIVING` if you need road network routing with duration estimates.

#### Add distance to geocoding requests

You can add distance calculations to existing geocode or reverse geocode requests. Each geocoded result will include distance data to each destination.

```python
from geocodio import (
    Geocodio,
    DISTANCE_MODE_DRIVING,
    DISTANCE_UNITS_MILES,
    DISTANCE_ORDER_BY_DISTANCE,
    DISTANCE_SORT_ASC,
)

client = Geocodio("YOUR_API_KEY")

# Geocode an address and calculate distances to store locations
response = client.geocode(
    "1600 Pennsylvania Ave NW, Washington DC",
    destinations=[
        "38.9072,-77.0369,store_dc",
        "39.2904,-76.6122,store_baltimore",
        "39.9526,-75.1652,store_philly"
    ],
    distance_mode=DISTANCE_MODE_DRIVING,
    distance_units=DISTANCE_UNITS_MILES
)

# Reverse geocode with distances
response = client.reverse(
    "38.8977,-77.0365",
    destinations=["38.9072,-77.0369,capitol", "38.8895,-77.0353,monument"],
    distance_mode=DISTANCE_MODE_STRAIGHTLINE
)

# With filtering - find nearest 3 stores within 50 miles
response = client.geocode(
    "1600 Pennsylvania Ave NW, Washington DC",
    destinations=[
        "38.9072,-77.0369,store_1",
        "39.2904,-76.6122,store_2",
        "39.9526,-75.1652,store_3",
        "40.7128,-74.0060,store_4"
    ],
    distance_mode=DISTANCE_MODE_DRIVING,
    distance_max_results=3,
    distance_max_distance=50.0,
    distance_order_by=DISTANCE_ORDER_BY_DISTANCE,
    distance_sort_order=DISTANCE_SORT_ASC
)
```

#### Single origin to multiple destinations

```python
from geocodio import (
    Geocodio,
    Coordinate,
    DISTANCE_MODE_DRIVING,
    DISTANCE_UNITS_KM,
    DISTANCE_ORDER_BY_DISTANCE,
    DISTANCE_SORT_ASC,
)

client = Geocodio("YOUR_API_KEY")

# Calculate distances from one origin to multiple destinations
response = client.distance(
    origin="37.7749,-122.4194,headquarters",  # Origin with ID
    destinations=[
        "37.7849,-122.4094,customer_a",
        "37.7949,-122.3994,customer_b",
        "37.8049,-122.4294,customer_c"
    ]
)

print(response.origin.id)  # "headquarters"
for dest in response.destinations:
    print(f"{dest.id}: {dest.distance_miles} miles")

# Use driving mode for road network routing (includes duration)
response = client.distance(
    origin="37.7749,-122.4194",
    destinations=["37.7849,-122.4094"],
    mode=DISTANCE_MODE_DRIVING
)
print(response.destinations[0].duration_seconds)  # e.g., 180

# With all filtering and sorting options
response = client.distance(
    origin="37.7749,-122.4194,warehouse",
    destinations=[
        "37.7849,-122.4094,store_1",
        "37.7949,-122.3994,store_2",
        "37.8049,-122.4294,store_3"
    ],
    mode=DISTANCE_MODE_DRIVING,
    units=DISTANCE_UNITS_KM,
    max_results=2,
    max_distance=10.0,
    order_by=DISTANCE_ORDER_BY_DISTANCE,
    sort_order=DISTANCE_SORT_ASC
)

# Using Coordinate class
origin = Coordinate(37.7749, -122.4194, "warehouse")
destinations = [
    Coordinate(37.7849, -122.4094, "store_1"),
    Coordinate(37.7949, -122.3994, "store_2")
]
response = client.distance(origin=origin, destinations=destinations)

# Tuple format for coordinates (with or without ID)
response = client.distance(
    origin=(37.7749, -122.4194),                    # Without ID
    destinations=[(37.7849, -122.4094, "dest_1")]   # With ID as third element
)
```

#### Distance matrix (multiple origins × destinations)

```python
from geocodio import (
    Geocodio,
    Coordinate,
    DISTANCE_MODE_DRIVING,
    DISTANCE_UNITS_KM,
    DISTANCE_CALCULATION_TYPE_PAIRS,
)

client = Geocodio("YOUR_API_KEY")

# Calculate full distance matrix with custom IDs
response = client.distance_matrix(
    origins=[
        "37.7749,-122.4194,warehouse_sf",
        "37.8049,-122.4294,warehouse_oak"
    ],
    destinations=[
        "37.7849,-122.4094,customer_1",
        "37.7949,-122.3994,customer_2"
    ]
)

for result in response.results:
    print(f"From {result.origin.id}:")
    for dest in result.destinations:
        print(f"  To {dest.id}: {dest.distance_miles} miles")

# With driving mode and kilometers
response = client.distance_matrix(
    origins=["37.7749,-122.4194"],
    destinations=["37.7849,-122.4094"],
    mode=DISTANCE_MODE_DRIVING,
    units=DISTANCE_UNITS_KM
)

# Using Coordinate objects
origins = [
    Coordinate(37.7749, -122.4194, "warehouse_sf"),
    Coordinate(37.8049, -122.4294, "warehouse_oak")
]
destinations = [
    Coordinate(37.7849, -122.4094, "customer_1"),
    Coordinate(37.7949, -122.3994, "customer_2")
]
response = client.distance_matrix(origins=origins, destinations=destinations)

# One-to-one pairs: origin i is measured against destination i only,
# so each result has a single destination
response = client.distance_matrix(
    origins=["38.8977,-77.0365,home", "38.886672,-77.094735,office"],
    destinations=["38.9072,-77.0369,capitol", "38.8814,-77.0916,pentagon"],
    calculation_type=DISTANCE_CALCULATION_TYPE_PAIRS
)
```

> **Note:** With `DISTANCE_CALCULATION_TYPE_PAIRS`, `origins` and `destinations` must be the same length, and the `max_results`, `max_distance`, `max_duration`, `min_distance` and `min_duration` filters are not supported. The API returns a 422 error otherwise.

#### Nearest mode (find closest destinations)

```python
# Find up to 2 nearest destinations from each origin
response = client.distance_matrix(
    origins=["37.7749,-122.4194"],
    destinations=["37.7849,-122.4094", "37.7949,-122.3994", "37.8049,-122.4294"],
    max_results=2
)

# Filter by maximum distance (in miles or km depending on units)
response = client.distance_matrix(
    origins=["37.7749,-122.4194"],
    destinations=[...],
    max_distance=2.0
)

# Filter by minimum and maximum distance
response = client.distance_matrix(
    origins=["37.7749,-122.4194"],
    destinations=[...],
    min_distance=1.0,
    max_distance=10.0
)

# Filter by duration (seconds, driving mode only)
response = client.distance_matrix(
    origins=["37.7749,-122.4194"],
    destinations=[...],
    mode=DISTANCE_MODE_DRIVING,
    max_duration=300,  # 5 minutes
    min_duration=60    # 1 minute minimum
)

# Sort by duration descending
response = client.distance_matrix(
    origins=["37.7749,-122.4194"],
    destinations=[...],
    mode=DISTANCE_MODE_DRIVING,
    max_results=5,
    order_by=DISTANCE_ORDER_BY_DURATION,
    sort_order=DISTANCE_SORT_DESC
)
```

#### Async distance matrix jobs

For large distance matrix calculations, use async jobs that process in the background.

```python
from geocodio import (
    Geocodio,
    DISTANCE_MODE_DRIVING,
    DISTANCE_UNITS_MILES,
    DISTANCE_CALCULATION_TYPE_PAIRS,
)

client = Geocodio("YOUR_API_KEY")

# Create a new distance matrix job
job = client.create_distance_matrix_job(
    name="My Distance Calculation",
    origins=["37.7749,-122.4194", "37.8049,-122.4294"],
    destinations=["37.7849,-122.4094", "37.7949,-122.3994"],
    mode=DISTANCE_MODE_DRIVING,
    units=DISTANCE_UNITS_MILES,
    callback_url="https://example.com/webhook"  # Optional
)

print(job.id)            # Job identifier
print(job.status)        # "ENQUEUED"
print(job.total_calculations)  # 4

# Or use list IDs from previously uploaded lists
job = client.create_distance_matrix_job(
    name="Distance from List",
    origins=12345,       # List ID
    destinations=67890,  # List ID
    mode=DISTANCE_MODE_STRAIGHTLINE
)

# One-to-one pairs instead of a full matrix
job = client.create_distance_matrix_job(
    name="Commutes",
    origins=["38.8977,-77.0365,home", "38.886672,-77.094735,office"],
    destinations=["38.9072,-77.0369,capitol", "38.8814,-77.0916,pentagon"],
    calculation_type=DISTANCE_CALCULATION_TYPE_PAIRS
)
print(job.calculation_type)  # "pairs"

# Check job status
status = client.distance_matrix_job_status(job.id)
print(status.status)     # "ENQUEUED", "PROCESSING", "COMPLETED", or "FAILED"
print(status.progress)   # 0-100

# List all jobs (paginated)
jobs = client.distance_matrix_jobs()
jobs = client.distance_matrix_jobs(page=2)  # Page 2

# Get results when complete (same format as distance_matrix response)
results = client.get_distance_matrix_job_results(job.id)
for result in results.results:
    print(f"From {result.origin.id}:")
    for dest in result.destinations:
        print(f"  To {dest.id}: {dest.distance_miles} miles")

# Or download to a file for very large results
client.download_distance_matrix_job(job.id, "results.json")

# Delete a job
client.delete_distance_matrix_job(job.id)
```

### List API

The List API allows you to manage lists of addresses or coordinates for batch processing.

```python
from geocodio import Geocodio

client = Geocodio("YOUR_API_KEY")

# Get all lists
lists = client.get_lists()
print(f"Found {len(lists.data)} lists")

# Create a new list from a file
with open("addresses.csv", "rb") as f:
    new_list = client.create_list(
        file=f,
        filename="addresses.csv",
        direction="forward"
    )
print(f"Created list: {new_list.id}")

# Get a specific list
list_details = client.get_list(new_list.id)
print(f"List status: {list_details.status}")

# Download a completed list
if list_details.status and list_details.status.get("state") == "COMPLETED":
    file_content = client.download(new_list.id, "downloaded_results.csv")
    print("List downloaded successfully")

# Delete a list
client.delete_list(new_list.id)
```

Error Handling
--------------

Every error response from the API raises a subclass of `GeocodioError`. The
HTTP status decides which one:

| Status | Exception |
| -- | -- |
| 400 | `BadRequestError` |
| 401, 403 | `AuthenticationError` |
| 422 | `InvalidRequestError` |
| 429 | `RateLimitError` |
| 500 and above | `GeocodioServerError` |
| Any other error status, such as 402, 404 or 413 | `DefaultHTTPError` |

The exception message is the API's readable text. When a response has none, such
as the HTML page sent with a 429, the message names the status. The other details
are on the exception:

```python
from geocodio import Geocodio
from geocodio.exceptions import GeocodioError, RateLimitError

client = Geocodio("YOUR_API_KEY")

try:
    response = client.geocode("1109 N Highland St, Arlington VA")
except RateLimitError:
    print("Too many requests. Wait before you try again.")
except GeocodioError as e:
    print(e)              # the readable message
    print(e.status_code)  # 403
    print(e.code)         # "credits_exhausted"
    print(e.reference)    # link to the documentation for this error
    print(e.resets_at)    # ISO 8601 string, when the block lifts on its own
    print(e.action_url)   # dashboard page where you can resolve the error
```

A field is `None` when the API did not send it. `code` is a plain string, so a
code added to the API later reaches you unchanged. The
[OpenAPI specification](https://api.geocod.io/openapi-spec.yml) lists the codes
in its `ApiError` schema. A 429 response has no code.

Check `code` to tell why a request was refused. For example,
`free_tier_exhausted`, `credits_exhausted` and `usage_limit_reached` arrive as
an `AuthenticationError` (403), or as a `DefaultHTTPError` (402) when you create
a distance matrix job.

For a `validation_failed` error, the messages for each field are in
`e.detail.errors`:

```python
try:
    response = client.create_distance_matrix_job(name="", origins=[], destinations=[])
except GeocodioError as e:
    for message in e.detail.errors or []:
        print(message)  # "The name field is required."
```

A single lookup with no match returns a result with `matched=False` and does not
raise. See [Addresses with no match](#addresses-with-no-match).

### Remaining balance

`client.balance` holds the balance values from the most recent response that
sent any, including a response that raised:

```python
client.geocode("1109 N Highland St, Arlington VA")

if client.balance:
    client.balance.included_lookups_remaining  # int or None
    client.balance.credits_remaining           # int or None
    client.balance.usage_limit_remaining       # int or None
    client.balance.usage_reset                 # ISO 8601 string or None
```

The API sends each value only when it applies to your team, and `client.balance`
is `None` until a response sends at least one. A 403 for an exhausted balance
sends none of them, so after that error `client.balance` still shows the values
from an earlier response, which can be out of date.

When your balance is running low, `response.warnings` includes a notice that
starts with `free_tier_low:`, `credits_low:` or `usage_limit_low:`.

Geocodio Enterprise
-------------------

To use this library with Geocodio Enterprise, pass `api.enterprise.geocod.io` as the `hostname` parameter when initializing the client:

```python
from geocodio import Geocodio

# Initialize client for Geocodio Enterprise
client = Geocodio(
    "YOUR_API_KEY",
    hostname="api.enterprise.geocod.io"
)

# All methods work the same as with the standard API
response = client.geocode("1600 Pennsylvania Ave, Washington, DC")
print(response.results[0].formatted_address)
```

Testing
-------

```bash
$ pip install -e ".[dev]"
$ pytest
```

Documentation
-------------

Full documentation is available at <https://www.geocod.io/docs/?python>.

Changelog
---------

Please see [CHANGELOG](CHANGELOG.md) for more information on what has changed recently.

Security
--------

If you discover any security related issues, please email security@geocod.io instead of using the issue tracker.

License
-------

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

Contributing
------------

Contributions are welcome! Please open issues and pull requests on GitHub.

Issues: <https://github.com/geocodio/geocodio-library-python/issues>
