from __future__ import annotations

import unittest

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


if __name__ == "__main__":
    unittest.main()
