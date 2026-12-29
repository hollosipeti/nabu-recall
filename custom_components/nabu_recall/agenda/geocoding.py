"""Resolve a human-readable route destination to provider-verified coordinates."""
import asyncio
from collections import OrderedDict
from math import hypot
import re
from time import monotonic
import unicodedata
from urllib.parse import urlsplit

DEFAULT_ENDPOINT = "https://photon.komoot.io/api/"
_HOME = {"haza", "otthon", "otthonra"}
_WORK = {"munka", "munkahely", "munkahelyre", "iroda", "irodaba"}
_RAIL = {"hev", "allomas", "palyaudvar", "vasutallomas", "megallo"}
_GENERIC = {"magyarorszag", "hungary", "a", "az"}
COORDINATE_TEXT = re.compile(r"\s*([+-]?\d+(?:\.\d+)?)\s*,\s*([+-]?\d+(?:\.\d+)?)\s*")
_STREET_SHORT = re.compile(r"(?<=\s)(u|krt|sgt)\.?\s*(?=\d)", re.IGNORECASE)
_STREET_NAMES = {"u": "utca", "krt": "körút", "sgt": "sugárút"}
_HOUSE = re.compile(r"\b(utca|út|tér|körút|sugárút|köz|sétány|rakpart|sor|dűlő|fasor|park)\s+"
                    r"(\d+)(?:\s*[/\-]?\s*([a-z])(?!\w))?(?=$|[\s,.;])", re.IGNORECASE)
_HOUSE_VALUE = re.compile(r"\s*(\d+)(?:\s*[/\-]?\s*([a-z]))?\s*\.?\s*", re.IGNORECASE)


def normalize_address(value):
    value = _STREET_SHORT.sub(lambda match: _STREET_NAMES[match[1].casefold()] + " ", value)
    return _HOUSE.sub(lambda match: f"{match[1]} {match[2]}" +
                      ("/" + match[3].upper() if match[3] else ""), value)


def words(value):
    return re.findall(r"[^\W_]+", "".join(char for char in unicodedata.normalize("NFKD", value.casefold())
                                         if not unicodedata.combining(char)))


def travel_label(value):
    return " ".join(words(value))


def home_label(value):
    return travel_label(value) in _HOME


def home_in_title(title):
    parts = words(title)
    return not {"ne", "nem"}.intersection(parts) and any(
        part in _HOME or part.startswith("hazaerkez") or part.startswith("hazaer") for part in parts)


def destination_in_title(title):
    if home_in_title(title):
        return "Otthon"
    parts = words(title)
    if {"ne", "nem"}.intersection(parts):
        return None
    if "munkahelyre" in parts:
        return "Munkahely"
    if "szokasos helyszinre" in " ".join(parts):
        return "Szokásos helyszín"
    return None


def location_key(value):
    label = travel_label(value)
    if label in _HOME:
        return "otthon"
    if label in _WORK:
        return "munkahely"
    return label


def unresolved_location(value):
    return location_key(value) in {"munkahely", "szokasos helyszin", "szokasos cim"}


def valid_endpoint(value):
    if not isinstance(value, str) or len(value) > 300:
        return False
    if not value:
        return True
    try:
        parts = urlsplit(value)
        return bool(parts.scheme == "https" and parts.hostname and not parts.username
                    and not parts.password and not parts.query and not parts.fragment
                    and parts.path.rstrip("/").endswith("/api"))
    except ValueError:
        return False


def coordinate_pair(latitude, longitude):
    if (type(latitude) not in (int, float) or type(longitude) not in (int, float)
            or not -90 <= latitude <= 90 or not -180 <= longitude <= 180):
        return None
    return f"{latitude},{longitude}"


def literal_coordinates(value):
    match = COORDINATE_TEXT.fullmatch(value)
    if match is None:
        return None
    latitude, longitude = map(float, match.groups())
    return value if coordinate_pair(latitude, longitude) else None


