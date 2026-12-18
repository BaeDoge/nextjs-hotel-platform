"""Manual hotel data deployment inventory tests."""
from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from git_deploy import _hotel_slug_from_path, pending_hotel_updates


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True)


class ManualRepositoryPushTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        git(self.root, "init", "-b", "main")
        git(self.root, "config", "user.name", "Pipeline Test")
        git(self.root, "config", "user.email", "pipeline-test@example.invalid")

        (self.root / "data" / "hotels").mkdir(parents=True)
        (self.root / "public" / "hotels" / "old-hotel").mkdir(parents=True)
        (self.root / "data" / "hotels" / "old-hotel.json").write_text(
            json.dumps({"slug": "old-hotel", "name_ko": "기존 호텔"}),
            encoding="utf-8",
        )
        (self.root / "public" / "hotels" / "old-hotel" / "cover.jpg").write_bytes(b"old")
        (self.root / "data" / "hotels" / "deleted-hotel.json").write_text(
            json.dumps({"slug": "deleted-hotel"}),
            encoding="utf-8",
        )
        git(self.root, "add", "data", "public")
        git(self.root, "commit", "-m", "seed hotel data")

    def tearDown(self):
        self.temp.cleanup()

    def test_slug_detection_handles_json_images_and_rejects_other_paths(self):
        self.assertEqual(_hotel_slug_from_path("data/hotels/osaka-hotel.json"), "osaka-hotel")
        self.assertEqual(_hotel_slug_from_path("public/hotels/osaka-hotel/cover.webp"), "osaka-hotel")
        self.assertIsNone(_hotel_slug_from_path("data/hotels/readme.md"))
        self.assertIsNone(_hotel_slug_from_path("README.md"))

    def test_inventory_groups_modified_new_and_deleted_files_by_hotel(self):
        (self.root / "data" / "hotels" / "old-hotel.json").write_text(
            json.dumps({"slug": "old-hotel", "name_ko": "기존 호텔 수정"}),
            encoding="utf-8",
        )
        (self.root / "public" / "hotels" / "old-hotel" / "cover.jpg").write_bytes(b"updated")
        (self.root / "data" / "hotels" / "deleted-hotel.json").unlink()

        (self.root / "data" / "hotels" / "new-hotel.json").write_text(
            json.dumps({"slug": "new-hotel", "name_ko": "신규 호텔"}),
            encoding="utf-8",
        )
        (self.root / "public" / "hotels" / "new-hotel").mkdir()
        (self.root / "public" / "hotels" / "new-hotel" / "cover.webp").write_bytes(b"image")

        summary = pending_hotel_updates(self.root)
        self.assertEqual(summary["slugs"], ["deleted-hotel", "new-hotel", "old-hotel"])
        self.assertEqual(summary["names"]["new-hotel"], "신규 호텔")
        self.assertIn("data/hotels/deleted-hotel.json", summary["paths"])
        self.assertIn("public/hotels/new-hotel/cover.webp", summary["paths"])
        self.assertEqual(summary["unknown_paths"], [])

    def test_inventory_reports_unrecognized_files_and_unrelated_staged_changes(self):
        (self.root / "data" / "hotels" / "notes.txt").write_text("manual note", encoding="utf-8")
        (self.root / "README.md").write_text("unrelated staged change", encoding="utf-8")
        git(self.root, "add", "README.md")

        summary = pending_hotel_updates(self.root)
        self.assertIn("data/hotels/notes.txt", summary["unknown_paths"])
        self.assertIn("README.md", summary["unrelated_staged"])


if __name__ == "__main__":
    unittest.main()
