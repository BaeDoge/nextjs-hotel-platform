"""목적지 발굴 대기열 중간 저장 테스트."""
import csv
import tempfile
import unittest
from pathlib import Path

from discover import FIELDS, save_queue


class DiscoveryQueueTests(unittest.TestCase):
    def test_saves_confirmed_links_to_csv(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "tokyo.csv"
            rows = [{
                "expedia_id": "22199",
                "name": "InterContinental ANA Tokyo",
                "expedia_url": "https://www.expedia.com/Tokyo-Hotels-InterContinental-ANA-Tokyo.h22199.Hotel-Information",
                "affiliate_url": "https://www.expedia.com/affiliates/example.hc6Sfa8",
            }]

            save_queue(path, rows)

            with path.open("r", encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)
                self.assertEqual(reader.fieldnames, FIELDS)
                self.assertEqual(list(reader), rows)
            self.assertFalse(path.with_name(path.name + ".tmp").exists())

    def test_empty_checkpoint_clears_stale_queue(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "tokyo.csv"
            path.write_text("old stale contents", encoding="utf-8")

            save_queue(path, [])

            with path.open("r", encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)
                self.assertEqual(reader.fieldnames, FIELDS)
                self.assertEqual(list(reader), [])

    def test_checkpoint_replaces_previous_partial_results(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "tokyo.csv"
            first = [{
                "expedia_id": "22199",
                "name": "Hotel A",
                "expedia_url": "https://www.expedia.com/Hotel-A.h22199.Hotel-Information",
                "affiliate_url": "https://www.expedia.com/affiliates/a",
            }]
            second = first + [{
                "expedia_id": "1583214",
                "name": "Hotel B",
                "expedia_url": "https://www.expedia.com/Hotel-B.h1583214.Hotel-Information",
                "affiliate_url": "https://www.expedia.com/affiliates/b",
            }]

            save_queue(path, first)
            save_queue(path, second)

            with path.open("r", encoding="utf-8-sig", newline="") as file:
                self.assertEqual(len(list(csv.DictReader(file))), 2)


if __name__ == "__main__":
    unittest.main()
