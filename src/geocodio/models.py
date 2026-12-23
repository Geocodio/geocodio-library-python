"""
src/geocodio/models.py
Dataclass representations of Geocodio API responses and related objects.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Type, TypeVar, Union

import httpx

T = TypeVar("T", bound="ExtrasMixin")


def parse_warnings(data: Any) -> List[str]:
    """
    Read the ``_warnings`` key from an API payload.

    The API only sends the key when at least one warning was raised, so a
    missing key (or a payload that is not an object) yields an empty list.
    """
    if not isinstance(data, dict):
        return []
    warnings = data.get("_warnings")
    if not isinstance(warnings, list):
        return []
    return [str(warning) for warning in warnings]


class ExtrasMixin:
    """Mixin to provide additional functionality for API response models."""

    extras: Dict[str, Any]

    def get_extra(self, key: str, default=None):
        return self.extras.get(key, default)

    def __getattr__(self, item):
        # pickle and copy probe for dunder hooks (``__setstate__``,
        # ``__deepcopy__`` …) on an instance whose fields are not set yet.
        # Looking those up in ``extras`` would re-enter this method forever.
        if item == "extras" or (item.startswith("__") and item.endswith("__")):
            raise AttributeError(item)
        try:
            return self.extras[item]
        except KeyError as exc:
            raise AttributeError(item) from exc


class ApiModelMixin(ExtrasMixin):
    """Mixin to provide additional functionality for API response models."""

    @classmethod
    def from_api(cls: Type[T], data: Dict[str, Any]) -> T:
        """Create an instance from API response data.

        Known fields are extracted and passed to the constructor.
        Unknown fields are stored in the extras dictionary.
        """
        known = {f.name for f in cls.__dataclass_fields__.values()}
        core = {k: v for k, v in data.items() if k in known}
        extra = {k: v for k, v in data.items() if k not in known}
        return cls(**core, extras=extra)


@dataclass(slots=True, frozen=True)
class Location:
    lat: float
    lng: float


@dataclass(frozen=True)
class AddressComponents(ApiModelMixin):
    # core / always-present
    number: Optional[str] = None
    predirectional: Optional[str] = None  # e.g. "N"
    street: Optional[str] = None
    suffix: Optional[str] = None  # e.g. "St"
    postdirectional: Optional[str] = None
    formatted_street: Optional[str] = None  # full street line

    city: Optional[str] = None
    county: Optional[str] = None
    state_province: Optional[str] = None  # Geocodio v2 returns "state_province"
    postal_code: Optional[str] = None  # Geocodio v2 returns "postal_code"
    country: Optional[str] = None

    # secondary unit information (Geocodio v2)
    unit_type: Optional[str] = None  # was "secondaryunit"
    unit_number: Optional[str] = None  # was "secondarynumber"

    # catch‑all for anything Geocodio adds later
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(frozen=True)
class Timezone(ApiModelMixin):
    name: str
    utc_offset: int
    observes_dst: Optional[bool] = None  # new key documented by Geocodio
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class CongressionalDistrict(ApiModelMixin):
    name: str
    district_number: Any = None
    congress_number: Optional[str] = None
    ocd_id: Optional[str] = None
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class StateLegislativeDistrict(ApiModelMixin):
    """
    State legislative district information.
    """

    name: str
    district_number: Any = None
    chamber: Optional[str] = None  # 'house' or 'senate'
    ocd_id: Optional[str] = None
    proportion: Optional[float] = None  # Proportion of overlap with the address
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class CensusData(ApiModelMixin):
    """
    Census data for a location.

    Supports both legacy field names (block, blockgroup, tract) and
    current API field names (block_code, block_group, tract_code).
    """

    # Current API field names
    census_year: Optional[int] = None
    block_code: Optional[str] = None
    block_group: Optional[str] = None
    tract_code: Optional[str] = None
    full_fips: Optional[str] = None
    county_fips: Optional[str] = None
    state_fips: Optional[str] = None
    place: Optional[Dict[str, Any]] = None
    metro_micro_statistical_area: Optional[Dict[str, Any]] = None
    combined_statistical_area: Optional[Dict[str, Any]] = None
    metropolitan_division: Optional[Dict[str, Any]] = None
    county_subdivision: Optional[Dict[str, Any]] = None
    source: Optional[str] = None

    # Legacy field names (for backward compatibility)
    block: Optional[str] = None
    blockgroup: Optional[str] = None
    tract: Optional[str] = None
    msa_code: Optional[str] = None  # Metropolitan Statistical Area
    csa_code: Optional[str] = None  # Combined Statistical Area

    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class ACSSurveyData(ApiModelMixin):
    """
    American Community Survey data for a location.
    """

    population: Optional[int] = None
    households: Optional[int] = None
    median_income: Optional[int] = None
    median_age: Optional[float] = None
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class SchoolDistrict(ApiModelMixin):
    """
    School district information.

    Supports both legacy and current API field names for backward compatibility.
    """

    name: str
    district_number: Optional[str] = None
    lea_id: Optional[str] = None  # Local Education Agency ID (legacy)
    lea_code: Optional[str] = None  # Local Education Agency Code (current)
    nces_id: Optional[str] = None  # National Center for Education Statistics ID
    grade_low: Optional[str] = None  # Lowest grade served
    grade_high: Optional[str] = None  # Highest grade served
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class Demographics(ApiModelMixin):
    """
    American Community Survey demographics data.
    """

    total_population: Optional[int] = None
    male_population: Optional[int] = None
    female_population: Optional[int] = None
    median_age: Optional[float] = None
    white_population: Optional[int] = None
    black_population: Optional[int] = None
    asian_population: Optional[int] = None
    hispanic_population: Optional[int] = None
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class Economics(ApiModelMixin):
    """
    American Community Survey economics data.
    """

    median_household_income: Optional[int] = None
    mean_household_income: Optional[int] = None
    per_capita_income: Optional[int] = None
    poverty_rate: Optional[float] = None
    unemployment_rate: Optional[float] = None
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class Families(ApiModelMixin):
    """
    American Community Survey families data.
    """

    total_households: Optional[int] = None
    family_households: Optional[int] = None
    nonfamily_households: Optional[int] = None
    married_couple_households: Optional[int] = None
    single_male_households: Optional[int] = None
    single_female_households: Optional[int] = None
    average_household_size: Optional[float] = None
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class Housing(ApiModelMixin):
    """
    American Community Survey housing data.
    """

    total_housing_units: Optional[int] = None
    occupied_housing_units: Optional[int] = None
    vacant_housing_units: Optional[int] = None
    owner_occupied_units: Optional[int] = None
    renter_occupied_units: Optional[int] = None
    median_home_value: Optional[int] = None
    median_rent: Optional[int] = None
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class Social(ApiModelMixin):
    """
    American Community Survey social data.
    """

    high_school_graduate_or_higher: Optional[int] = None
    bachelors_degree_or_higher: Optional[int] = None
    graduate_degree_or_higher: Optional[int] = None
    veterans: Optional[int] = None
    veterans_percentage: Optional[float] = None
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class ZIP4Data(ApiModelMixin):
    """USPS ZIP+4 code and delivery information."""

    record_type: Optional[Dict[str, Any]] = None
    residential: Optional[bool] = None
    carrier_route: Optional[Dict[str, Any]] = None
    plus4: Optional[List[str]] = None
    zip9: Optional[List[str]] = None
    facility_code: Optional[Dict[str, Any]] = None
    city_delivery: Optional[bool] = None
    valid_delivery_area: Optional[bool] = None
    exact_match: Optional[bool] = None
    building_or_firm_name: Optional[str] = None
    government_building: Optional[bool] = None
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class FederalRiding(ApiModelMixin):
    """Canadian federal electoral district information."""

    code: str
    name_english: str
    name_french: str
    ocd_id: str
    year: int
    source: str
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class ProvincialRiding(ApiModelMixin):
    """Canadian provincial electoral district information."""

    name_english: str
    name_french: str
    ocd_id: str
    is_upcoming_district: bool
    source: str
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class StatisticsCanadaData(ApiModelMixin):
    """Canadian statistical boundaries from Statistics Canada."""

    division: Dict[str, Any]
    consolidated_subdivision: Dict[str, Any]
    subdivision: Dict[str, Any]
    economic_region: str
    statistical_area: Dict[str, Any]
    cma_ca: Dict[str, Any]
    tract: str
    population_centre: Dict[str, Any]
    dissemination_area: Dict[str, Any]
    dissemination_block: Dict[str, Any]
    census_year: int
    designated_place: Optional[Dict[str, Any]] = None
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class UKLegislativeDistrict(ApiModelMixin):
    """UK legislative district returned by the uk-westminster, uk-devolved, and
    uk-local appends (and their ``-next`` variants)."""

    district_type: Optional[str] = None
    gss_code: Optional[str] = None
    ocd_id: Optional[str] = None
    name: Optional[str] = None
    is_upcoming_district: Optional[bool] = None
    source: Optional[str] = None
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True, frozen=True)
class FFIECData(ApiModelMixin):
    """FFIEC CRA/HMDA Data (Beta)."""

    collection_year: Optional[int] = None
    msa_md_code: Optional[str] = None
    fips_state_code: Optional[str] = None
    fips_county_code: Optional[str] = None
    census_tract: Optional[str] = None
    principal_city: Optional[bool] = None
    small_county: Optional[Dict[str, Any]] = None
    split_tract: Optional[Dict[str, Any]] = None
    demographic_data: Optional[Dict[str, Any]] = None
    urban_rural_flag: Optional[Dict[str, Any]] = None
    msa_md_median_family_income: Optional[int] = None
    msa_md_median_household_income: Optional[int] = None
    tract_median_family_income_percentage: Optional[float] = None
    ffiec_estimated_msa_md_median_family_income: Optional[int] = None
    income_indicator: Optional[str] = None
    cra_poverty_criteria: Optional[bool] = None
    cra_unemployment_criteria: Optional[bool] = None
    cra_distressed_criteria: Optional[bool] = None
    cra_remote_rural_low_density_criteria: Optional[bool] = None
    previous_year_cra_distressed_criteria: Optional[bool] = None
    previous_year_cra_underserved_criterion: Optional[bool] = None
    meets_current_previous_criteria: Optional[bool] = None
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)


def _parse_stateleg(data: Any) -> List[StateLegislativeDistrict]:
    """Parse state legislative district data.

    Handles both formats:
    - Dict with house/senate keys: {house: [...], senate: [...]}
    - Flat list of district dicts (legacy)
    """
    if isinstance(data, dict):
        districts = []
        for chamber, chamber_districts in data.items():
            if isinstance(chamber_districts, list):
                for district in chamber_districts:
                    district_data = dict(district)
                    if "chamber" not in district_data:
                        district_data["chamber"] = chamber
                    districts.append(StateLegislativeDistrict.from_api(district_data))
        return districts
    elif isinstance(data, list):
        return [StateLegislativeDistrict.from_api(d) for d in data]
    return []


@dataclass(frozen=True)
class GeocodioFields:
    """
    Container for optional 'fields' returned by the Geocodio API.

    Census years are handled dynamically - access any year with fields.census2020,
    fields.census2025, etc. without needing to predefine every year.

    Note: slots removed to support dynamic field passing via **kwargs
    """

    timezone: Optional[Timezone] = None
    congressional_districts: Optional[List[CongressionalDistrict]] = None
    state_legislative_districts: Optional[List[StateLegislativeDistrict]] = None
    state_legislative_districts_next: Optional[List[StateLegislativeDistrict]] = None
    school_districts: Optional[List[SchoolDistrict]] = None

    # ACS data
    acs: Optional[ACSSurveyData] = None
    demographics: Optional[Demographics] = None
    economics: Optional[Economics] = None
    families: Optional[Families] = None
    housing: Optional[Housing] = None
    social: Optional[Social] = None

    # New fields
    zip4: Optional[ZIP4Data] = None
    ffiec: Optional[FFIECData] = None

    # Canadian fields
    riding: Optional[FederalRiding] = None
    provriding: Optional[ProvincialRiding] = None
    provriding_next: Optional[ProvincialRiding] = None
    statcan: Optional[StatisticsCanadaData] = None

    # United Kingdom fields
    uk_westminster: Optional[List[UKLegislativeDistrict]] = None
    uk_devolved: Optional[List[UKLegislativeDistrict]] = None
    uk_local: Optional[List[UKLegislativeDistrict]] = None

    # Catch-all for any future or unknown fields from the API
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)

    # Internal storage for census data (all years dynamically accessible)
    _census: Dict[str, CensusData] = field(default_factory=dict, repr=False)

    @property
    def census(self) -> Optional[CensusData]:
        """
        The census append, exposed like every other append on this object.

        Geocodio keys census data by vintage (``census2020``, ``census2023``,
        …). Requesting a single census field – the common case – makes
        ``fields.census`` that field. When several vintages are present the
        most recent one is returned; use :meth:`get_census` to pick one.
        """
        return self.get_census()

    @property
    def census_years(self) -> List[int]:
        """Census vintages present on this result, oldest first."""
        return sorted(int(name[6:]) for name in self._census if name[6:].isdigit())

    @property
    def census_data(self) -> Dict[str, CensusData]:
        """All census vintages, keyed as requested (``{"census2023": ...}``)."""
        return dict(self._census)

    def get_census(self, year: Optional[Any] = None) -> Optional[CensusData]:
        """
        Return the census append for ``year``.

        ``year`` accepts the vintage in any form the API or a caller might use
        – ``2023``, ``"2023"`` or ``"census2023"``. Omit it to get the most
        recent vintage on this result. Returns ``None`` when the requested
        vintage was not appended.
        """
        if year is None:
            years = self.census_years
            if not years:
                return None
            return self._census.get(f"census{years[-1]}")

        key = str(year)
        if not key.startswith("census"):
            key = f"census{key}"
        return self._census.get(key)

    def __getattr__(self, name: str):
        """
        Dynamic attribute access for census years (census2020, census2025, etc.).

        This allows accessing census data for any year without hardcoding fields:
        - fields.census2020 → CensusData for 2020
        - fields.census2031 → CensusData for 2031 (future-proof)
        """
        # pickle and copy probe for dunder hooks (``__setstate__``,
        # ``__deepcopy__`` …) on an instance whose fields are not set yet.
        # Reading ``_census`` or ``extras`` here would re-enter this method
        # forever.
        if name in ("extras", "_census") or (
            name.startswith("__") and name.endswith("__")
        ):
            raise AttributeError(name)

        # Handle censusXXXX attributes dynamically
        if name.startswith("census") and len(name) > 6 and name[6:].isdigit():
            return self._census.get(name)

        # Fall back to extras for any other unknown attributes
        if name in self.extras:
            return self.extras[name]

        raise AttributeError(
            f"'{type(self).__name__}' object has no attribute '{name}'"
        )

    @classmethod
    def from_api(
        cls, fields_data: Optional[Dict[str, Any]]
    ) -> Optional["GeocodioFields"]:
        """
        Parse fields data from API response.

        Supports both nested and flat field structures for backward compatibility:
        - Nested: census: {2010: {...}, 2020: {...}}, acs: {demographics: {...}}
        - Flat: census2010: {...}, acs-demographics: {...}
        """
        if not fields_data:
            return None

        timezone = (
            Timezone.from_api(fields_data["timezone"])
            if "timezone" in fields_data
            else None
        )
        congressional_districts = None
        if "cd" in fields_data:
            congressional_districts = [
                CongressionalDistrict.from_api(cd) for cd in fields_data["cd"]
            ]
        elif "congressional_districts" in fields_data:
            congressional_districts = [
                CongressionalDistrict.from_api(cd)
                for cd in fields_data["congressional_districts"]
            ]

        state_legislative_districts = None
        if "stateleg" in fields_data:
            state_legislative_districts = _parse_stateleg(fields_data["stateleg"])
        elif "state_legislative_districts" in fields_data:
            state_legislative_districts = _parse_stateleg(
                fields_data["state_legislative_districts"]
            )

        state_legislative_districts_next = None
        if "stateleg-next" in fields_data:
            state_legislative_districts_next = _parse_stateleg(
                fields_data["stateleg-next"]
            )
        elif "state_legislative_districts_next" in fields_data:
            state_legislative_districts_next = _parse_stateleg(
                fields_data["state_legislative_districts_next"]
            )

        # School districts - support both nested dict and flat list formats
        school_districts = None

        # Check for nested dict format: school_districts: {elementary: {...}, secondary: {...}}
        if "school_districts" in fields_data:
            school_data = fields_data["school_districts"]
            if isinstance(school_data, dict):
                # Nested dict format - iterate over dict values
                school_districts = [
                    SchoolDistrict.from_api(district)
                    for district in school_data.values()
                ]
            elif isinstance(school_data, list):
                # List format (backward compatibility)
                school_districts = [
                    SchoolDistrict.from_api(district) for district in school_data
                ]

        # Also check for flat list format: school: [...]
        elif "school" in fields_data:
            school_data = fields_data["school"]
            if isinstance(school_data, dict):
                # Dict format
                school_districts = [
                    SchoolDistrict.from_api(district)
                    for district in school_data.values()
                ]
            elif isinstance(school_data, list):
                # List format
                school_districts = [
                    SchoolDistrict.from_api(district) for district in school_data
                ]

        # Census fields - support both nested and flat structures
        # Store in dict for dynamic access (fields.census2020, fields.census2031, etc.)
        census_data_dict = {}

        def parse_census_data(data: dict) -> dict:
            """
            Parse census data and map new field names to old field names for backward compatibility.

            API used to send: block, blockgroup, tract
            API now sends: block_code, block_group, tract_code

            We populate both so existing code using old names continues to work.
            """
            parsed = dict(data)  # Copy original data

            # Map new field names to old field names if old names not present
            if "block_code" in data and "block" not in data:
                parsed["block"] = data["block_code"]
            if "block_group" in data and "blockgroup" not in data:
                parsed["blockgroup"] = data["block_group"]
            if "tract_code" in data and "tract" not in data:
                parsed["tract"] = data["tract_code"]

            return parsed

        # Check for nested census structure: census: {2010: {...}, 2020: {...}}
        if "census" in fields_data and isinstance(fields_data["census"], dict):
            for year, census_data in fields_data["census"].items():
                field_name = f"census{year}"
                # Map new field names to old for backward compatibility
                parsed_data = parse_census_data(census_data)
                census_data_dict[field_name] = CensusData.from_api(parsed_data)

        # Also check for flat structure: census2010: {...}, census2020: {...}
        # This ensures backward compatibility if API sends both formats
        for key in fields_data:
            is_census_year = key.startswith("census") and key[6:].isdigit()
            if is_census_year and key not in census_data_dict:
                # Map new field names to old for backward compatibility
                parsed_data = parse_census_data(fields_data[key])
                census_data_dict[key] = CensusData.from_api(parsed_data)

        # Parse flat ACS structure for backward compatibility
        # These will be merged with nested structure later if both exist
        demographics = (
            Demographics.from_api(fields_data["acs-demographics"])
            if "acs-demographics" in fields_data
            else None
        )

        economics = (
            Economics.from_api(fields_data["acs-economics"])
            if "acs-economics" in fields_data
            else None
        )

        families = (
            Families.from_api(fields_data["acs-families"])
            if "acs-families" in fields_data
            else None
        )

        housing = (
            Housing.from_api(fields_data["acs-housing"])
            if "acs-housing" in fields_data
            else None
        )

        social = (
            Social.from_api(fields_data["acs-social"])
            if "acs-social" in fields_data
            else None
        )

        # ACS fields - support both nested and flat structures
        acs_fields = {}
        acs = None

        # Check for ACS field
        if "acs" in fields_data and isinstance(fields_data["acs"], dict):
            acs_data = fields_data["acs"]

            # Check if this is nested ACS structure (contains metric keys)
            # or simple ACS structure (contains population, households, etc.)
            acs_metric_keys = {
                "demographics",
                "economics",
                "families",
                "housing",
                "social",
            }

            if any(key in acs_data for key in acs_metric_keys):
                # Nested structure: acs: {demographics: {...}, economics: {...}}
                acs_metric_map = {
                    "demographics": Demographics,
                    "economics": Economics,
                    "families": Families,
                    "housing": Housing,
                    "social": Social,
                }

                for metric, model_class in acs_metric_map.items():
                    if metric in acs_data:
                        acs_fields[metric] = model_class.from_api(acs_data[metric])
            else:
                # Simple structure: acs: {population: ..., households: ..., median_income: ...}
                acs = ACSSurveyData.from_api(acs_data)

        # Also preserve flat structure parsing for backward compatibility
        if demographics and "demographics" not in acs_fields:
            acs_fields["demographics"] = demographics
        if economics and "economics" not in acs_fields:
            acs_fields["economics"] = economics
        if families and "families" not in acs_fields:
            acs_fields["families"] = families
        if housing and "housing" not in acs_fields:
            acs_fields["housing"] = housing
        if social and "social" not in acs_fields:
            acs_fields["social"] = social

        # ZIP4 and FFIEC data
        zip4 = ZIP4Data.from_api(fields_data["zip4"]) if "zip4" in fields_data else None

        ffiec = (
            FFIECData.from_api(fields_data["ffiec"]) if "ffiec" in fields_data else None
        )

        # Canadian fields
        riding = (
            FederalRiding.from_api(fields_data["riding"])
            if "riding" in fields_data
            else None
        )

        provriding = (
            ProvincialRiding.from_api(fields_data["provriding"])
            if "provriding" in fields_data
            else None
        )

        provriding_next = (
            ProvincialRiding.from_api(fields_data["provriding-next"])
            if "provriding-next" in fields_data
            else None
        )

        statcan = (
            StatisticsCanadaData.from_api(fields_data["statcan"])
            if "statcan" in fields_data
            else None
        )

        # United Kingdom fields (each append returns a list of districts). The
        # ``-next`` request variants fold into these same response keys.
        uk_westminster = (
            [
                UKLegislativeDistrict.from_api(district)
                for district in fields_data["uk_westminster"]
            ]
            if "uk_westminster" in fields_data
            else None
        )

        uk_devolved = (
            [
                UKLegislativeDistrict.from_api(district)
                for district in fields_data["uk_devolved"]
            ]
            if "uk_devolved" in fields_data
            else None
        )

        uk_local = (
            [
                UKLegislativeDistrict.from_api(district)
                for district in fields_data["uk_local"]
            ]
            if "uk_local" in fields_data
            else None
        )

        # Collect all known field keys that were parsed
        parsed_keys = {
            "timezone",
            "cd",
            "congressional_districts",
            "stateleg",
            "stateleg-next",
            "state_legislative_districts",
            "state_legislative_districts_next",
            "school",
            "school_districts",  # Both school formats
            "census",  # Nested census structure
            "acs",  # Nested ACS structure
            "acs-demographics",
            "acs-economics",
            "acs-families",
            "acs-housing",
            "acs-social",
            "zip4",
            "ffiec",
            "riding",
            "provriding",
            "provriding-next",
            "statcan",
            "uk_westminster",
            "uk_devolved",
            "uk_local",
        }
        # Add flat census keys that were parsed (census2000, census2020, etc.)
        # All census years are now stored in _census dict for dynamic access
        parsed_keys.update(census_data_dict.keys())

        # Extras - capture any fields not explicitly handled
        # This is now mainly for truly unknown API fields (not census years)
        extras = {k: v for k, v in fields_data.items() if k not in parsed_keys}

        return cls(
            timezone=timezone,
            congressional_districts=congressional_districts,
            state_legislative_districts=state_legislative_districts,
            state_legislative_districts_next=state_legislative_districts_next,
            school_districts=school_districts,
            acs=acs,
            zip4=zip4,
            ffiec=ffiec,
            riding=riding,
            provriding=provriding,
            provriding_next=provriding_next,
            statcan=statcan,
            uk_westminster=uk_westminster,
            uk_devolved=uk_devolved,
            uk_local=uk_local,
            extras=extras,
            _census=census_data_dict,  # All census years stored here
            **acs_fields,  # Dynamically include all ACS metric fields
        )


# ──────────────────────────────────────────────────────────────────────────────
# Rate limiting
# ──────────────────────────────────────────────────────────────────────────────


@dataclass(slots=True, frozen=True)
class RateLimit:
    """
    Rate limit state as reported by the ``X-RateLimit-*`` response headers.

    Attributes:
        limit: Requests allowed in the current window.
        remaining: Requests left in the current window.
        reset: Unix timestamp when the window resets, when the API sends it.
        period: Length of the window in seconds, when the API sends it.
        headers: The raw ``x-ratelimit-*`` headers, lowercased.
    """

    limit: Optional[int] = None
    remaining: Optional[int] = None
    reset: Optional[int] = None
    period: Optional[int] = None
    headers: Dict[str, str] = field(default_factory=dict, repr=False)

    @classmethod
    def from_headers(cls, headers: Any) -> Optional["RateLimit"]:
        """
        Build a RateLimit from response headers, or None when the response
        carries no rate limit information.
        """
        if headers is None:
            return None

        raw = {
            key.lower(): value
            for key, value in headers.items()
            if key.lower().startswith("x-ratelimit-")
        }
        if not raw:
            return None

        def as_int(name: str) -> Optional[int]:
            try:
                return int(raw[f"x-ratelimit-{name}"])
            except (KeyError, TypeError, ValueError):
                return None

        return cls(
            limit=as_int("limit"),
            remaining=as_int("remaining"),
            reset=as_int("reset"),
            period=as_int("period"),
            headers=raw,
        )


@dataclass(slots=True, frozen=True)
class Balance:
    """
    What is left to spend, as reported by the balance response headers.

    The API sends each header only when it applies to the team, so a value it
    did not send is None.

    Attributes:
        included_lookups_remaining: ``X-Included-Lookups-Remaining``.
        credits_remaining: ``X-Credits-Remaining``.
        usage_limit_remaining: ``X-Usage-Limit-Remaining``.
        usage_reset: ``X-Usage-Reset``, an ISO 8601 string as sent.
    """

    included_lookups_remaining: Optional[int] = None
    credits_remaining: Optional[int] = None
    usage_limit_remaining: Optional[int] = None
    usage_reset: Optional[str] = None

    @classmethod
    def from_headers(cls, headers: Any) -> Optional["Balance"]:
        """
        Build a Balance from response headers, or None when the response
        carries no balance header.
        """
        raw = {key.lower(): value for key, value in headers.items()}

        def as_int(name: str) -> Optional[int]:
            try:
                return int(raw[name])
            except (KeyError, TypeError, ValueError):
                return None

        balance = cls(
            included_lookups_remaining=as_int("x-included-lookups-remaining"),
            credits_remaining=as_int("x-credits-remaining"),
            usage_limit_remaining=as_int("x-usage-limit-remaining"),
            usage_reset=raw.get("x-usage-reset"),
        )
        return None if balance == cls() else balance


# ──────────────────────────────────────────────────────────────────────────────
# Distance API models
# ──────────────────────────────────────────────────────────────────────────────


@dataclass(slots=True, frozen=True)
class DistanceDestination(ApiModelMixin):
    """
    A destination with calculated distance from the origin.

    Attributes:
        query: The original query string for this destination.
        location: The [lat, lng] coordinates as a tuple.
        distance_miles: Distance from origin in miles.
        distance_km: Distance from origin in kilometers.
        id: Optional identifier for this destination.
        duration_seconds: Travel time in seconds (only when mode='driving').
        extras: Additional fields from the API response.
    """

    query: str
    location: Tuple[float, float]
    distance_miles: float
    distance_km: float
    id: Optional[str] = None
    duration_seconds: Optional[int] = None
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_api(cls, data: Dict[str, Any]) -> "DistanceDestination":
        """Create from API response data."""
        location = data.get("location", [0.0, 0.0])
        if isinstance(location, dict):
            location = (location.get("lat", 0.0), location.get("lng", 0.0))
        elif isinstance(location, list):
            location = tuple(location) if len(location) >= 2 else (0.0, 0.0)

        known_fields = {
            "query",
            "location",
            "distance_miles",
            "distance_km",
            "id",
            "duration_seconds",
        }
        extras = {k: v for k, v in data.items() if k not in known_fields}

        return cls(
            query=data.get("query", ""),
            location=location,
            distance_miles=data.get("distance_miles", 0.0),
            distance_km=data.get("distance_km", 0.0),
            id=data.get("id"),
            duration_seconds=data.get("duration_seconds"),
            extras=extras,
        )


@dataclass(slots=True, frozen=True)
class DistanceOrigin(ApiModelMixin):
    """
    An origin point in distance response.

    Attributes:
        query: The original query string for this origin.
        location: The [lat, lng] coordinates as a tuple.
        id: Optional identifier for this origin.
        extras: Additional fields from the API response.
    """

    query: str
    location: Tuple[float, float]
    id: Optional[str] = None
    extras: Dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_api(cls, data: Dict[str, Any]) -> "DistanceOrigin":
        """Create from API response data."""
        location = data.get("location", [0.0, 0.0])
        if isinstance(location, dict):
            location = (location.get("lat", 0.0), location.get("lng", 0.0))
        elif isinstance(location, list):
            location = tuple(location) if len(location) >= 2 else (0.0, 0.0)

        known_fields = {"query", "location", "id"}
        extras = {k: v for k, v in data.items() if k not in known_fields}

        return cls(
            query=data.get("query", ""),
            location=location,
            id=data.get("id"),
            extras=extras,
        )


@dataclass(slots=True, frozen=True)
class DistanceResponse:
    """
    Response from single origin distance calculation (GET /distance).

    Attributes:
        origin: The origin point with coordinates.
        mode: The distance calculation mode used ('straightline' or 'driving').
        destinations: List of destinations with calculated distances.
        warnings: Non-fatal advisories from the API's ``_warnings`` key.
    """

    origin: DistanceOrigin
    mode: str
    destinations: List[DistanceDestination]
    warnings: List[str] = field(default_factory=list)

    @classmethod
    def from_api(cls, data: Dict[str, Any]) -> "DistanceResponse":
        """Create from API response data."""
        origin = DistanceOrigin.from_api(data.get("origin", {}))
        destinations = [
            DistanceDestination.from_api(dest) for dest in data.get("destinations", [])
        ]
        return cls(
            origin=origin,
            mode=data.get("mode", ""),
            destinations=destinations,
            warnings=parse_warnings(data),
        )


@dataclass(slots=True, frozen=True)
class DistanceMatrixResult:
    """
    A single origin result in distance matrix response.

    Attributes:
        origin: The origin point with coordinates.
        destinations: List of destinations with calculated distances.
    """

    origin: DistanceOrigin
    destinations: List[DistanceDestination]

    @classmethod
    def from_api(cls, data: Dict[str, Any]) -> "DistanceMatrixResult":
        """Create from API response data."""
        origin = DistanceOrigin.from_api(data.get("origin", {}))
        destinations = [
            DistanceDestination.from_api(dest) for dest in data.get("destinations", [])
        ]
        return cls(origin=origin, destinations=destinations)


@dataclass(slots=True, frozen=True)
class DistanceMatrixResponse:
    """
    Response from distance matrix calculation (POST /distance-matrix).

    Attributes:
        mode: The distance calculation mode used ('straightline' or 'driving').
        results: List of results, one per origin.
        warnings: Non-fatal advisories from the API's ``_warnings`` key.
    """

    mode: str
    results: List[DistanceMatrixResult]
    warnings: List[str] = field(default_factory=list)

    @classmethod
    def from_api(cls, data: Dict[str, Any]) -> "DistanceMatrixResponse":
        """Create from API response data."""
        results = [
            DistanceMatrixResult.from_api(result) for result in data.get("results", [])
        ]
        return cls(
            mode=data.get("mode", ""),
            results=results,
            warnings=parse_warnings(data),
        )


@dataclass(slots=True, frozen=True)
class DistanceJobStatus:
    """
    Status information for a distance matrix job.

    Attributes:
        state: Current state (e.g., 'ENQUEUED', 'PROCESSING', 'COMPLETED', 'FAILED').
        progress: Completion percentage (0-100).
        message: Optional status message.
    """

    state: str
    progress: int = 0
    message: Optional[str] = None

    @classmethod
    def from_api(cls, data: Dict[str, Any]) -> "DistanceJobStatus":
        """Create from API response data."""
        if isinstance(data, str):
            return cls(state=data)
        return cls(
            state=data.get("state", data.get("status", "")),
            progress=data.get("progress", 0),
            message=data.get("message"),
        )


@dataclass(slots=True, frozen=True)
class DistanceJobResponse:
    """
    Response from creating a distance matrix job.

    Attributes:
        id: The job ID.
        identifier: Unique string identifier for the job.
        status: Current status of the job.
        name: User-provided name for the job.
        created_at: Timestamp when the job was created.
        origins_count: Number of origin coordinates.
        destinations_count: Number of destination coordinates.
        total_calculations: Total number of distance calculations.
        download_url: URL to download results (when completed).
        calculations_completed: Number of completed calculations.
        warnings: Non-fatal advisories from the API's ``_warnings`` key.
        calculation_type: 'matrix' or 'pairs' (None if the API did not send it).
    """

    id: int
    identifier: str
    status: str
    name: str
    created_at: str
    origins_count: int
    destinations_count: int
    total_calculations: int
    download_url: Optional[str] = None
    calculations_completed: Optional[int] = None
    progress: Optional[int] = None
    warnings: List[str] = field(default_factory=list)
    calculation_type: Optional[str] = None

    @classmethod
    def from_api(cls, data: Dict[str, Any]) -> "DistanceJobResponse":
        """Create from API response data."""
        # Warnings sit beside the nested "data" key, so read them first
        warnings = parse_warnings(data)

        # Handle nested "data" key for status responses
        if "data" in data and isinstance(data["data"], dict):
            data = data["data"]

        # Status can be a string or dict
        status = data.get("status", "")
        if isinstance(status, dict):
            status = status.get("state", "")

        return cls(
            id=data.get("id", 0),
            identifier=data.get("identifier", ""),
            status=status,
            name=data.get("name", ""),
            created_at=data.get("created_at", ""),
            origins_count=data.get("origins_count", 0),
            destinations_count=data.get("destinations_count", 0),
            total_calculations=data.get("total_calculations", 0),
            download_url=data.get("download_url"),
            calculations_completed=data.get("calculations_completed"),
            progress=data.get("progress"),
            warnings=warnings,
            calculation_type=data.get("calculation_type"),
        )


# ──────────────────────────────────────────────────────────────────────────────
# Main result objects
# ──────────────────────────────────────────────────────────────────────────────


@dataclass(slots=True, frozen=True)
class GeocodingResult:
    address_components: AddressComponents
    formatted_address: str
    location: Optional[Location]
    accuracy: float
    accuracy_type: str
    source: str
    fields: Optional[GeocodioFields] = None
    # The query as submitted. A string, or a dict for a structured address in
    # a batch request.
    query: Union[str, Dict[str, str]] = ""
    stable_address_key: Optional[str] = None
    match_type: Optional[str] = None
    address_lines: Optional[List[str]] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)
    # This result's ``_warnings`` (e.g. a skipped ffiec append). For batch
    # requests, also the warnings attached to this query's response.
    warnings: List[str] = field(default_factory=list)
    # The caller's key for this query, for a keyed batch request
    # (``client.geocode({"id-1": "…"})``). None otherwise.
    key: Optional[str] = None

    @property
    def matched(self) -> bool:
        """True when the API returned coordinates for this query."""
        return self.location is not None

    @classmethod
    def from_api(
        cls,
        data: Optional[Dict[str, Any]],
        query: Union[str, Dict[str, str]] = "",
        key: Optional[str] = None,
        warnings: Optional[List[str]] = None,
    ) -> "GeocodingResult":
        """
        Build a result from one entry of the API's ``results`` list.

        This is the inverse of :attr:`raw` / :meth:`to_dict`, so a result
        stored as JSON can be turned back into a typed object::

            stored = result.to_dict()
            result = GeocodingResult.from_api(stored)

        An empty or missing ``data`` yields an unmatched result
        (``matched`` is False), which is what a no-match looks like.

        Args:
            data: The JSON object for a single result.
            query: The query this result answers, when known.
            key: The caller's key for a keyed batch request, when known.
            warnings: Warnings to attach ahead of the result's own
                ``_warnings``.
        """
        warnings = list(warnings or [])
        location = data.get("location") if data else None

        if not data or not location:
            data = data or {}
            return cls(
                address_components=AddressComponents.from_api(
                    data.get("address_components") or {}
                ),
                formatted_address=data.get("formatted_address", ""),
                location=None,
                accuracy=data.get("accuracy", 0.0),
                accuracy_type=data.get("accuracy_type", ""),
                source=data.get("source", ""),
                query=query,
                raw=data,
                warnings=warnings + parse_warnings(data),
                key=key,
            )

        return cls(
            address_components=AddressComponents.from_api(
                data.get("address_components") or {}
            ),
            formatted_address=data.get("formatted_address", ""),
            location=Location(lat=location["lat"], lng=location["lng"]),
            accuracy=data.get("accuracy", 0.0),
            accuracy_type=data.get("accuracy_type", ""),
            source=data.get("source", ""),
            fields=GeocodioFields.from_api(data.get("fields")),
            query=query,
            stable_address_key=data.get("stable_address_key"),
            match_type=data.get("match_type"),
            address_lines=data.get("address_lines"),
            raw=data,
            warnings=warnings + parse_warnings(data),
            key=key,
        )

    def to_dict(self) -> Dict[str, Any]:
        """
        The untouched JSON object the API returned for this result.

        Unlike ``dataclasses.asdict()`` this keeps every key the API sent,
        including any the models do not (yet) map. Empty for a query the API
        returned no match for – the full payload is still on
        ``GeocodingResponse.raw``.
        """
        return copy.deepcopy(self.raw)


@dataclass(slots=True, frozen=True)
class GeocodingResponse:
    """
    Top‑level structure returned by client.geocode() / client.reverse().

    Attributes:
        results: Flat list of results, one per submitted query.
        raw: The untouched JSON payload as returned by the API.
        rate_limit: Rate limit state from the response headers, when present.
        warnings: Non-fatal advisories from the API's ``_warnings`` key, e.g.
            an unrecognized field name. For batch requests, the de-duplicated
            warnings from every query's response.
    """

    results: List[GeocodingResult] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)
    rate_limit: Optional[RateLimit] = None
    warnings: List[str] = field(default_factory=list)

    @classmethod
    def from_api(
        cls,
        data: Dict[str, Any],
        query: Union[str, Dict[str, str]] = "",
        rate_limit: Optional[RateLimit] = None,
    ) -> "GeocodingResponse":
        """
        Build a response from a JSON payload returned by the API.

        This is the inverse of :attr:`raw` / :meth:`to_dict`, so a cached
        payload can be turned back into typed results without another
        lookup::

            stored = client.geocode("1109 N Highland St, Arlington VA").to_dict()
            response = GeocodingResponse.from_api(stored)

        Single, batch and keyed-batch payloads from ``geocode()`` and
        ``reverse()`` are all accepted.

        A single-lookup payload with no results – an empty ``results`` list,
        or the API's "no matches found" error body – yields one unmatched
        result (``matched`` is False), the same as an unmatched query in a
        batch.

        Args:
            data: The JSON payload.
            query: For a single lookup, the query that was submitted. Single
                payloads do not carry it, so pass it to have it on the
                result. Ignored for batch payloads, which carry each query.
            rate_limit: Rate limit state to attach, when known.
        """
        results = data.get("results")
        first = results[0] if isinstance(results, list) and results else None

        # Keyed batch: {"results": {"key": {"query": …, "response": {…}}}}
        if isinstance(results, dict):
            entries = [(key, entry) for key, entry in results.items()]
        # Batch: {"results": [{"query": …, "response": {…}}]}
        elif isinstance(first, dict) and "response" in first:
            entries = [(None, entry) for entry in results]
        else:
            entries = None

        if entries is not None:
            parsed: List[GeocodingResult] = []
            batch_warnings = parse_warnings(data)
            for key, entry in entries:
                entry_response = entry.get("response") or {}
                matches = entry_response.get("results") or []
                query_warnings = parse_warnings(entry_response)
                batch_warnings.extend(
                    w for w in query_warnings if w not in batch_warnings
                )
                # An unmatched query (e.g. an unparseable address) keeps its
                # slot so results stay aligned with the submitted queries.
                parsed.append(
                    GeocodingResult.from_api(
                        matches[0] if matches else None,
                        query=entry.get("query", ""),
                        key=key,
                        warnings=query_warnings,
                    )
                )
            return cls(
                results=parsed,
                raw=data,
                rate_limit=rate_limit,
                warnings=batch_warnings,
            )

        # Single lookup
        if results:
            parsed = [GeocodingResult.from_api(res, query=query) for res in results]
        else:
            parsed = [GeocodingResult.from_api(None, query=query)]
        return cls(
            results=parsed,
            raw=data,
            rate_limit=rate_limit,
            warnings=parse_warnings(data),
        )

    def to_dict(self) -> Dict[str, Any]:
        """
        The untouched JSON payload as returned by the API.

        Cache this to avoid re-fetching (and re-paying for) a lookup when a
        new derived column is needed later.
        """
        return copy.deepcopy(self.raw)


@dataclass(slots=True, frozen=True)
class ListProcessingState:
    """
    Constants for list processing states returned by the Geocodio API.
    """

    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    PROCESSING = "PROCESSING"


@dataclass(slots=True, frozen=True)
class ListResponse:
    """
    status, download_url, expires_at are not always present.

    warnings holds non-fatal advisories from the API's ``_warnings`` key.
    """

    id: str
    file: Dict[str, Any]
    status: Optional[Dict[str, Any]] = None
    download_url: Optional[str] = None
    expires_at: Optional[str] = None
    http_response: Optional[httpx.Response] = None
    warnings: List[str] = field(default_factory=list)


@dataclass(slots=True, frozen=True)
class PaginatedResponse:
    """
    Base class for paginated responses.
    """

    current_page: int
    data: List[ListResponse]
    from_: int
    to: int
    path: str
    per_page: int
    first_page_url: str
    next_page_url: Optional[str] = None
    prev_page_url: Optional[str] = None
    warnings: List[str] = field(default_factory=list)
