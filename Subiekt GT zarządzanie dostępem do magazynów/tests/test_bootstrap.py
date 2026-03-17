from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.bootstrap import (
    find_missing_requirements,
    has_module,
    load_requirement_names,
    module_name_for_requirement,
    parse_requirement_name,
)


class BootstrapTests(unittest.TestCase):
    def test_parse_requirement_name_skips_comments(self) -> None:
        self.assertEqual(parse_requirement_name("PySide6>=6.8,<7.0"), "PySide6")
        self.assertEqual(
            parse_requirement_name("pyodbc>=5.1,<6.0 ; platform_system=='Windows'"),
            "pyodbc",
        )
        self.assertIsNone(parse_requirement_name("# komentarz"))

    def test_module_name_for_requirement_uses_overrides(self) -> None:
        self.assertEqual(module_name_for_requirement("PySide6"), "PySide6")
        self.assertEqual(module_name_for_requirement("my-package"), "my_package")

    def test_load_requirement_names_reads_names_from_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            requirements_path = Path(tmp_dir) / "requirements.txt"
            requirements_path.write_text(
                "PySide6>=6.8,<7.0\n# komentarz\npyodbc>=5.1,<6.0\n",
                encoding="utf-8",
            )

            names = load_requirement_names(requirements_path)

            self.assertEqual(names, ["PySide6", "pyodbc"])

    def test_find_missing_requirements_uses_module_checker(self) -> None:
        missing = find_missing_requirements(
            ["PySide6", "pyodbc"],
            module_exists=lambda module_name: module_name == "PySide6",
        )

        self.assertEqual(missing, ["pyodbc"])

    def test_has_module_returns_false_when_find_spec_raises(self) -> None:
        with patch("app.bootstrap.importlib.util.find_spec", side_effect=ModuleNotFoundError):
            self.assertFalse(has_module("PySide6"))


if __name__ == "__main__":
    unittest.main()
