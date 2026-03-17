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


if __name__ == "__main__":
    unittest.main()