def _feature(feature, terms, railway, house):
    if not isinstance(feature, dict):
        return None
    props, geometry = feature.get("properties"), feature.get("geometry")
    if not isinstance(props, dict) or not isinstance(geometry, dict) or geometry.get("type") != "Point":
        return None
    pair = geometry.get("coordinates")
    if not isinstance(pair, list) or len(pair) < 2:
        return None
    point = coordinate_pair(pair[1], pair[0])
    if point is None or railway and (props.get("osm_key") != "railway"
                                     or props.get("osm_value") not in {"station", "halt", "stop"}):
        return None
    names = [words(str(props.get(field) or "")) for field in
             ("name", "street", "city", "district", "state", "housenumber", "postcode")]
    available = {term for name in names for term in name}
    numbers = [term for term in terms if term.isdecimal()]
    if house:
        candidate = _HOUSE_VALUE.fullmatch(str(props.get("housenumber") or "").casefold())
        if not candidate or candidate.groups() != house:
            return None
    elif numbers and (not names[5] or numbers[-1] not in names[5]):
        return None
    if not all(term in available or term.endswith("i") and term[:-1] in available for term in terms):
        return None
    identity = [name for name in names[:2] if name]
    named = max((sum(term in name for term in terms) for name in identity), default=0)
    return named, point, pair[1], pair[0]


def choose_result(data, query, *, railway=False):
    query = normalize_address(query)
    match = _HOUSE.search(query.casefold())
    house = match.groups()[1:] if match else None
    if match:
        query = query[:match.start(2)] + query[match.end():]
    terms = [term for term in words(query) if term not in _GENERIC and (not railway or term not in _RAIL)]
    if not terms:
        return "geocode_not_found", None
    rows = data.get("features") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return "geocode_unavailable", None
    ranked = [point for row in rows if (point := _feature(row, terms, railway, house)) is not None]
    if not ranked:
        return "geocode_not_found", None
    best = max(item[0] for item in ranked)
    top = [item for item in ranked if item[0] == best]
    _, first, latitude, longitude = top[0]
    if any(hypot(other_lat - latitude, other_lon - longitude) > .003
           for _, _, other_lat, other_lon in top[1:]):
        return "geocode_ambiguous", None
    return "ok", first


class Geocoder:
    def __init__(self, request, clock=monotonic):
        self._request = request
        self._clock = clock
        self._lock = asyncio.Lock()
        self._cache = OrderedDict()
        self._next_request = 0

    async def resolve(self, destination, endpoint, country):
        if not endpoint:
            return "geocode_disabled", None
        destination = normalize_address(destination)
        key = (endpoint, country, " ".join(destination.casefold().split()))
        async with self._lock:
            cached = self._cache.get(key)
            if cached and cached[0] > self._clock():
                self._cache.move_to_end(key)
                return cached[1]
            result = await self._resolve(destination, endpoint, country)
            ttl = {"ok": 604800, "geocode_unavailable": 60}.get(result[0], 900)
            self._cache[key] = (self._clock() + ttl, result)
            self._cache.move_to_end(key)
            if len(self._cache) > 512:
                self._cache.popitem(last=False)
            return result

    async def _resolve(self, destination, endpoint, country):
        parts = words(destination)
        railway = bool(set(parts) & _RAIL)
        queries = [destination]
        if _HOUSE.search(destination):
            address, city = (part.strip() for part in destination.split(",", 1)) if "," in destination else ("", "")
            if address and _HOUSE.search(address) and city:
                queries.append(f"{city}, {address}")
        if railway:
            stripped = " ".join(part for part in parts if part not in _RAIL | _GENERIC)
            if stripped:
                queries.append(stripped)
                if stripped.endswith("i"):
                    queries.append(stripped[:-1])
        for query in dict.fromkeys(queries):
            await asyncio.sleep(max(0, self._next_request - self._clock()))
            self._next_request = self._clock() + 1
            params = {"q": query, "limit": 8}
            if country:
                params["countrycode"] = country
            if railway:
                params["osm_tag"] = "railway"
            try:
                async with asyncio.timeout(8):
                    data = await self._request(endpoint, params)
            except (OSError, RuntimeError, TimeoutError, ValueError):
                return "geocode_unavailable", None
            result = choose_result(data, query if railway else destination, railway=railway)
            if result[0] != "geocode_not_found":
                return result
        return "geocode_not_found", None


def for_hass(hass):
    async def request(endpoint, params):
        from aiohttp import ClientError
        from homeassistant.helpers.aiohttp_client import async_get_clientsession

        try:
            async with async_get_clientsession(hass).get(
                    endpoint, params=params, headers={"User-Agent": "Nabu Recall Agenda (github.com/hollosipeti/nabu-recall)"},
                    allow_redirects=False) as response:
                if response.status != 200:
                    raise RuntimeError("geocoder_http_error")
                return await response.json()
        except ClientError:
            raise RuntimeError("geocoder_connection_error") from None

    cache_key = "nabu_recall_agenda_geocoder"
    if cache_key not in hass.data:
        hass.data[cache_key] = Geocoder(request)
    return hass.data[cache_key]
