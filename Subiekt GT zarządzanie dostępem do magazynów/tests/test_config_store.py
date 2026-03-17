from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.config import AppConfig, ConfigStore, DatabaseProfile


class ConfigStoreTests(unittest.TestCase):
    def test_load_creates_default_config_when_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base = Path(tmp_dir)
            store = ConfigStore(
                path=base / "config.json",
                example_path=base / "config.example.json",
            )
            config = store.load()

            self.assertIsInstance(config, AppConfig)
            self.assertTrue((base / "config.json").exists())
            self.assertTrue((base / "config.example.json").exists())
            self.assertEqual(len(config.profiles), 1)

    def test_legacy_use_windows_auth_is_migrated_to_authentication_mode(self) -> None:
        profile = DatabaseProfile.from_dict(
            {
                "id": "legacy",
                "name": "Legacy",
                "server": ".\\SQLEXPRESS",
                "database": "WIP",
                "use_windows_auth": False,
                "sql": {},
            }
        )

        self.assertEqual(profile.authentication_mode, "sql_server")
        self.assertFalse(profile.uses_windows_auth)

    def test_create_default_profile_is_marked_as_example(self) -> None:
        profile = DatabaseProfile.create_default()

        self.assertTrue(profile.is_example_profile)

    def test_profile_with_custom_server_is_not_marked_as_example(self) -> None:
        profile = DatabaseProfile.create_default()
        profile.server = "virtiv005"

        self.assertFalse(profile.is_example_profile)

    def test_create_blank_profile_has_empty_server_and_database(self) -> None:
        profile = DatabaseProfile.create_blank()

        self.assertEqual(profile.server, "")
        self.assertEqual(profile.database, "")
        self.assertFalse(profile.is_example_profile)

    def test_find_profile_by_connection_matches_existing_profile(self) -> None:
        existing = DatabaseProfile.create_blank("Produkcyjny")
        existing.server = "VIRTVIV005"
        config = AppConfig(selected_profile_id=existing.id, profiles=[existing])

        candidate = DatabaseProfile.create_blank("Inna nazwa")
        candidate.server = "virtviv005"

        matched = config.find_profile_by_connection(candidate)

        self.assertIs(matched, existing)

    def test_visible_databases_are_normalized_when_loading_profile(self) -> None:
        profile = DatabaseProfile.from_dict(
            {
                "id": "profile",
                "name": "Produkcyjny",
                "server": "VIRTVIV005",
                "database": "WIP",
                "visible_databases": [" WIP ", "demo", "Demo", "", "  "],
                "sql": {},
            }
        )

        self.assertEqual(profile.visible_databases, ["WIP", "demo"])

    def test_filter_available_databases_returns_all_when_no_filter_is_set(self) -> None:
        profile = DatabaseProfile.create_blank("Produkcyjny")
        names = profile.filter_available_databases(["WIP", "demo", "Demo", ""])

        self.assertEqual(names, ["WIP", "demo"])

    def test_filter_available_databases_uses_selected_visible_databases(self) -> None:
        profile = DatabaseProfile.create_blank("Produkcyjny")
        profile.database = "WIP"
        profile.visible_databases = ["DEMO"]

        names = profile.filter_available_databases(["WIP", "DEMO", "TEST"])

        self.assertEqual(names, ["DEMO", "WIP"])


if __name__ == "__main__":
    unittest.main()
