from __future__ import annotations

import unittest
from unittest.mock import patch

from app.config import DatabaseProfile
from app.database import DatabaseClient, DatabaseClientError, render_sql_template
from app.logging_setup import configure_logging


class SqlTemplateTests(unittest.TestCase):
    def test_render_sql_template_replaces_placeholders(self) -> None:
        sql, params = render_sql_template(
            "SELECT * FROM demo WHERE symbol = {{warehouse_symbol}} AND user_id = {{user_id}}",
            {
                "warehouse_symbol": "KOS",
                "user_id": 79,
            },
        )

        self.assertEqual(
            sql,
            "SELECT * FROM demo WHERE symbol = ? AND user_id = ?",
        )
        self.assertEqual(params, ["KOS", 79])

    def test_render_sql_template_raises_for_missing_values(self) -> None:
        with self.assertRaises(DatabaseClientError):
            render_sql_template(
                "SELECT * FROM demo WHERE symbol = {{warehouse_symbol}}",
                {},
            )

    def test_connection_string_uses_trusted_connection_for_windows_auth(self) -> None:
        profile = DatabaseProfile.create_default()
        profile.database = "WIP"
        profile.authentication_mode = "windows"
        client = DatabaseClient(configure_logging())

        connection_string = client._connection_string(profile)

        self.assertIn("Trusted_Connection=yes", connection_string)
        self.assertNotIn("UID=", connection_string)

    def test_connection_string_uses_uid_and_pwd_for_sql_auth(self) -> None:
        profile = DatabaseProfile.create_default()
        profile.database = "WIP"
        profile.authentication_mode = "sql_server"
        profile.username = "sa"
        profile.password = "secret"
        client = DatabaseClient(configure_logging())

        connection_string = client._connection_string(profile)

        self.assertIn("UID=sa", connection_string)
        self.assertIn("PWD=secret", connection_string)

    @patch("app.database.pyodbc")
    def test_connect_raises_example_profile_message_for_default_profile(self, pyodbc_module) -> None:
        profile = DatabaseProfile.create_default()
        client = DatabaseClient(configure_logging())
        pyodbc_module.connect.side_effect = Exception(
            "Error Locating Server/Instance Specified; Server is not found or not accessible."
        )

        with self.assertRaises(DatabaseClientError) as context:
            client._connect(profile)

        self.assertIn("przykładowy profil połączenia", str(context.exception).casefold())

    @patch("app.database.pyodbc")
    def test_connect_raises_friendly_server_message_for_custom_profile(self, pyodbc_module) -> None:
        profile = DatabaseProfile.create_default()
        profile.name = "Produkcyjny WIP"
        profile.server = "virtiv005\\INSERTGT"
        client = DatabaseClient(configure_logging())
        pyodbc_module.connect.side_effect = Exception(
            "Error Locating Server/Instance Specified; Server is not found or not accessible."
        )

        with self.assertRaises(DatabaseClientError) as context:
            client._connect(profile)

        self.assertIn("virtiv005\\INSERTGT", str(context.exception))
        self.assertIn("Nie można połączyć się z serwerem SQL", str(context.exception))


if __name__ == "__main__":
    unittest.main()
