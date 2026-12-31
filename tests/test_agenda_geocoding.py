"""Geocoding accepts only matching provider results and caches them per query."""
import asyncio
import unittest
from unittest.mock import AsyncMock

from test_agenda_phase1 import models
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

spec = spec_from_file_location("agenda_geocoding_test", Path(models.__file__).with_name("geocoding.py"))
geo = module_from_spec(spec)
spec.loader.exec_module(geo)
calendar_spec = spec_from_file_location("agenda_calendar_ranges_test",
                                       Path(models.__file__).parents[1] / "calendar_ranges.py")
calendar_ranges = module_from_spec(calendar_spec)
calendar_spec.loader.exec_module(calendar_ranges)


def feature(name, city, lon, *, street="", number="", rail=False):
    return {"properties": {"name": name, "street": street, "city": city, "housenumber": number,
                           "osm_key": "railway" if rail else "place", "osm_value": "station" if rail else "yes"},
            "geometry": {"type": "Point", "coordinates": [lon, 47.5]}}


class GeocodingTests(unittest.IsolatedAsyncioTestCase):
    async def test_arcgis_is_only_used_when_photon_cannot_verify_the_address(self):
        label = "Mintaváros, Példa utca 8/A"
        point = {"attributes": {"Addr_type": "PointAddress", "AddNum": "8a", "StName": "Példa",
                                "StType": "utca", "City": "Mintaváros"},
                 "location": {"x": 19.042, "y": 47.5}}
        exact = feature("", "Mintaváros", 19.045, street="Példa utca", number="8/A")
        ambiguous = feature("", "Mintaváros", 19.15, street="Példa utca", number="8/A")
        for photon, expected, fallback in (
                ({"features": [exact]}, "47.5,19.045", False),
                ({"features": [exact, ambiguous]}, "47.5,19.042", True),
                (TimeoutError(), "47.5,19.042", True)):
            with self.subTest(fallback=fallback, photon=photon):
                request = AsyncMock(side_effect=[photon, {"candidates": [point]}])
                adapter = geo.Geocoder(request)
                self.assertEqual(await adapter.resolve(label, geo.DEFAULT_ENDPOINT, "HU", arcgis_fallback=True),
                                 ("ok", expected))
                self.assertEqual([call.args[0] for call in request.await_args_list],
                                 [geo.DEFAULT_ENDPOINT, geo.ARCGIS_ENDPOINT] if fallback else [geo.DEFAULT_ENDPOINT])
        request = AsyncMock()
        self.assertEqual(await geo.Geocoder(request).resolve(label, "", "HU", arcgis_fallback=True),
                         ("geocode_disabled", None))
        request.assert_not_awaited()

    async def test_arcgis_fallback_requires_opt_in_and_exact_address_point(self):
        wrong_photon = feature("", "Mintaváros", 19.04, street="Másik utca", number="8/A")
        point = {"attributes": {"Addr_type": "PointAddress", "AddNum": "8a", "StName": "Példa",
                                "StType": "utca", "City": "Mintaváros"},
                 "location": {"x": 19.042, "y": 47.5}}
        async def request(url, params):
            return {"candidates": [point]} if url == geo.ARCGIS_ENDPOINT else {"features": [wrong_photon]}
        service = AsyncMock(side_effect=request)
        adapter = geo.Geocoder(service)
        adapter._next_request = -100
        variants = ("Példa u. 8/A, Mintaváros", "Mintaváros, Példa utca 8/A",
                    "Mintaváros, Példa utca 8A", "Mintaváros, Példa utca 8 A")
        for label in variants:
            self.assertEqual(await adapter.resolve(label, geo.DEFAULT_ENDPOINT, "HU"),
                             ("geocode_not_found", None))
        self.assertNotIn(geo.ARCGIS_ENDPOINT, [call.args[0] for call in service.await_args_list])
        self.assertEqual(await adapter.resolve(variants[0], geo.DEFAULT_ENDPOINT, "HU", arcgis_fallback=True),
                         ("ok", "47.5,19.042"))
        for label in variants:
            self.assertEqual(geo.choose_arcgis({"candidates":[point]}, label), ("ok", "47.5,19.042"))
        self.assertEqual(sum(call.args[0] == geo.ARCGIS_ENDPOINT for call in service.await_args_list), 1)
        self.assertTrue(all(result == ("geocode_not_found", None) for _, result in adapter._cache.values()))
        for wrong in ("8", "8/B"):
            self.assertEqual(geo.choose_arcgis({"candidates": [point]}, f"Mintaváros, Példa utca {wrong}"),
                             ("geocode_not_found", None))
        point["attributes"]["Addr_type"] = "StreetAddress"
        self.assertEqual(geo.choose_arcgis({"candidates": [point]}, variants[0]), ("geocode_not_found", None))

    async def test_hungarian_lettered_house_number_requires_exact_suffix(self):
        wrong = feature("", "Mintaváros", 19.04, street="Példa utca", number="8")
        wrong_letter = feature("", "Mintaváros", 19.041, street="Példa utca", number="8/B")
        right = feature("", "Mintaváros", 19.042, street="Példa utca", number="8A")
        for label in ("Példa u. 8/A, Mintaváros", "Mintaváros, Példa utca 8 A",
                      "Mintaváros, Példa u8A"):
            self.assertEqual(geo.choose_result({"features": [wrong, wrong_letter]}, label),
                             ("geocode_not_found", None))
            self.assertEqual(geo.choose_result({"features": [wrong, wrong_letter, right]}, label),
                             ("ok", "47.5,19.042"))

    def test_workplace_address_with_utja_and_trailing_postcode(self):
        self.assertEqual(geo.destination_in_title("Próba Apa érjen a munkahelyére"), "Munkahely")
        labels = ("Mintaváros, Példa útja 64/A, 1234", "1234 Mintaváros, Példa útja 64/A")
        match = feature("", "Mintaváros", 19.042, street="Példa útja", number="64/A")
        match["properties"]["postcode"] = "1234"
        arcgis = {"attributes": {"Addr_type": "PointAddress", "StName": "Példa", "StType": "útja",
                                 "City": "Mintaváros", "Postal": "1234", "AddNum": "64/A"},
                  "location": {"x": 19.042, "y": 47.5}}
        for label in labels:
            self.assertEqual(geo.choose_result({"features": [match]}, label), ("ok", "47.5,19.042"))
            self.assertEqual(geo.choose_arcgis({"candidates": [arcgis]}, label), ("ok", "47.5,19.042"))
            for wrong in (label.replace("64/A", "64/B"), label.replace("1234", "1235")):
                self.assertEqual(geo.choose_result({"features": [match]}, wrong), ("geocode_not_found", None))
                self.assertEqual(geo.choose_arcgis({"candidates": [arcgis]}, wrong), ("geocode_not_found", None))

    def test_postcode_is_checked_separately_from_house_number(self):
        label = "Szentendre, Vasúti Villasor, 2000 Magyarország"
        street = feature("Vasúti Villasor", "Szentendre", 19.045)
        street["properties"]["postcode"] = "2000"
        wrong_postcode = feature("Vasúti Villasor", "Szentendre", 19.046, number="2000")
        wrong_postcode["properties"]["postcode"] = "2001"
        for address in (label, "2000 Szentendre, Vasúti Villasor"):
            self.assertEqual(geo.choose_result({"features": [wrong_postcode]}, address),
                             ("geocode_not_found", None))
            self.assertEqual(geo.choose_result({"features": [wrong_postcode, street]}, address),
                             ("ok", "47.5,19.045"))
        numbered_street = feature("Példa utca", "Szentendre", 19.047)
        numbered_street["properties"]["postcode"] = "2000"
        self.assertEqual(geo.choose_result({"features": [numbered_street]}, "Szentendre, Példa utca 2000"),
                         ("geocode_not_found", None))
        numbered_street["properties"]["housenumber"] = "2000"
        self.assertEqual(geo.choose_result({"features": [numbered_street]}, "Szentendre, Példa utca 2000"),
                         ("ok", "47.5,19.047"))
        house = feature("", "Szentendre", 19.047, street="Példa utca", number="8/A")
        house["properties"]["postcode"] = "2000"
        self.assertEqual(geo.choose_result({"features": [house]},
                         "Szentendre, Példa utca 8/B, 2000 Magyarország"), ("geocode_not_found", None))
        self.assertEqual(geo.choose_result({"features": [house]},
                         "Szentendre, Példa utca 8/A, 2000 Magyarország"), ("ok", "47.5,19.047"))

    async def test_hungarian_place_and_numbered_address_use_provider_coordinates(self):
        rows = [feature("Nyugati tér", "Budapest", 19.04),
                feature("Nyugati pályaudvar", "Budapest", 19.05, rail=True)]
        self.assertEqual(geo.choose_result({"features": rows}, "Budapesti Nyugati pályaudvar", railway=True),
                         ("ok", "47.5,19.05"))
        self.assertEqual(geo.choose_result({"features": rows}, "Budapest, Nyugati tér, Magyarország"),
                         ("ok", "47.5,19.04"))
        addresses = [feature("", "Budapest", 19.045, street="Szent György tér", number="2")]
        self.assertEqual(geo.choose_result({"features": addresses}, "Budapest, Szent György tér 2"),
                         ("ok", "47.5,19.045"))
        self.assertEqual(geo.choose_result({"features": addresses}, "Budapest, Szent György tér 3"),
                         ("geocode_not_found", None))

    async def test_abbreviated_street_uses_same_resolved_coordinates_and_cache(self):
        rows = [feature("", "Budapest", 19.045, street="Fő utca", number="12")]
        request = AsyncMock(return_value={"features": rows})
        adapter = geo.Geocoder(request)
        for label in ("Budapest, Fő u. 12.", "Budapest, Fő u12.", "Budapest, Fő utca 12."):
            self.assertEqual(await adapter.resolve(label, geo.DEFAULT_ENDPOINT, "HU"), ("ok", "47.5,19.045"))
        request.assert_awaited_once()
        self.assertEqual(request.await_args.args[1]["q"], "Budapest, Fő utca 12.")

    async def test_serialized_cache_and_ambiguity(self):
        first = feature("Példa intézmény", "Budapest", 19.0)
        second = feature("Példa intézmény", "Budapest", 19.2)
        request = AsyncMock(return_value={"features": [first, second]})
        adapter = geo.Geocoder(request)
        params = ("Példa intézmény", geo.DEFAULT_ENDPOINT, "HU")
        result = await asyncio.gather(adapter.resolve(*params), adapter.resolve(*params))
        self.assertEqual(result, [("geocode_ambiguous", None)] * 2)
        request.assert_awaited_once()
        self.assertEqual(request.await_args.args[1]["countrycode"], "HU")

    def test_explicit_home_request_and_legacy_waze_options(self):
        self.assertTrue(calendar_ranges.home_arrival("Írd be a naptárba, hogy Apa érjen haza ma 11 órára"))
        self.assertFalse(calendar_ranges.home_arrival("Írd be az „Apa érjen haza” című eseményt"))
        self.assertFalse(calendar_ranges.home_arrival("Apa érjen haza, de helyszín nélkül írd be."))
        config = models.configuration({"waze": {"region": "eu", "position_max_age_minutes": 60},
            "locations": {"office": {"name": "Iroda", "waze_destination": "Teszt cím"}}})
        self.assertEqual(config.geocoder_url, geo.DEFAULT_ENDPOINT)
        self.assertEqual(config.destination("munkahelyre"), ("ok", "Teszt cím"))

        self.assertEqual(geo.destination_in_title("Apa érjen a munkahelyre"), "Munkahely")
        self.assertEqual(geo.destination_in_title("Apa érjen a szokásos helyszínre"), "Szokásos helyszín")
        self.assertIsNone(geo.destination_in_title("Apa ne menjen a munkahelyre"))
        self.assertIsNone(geo.literal_coordinates("91,19"))
