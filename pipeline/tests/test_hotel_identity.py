"""Tests for canonical hotel identity and duplicate prevention."""
import json
import tempfile
import unittest
from pathlib import Path

from hotel_identity import (
    HotelIdentityConflictError,
    find_local_canonical_slug,
    resolve_existing_slug,
)


class FakeQuery:
    def __init__(self, rows):
        self.rows = rows
        self.filters = {}

    def select(self, _columns):
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def limit(self, _count):
        return self

    def execute(self):
        rows = [
            row for row in self.rows
            if all(str(row.get(key) or "") == str(value) for key, value in self.filters.items())
        ]
        return type("Result", (), {"data": rows[:1]})()


class FakeTable:
    def __init__(self, rows):
        self.rows = rows

    def select(self, _columns):
        return FakeQuery(self.rows)


class FakeSupabase:
    def __init__(self, rows):
        self.rows = rows

    def table(self, _name):
        return FakeTable(self.rows)


class HotelIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.output = root / "pipeline" / "out"
        self.site = root / "data" / "hotels"
        self.output.mkdir(parents=True)
        self.site.mkdir(parents=True)
        self.current = {
            "expedia_id": "103082794",
            "name": "Grand Mercure Imperial Palace Seoul Gangnam",
            "lat": 37.51401,
            "lng": 127.03583,
        }

    def tearDown(self):
        self.temp.cleanup()

    def write_json(self, path, payload):
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    def test_same_expedia_id_reuses_prior_local_slug(self):
        self.write_json(self.output / "old-hotel-slug.json", {
            "info": {
                "expedia_id": "103082794",
                "slug": "old-hotel-slug",
                "name": self.current["name"],
                "lat_lng": [37.51401, 127.03583],
            }
        })
        slug = resolve_existing_slug(
            self.current,
            "new-alias-slug",
            output_dir=self.output,
            site_dir=self.site,
        )
        self.assertEqual(slug, "old-hotel-slug")

    def test_site_record_is_preferred_to_raw_pipeline_alias(self):
        self.write_json(self.output / "raw-alias.json", {
            "info": {"expedia_id": "103082794", "slug": "raw-alias"}
        })
        self.write_json(self.site / "canonical-hotel.json", {
            "expedia_id": "103082794", "slug": "canonical-hotel"
        })
        slug = find_local_canonical_slug(
            self.current, "new-alias", output_dir=self.output, site_dir=self.site
        )
        self.assertEqual(slug, "canonical-hotel")

    def test_slug_owned_by_different_expedia_id_is_blocked(self):
        self.write_json(self.site / "same-slug.json", {
            "expedia_id": "999", "slug": "same-slug"
        })
        with self.assertRaises(HotelIdentityConflictError):
            resolve_existing_slug(
                {**self.current, "expedia_id": "123"},
                "same-slug",
                output_dir=self.output,
                site_dir=self.site,
            )

    def test_legacy_same_slug_with_unverified_name_is_blocked(self):
        self.write_json(self.site / "legacy-slug.json", {
            "slug": "legacy-slug",
            "name_en": "A Different Hotel",
            "lat": 37.6,
            "lng": 127.1,
        })
        with self.assertRaises(HotelIdentityConflictError):
            resolve_existing_slug(
                self.current,
                "legacy-slug",
                output_dir=self.output,
                site_dir=self.site,
            )

    def test_different_id_with_same_name_and_nearby_coordinates_is_blocked(self):
        self.write_json(self.site / "existing-hotel.json", {
            "expedia_id": "999",
            "slug": "existing-hotel",
            "name_en": "Grand Mercure Imperial Palace Seoul",
            "lat": 37.51402,
            "lng": 127.03582,
        })
        with self.assertRaises(HotelIdentityConflictError):
            resolve_existing_slug(
                self.current,
                "new-expedia-slug",
                output_dir=self.output,
                site_dir=self.site,
            )

    def test_supabase_existing_expedia_id_reuses_database_slug(self):
        sb = FakeSupabase([{
            "id": "row-id", "slug": "canonical-db-slug", "expedia_id": "103082794",
            "name_en": self.current["name"], "lat": 37.51401, "lng": 127.03583,
        }])
        slug = resolve_existing_slug(
            self.current, "new-alias",
            output_dir=self.output, site_dir=self.site, supabase=sb
        )
        self.assertEqual(slug, "canonical-db-slug")

    def test_supabase_physical_duplicate_with_different_id_is_blocked(self):
        sb = FakeSupabase([{
            "id": "row-id", "slug": "canonical-db-slug", "expedia_id": "999",
            "name_en": "Grand Mercure Imperial Palace Seoul",
            "lat": 37.51402, "lng": 127.03582,
        }])
        with self.assertRaises(HotelIdentityConflictError):
            resolve_existing_slug(
                self.current, "new-alias",
                output_dir=self.output, site_dir=self.site, supabase=sb
            )

    def test_legacy_supabase_slug_without_id_is_reused(self):
        sb = FakeSupabase([{
            "id": "row-id", "slug": "legacy-slug", "expedia_id": None,
            "name_en": self.current["name"], "lat": 37.51401, "lng": 127.03583,
        }])
        slug = resolve_existing_slug(
            self.current, "legacy-slug",
            output_dir=self.output, site_dir=self.site, supabase=sb
        )
        self.assertEqual(slug, "legacy-slug")


if __name__ == "__main__":
    unittest.main()
