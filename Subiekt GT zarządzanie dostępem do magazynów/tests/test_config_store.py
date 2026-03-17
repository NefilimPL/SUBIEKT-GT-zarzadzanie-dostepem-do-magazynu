from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.config import AppConfig, ConfigStore, DatabaseProfile
from app.defaults import DEFAULT_SQL, LEGACY_DEFAULT_SQL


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
                "database": "DEMO_DB",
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
        profile.server = "sql-host-test"

        self.assertFalse(profile.is_example_profile)

    def test_create_blank_profile_has_empty_server_and_database(self) -> None:
        profile = DatabaseProfile.create_blank()

        self.assertEqual(profile.server, "")
        self.assertEqual(profile.database, "")
        self.assertFalse(profile.is_example_profile)

    def test_find_profile_by_connection_matches_existing_profile(self) -> None:
        existing = DatabaseProfile.create_blank("Produkcyjny")
        existing.server = "SQLHOST01"
        config = AppConfig(selected_profile_id=existing.id, profiles=[existing])

        candidate = DatabaseProfile.create_blank("Inna nazwa")
        candidate.server = "sqlhost01"

        matched = config.find_profile_by_connection(candidate)

        self.assertIs(matched, existing)

    def test_visible_databases_are_normalized_when_loading_profile(self) -> None:
        profile = DatabaseProfile.from_dict(
            {
                "id": "profile",
                "name": "Produkcyjny",
                "server": "SQLHOST01",
                "database": "DEMO_DB",
                "visible_databases": [" DEMO_DB ", "archiwum", "Archiwum", "", "  "],
                "sql": {},
            }
        )

        self.assertEqual(profile.visible_databases, ["DEMO_DB", "archiwum"])

    def test_filter_available_databases_returns_all_when_no_filter_is_set(self) -> None:
        profile = DatabaseProfile.create_blank("Produkcyjny")
        names = profile.filter_available_databases(["DEMO_DB", "archiwum", "Archiwum", ""])

        self.assertEqual(names, ["DEMO_DB", "archiwum"])

    def test_filter_available_databases_uses_selected_visible_databases(self) -> None:
        profile = DatabaseProfile.create_blank("Produkcyjny")
        profile.database = "DEMO_DB"
        profile.visible_databases = ["ARCHIWUM"]

        names = profile.filter_available_databases(["DEMO_DB", "ARCHIWUM", "TEST_DB"])

        self.assertEqual(names, ["ARCHIWUM", "DEMO_DB"])

    def test_legacy_default_user_queries_are_migrated_to_current_defaults(self) -> None:
        profile = DatabaseProfile.from_dict(
            {
                "id": "profile",
                "name": "Produkcyjny",
                "server": "SQLHOST01",
                "database": "DEMO_DB",
                "sql": LEGACY_DEFAULT_SQL,
            }
        )

        self.assertEqual(profile.sql.list_all_users, DEFAULT_SQL["list_all_users"])
        self.assertEqual(
            profile.sql.list_users_with_access,
            DEFAULT_SQL["list_users_with_access"],
        )
        self.assertEqual(
            profile.sql.list_users_without_access,
            DEFAULT_SQL["list_users_without_access"],
        )


if __name__ == "__main__":
    unittest.main()
