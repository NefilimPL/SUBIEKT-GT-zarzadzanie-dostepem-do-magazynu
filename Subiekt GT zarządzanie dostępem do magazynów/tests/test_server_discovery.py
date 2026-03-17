from __future__ import annotations

import unittest

from app.server_discovery import (
    build_server_candidates,
    discover_sql_server_candidates,
    parse_sql_instance_names,
)


class ServerDiscoveryTests(unittest.TestCase):
    def test_parse_sql_instance_names_reads_registry_output(self) -> None:
        output = (
            "HKEY_LOCAL_MACHINE\\SOFTWARE\\Microsoft\\Microsoft SQL Server\\Instance Names\\SQL\n"
            "    MSSQLSERVER    REG_SZ    MSSQL16.MSSQLSERVER\n"
            "    SQLEXPRESS     REG_SZ    MSSQL16.SQLEXPRESS\n"
        )

        instances = parse_sql_instance_names(output)

        self.assertEqual(instances, ["MSSQLSERVER", "SQLEXPRESS"])

    def test_build_server_candidates_includes_named_instance_aliases(self) -> None:
        candidates = build_server_candidates("SQLHOST01", ["MSSQLSERVER", "SQLEXPRESS"])

        self.assertIn("SQLHOST01", candidates)
        self.assertIn("SQLHOST01\\SQLEXPRESS", candidates)
        self.assertIn(".\\SQLEXPRESS", candidates)

    def test_discover_sql_server_candidates_uses_registry_instances(self) -> None:
        def fake_runner(command: list[str]) -> str:
            if "Instance Names\\SQL" not in command[-1]:
                return ""
            return (
                "HKEY_LOCAL_MACHINE\\SOFTWARE\\Microsoft\\Microsoft SQL Server\\Instance Names\\SQL\n"
                "    MSSQLSERVER    REG_SZ    MSSQL16.MSSQLSERVER\n"
                "    TESTAPP       REG_SZ    MSSQL16.TESTAPP\n"
            )

        candidates = discover_sql_server_candidates(
            env={"COMPUTERNAME": "SQLHOST01"},
            command_runner=fake_runner,
        )

        self.assertIn("SQLHOST01", candidates)
        self.assertIn("SQLHOST01\\TESTAPP", candidates)
        self.assertIn("localhost\\TESTAPP", candidates)


if __name__ == "__main__":
    unittest.main()
