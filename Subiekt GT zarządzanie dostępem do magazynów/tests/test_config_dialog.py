from __future__ import annotations

import os
import unittest
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication

    from app.config import AppConfig, DatabaseProfile
    from app.config_dialog import ConfigDialog
except Exception as exc:  # pragma: no cover - zalezne od srodowiska
    QApplication = None
    IMPORT_ERROR = exc
else:  # pragma: no cover - zalezne od srodowiska
    IMPORT_ERROR = None


@unittest.skipIf(QApplication is None, f"PySide6 unavailable: {IMPORT_ERROR}")
class ConfigDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_switching_profiles_keeps_labels_bound_to_profile_ids(self) -> None:
        first = DatabaseProfile.create_blank("Profil pierwszy")
        first.server = "SQLHOST01"
        first.database = "DB_A"

        second = DatabaseProfile.create_blank("Profil drugi")
        second.server = "SQLHOST02"
        second.database = "DB_B"

        config = AppConfig(selected_profile_id=first.id, profiles=[first, second])
        dialog = ConfigDialog(
            store=Mock(),
            config=config,
            db_client=Mock(),
            logger=Mock(),
        )

        try:
            dialog.name_edit.setText("Profil pierwszy po zmianie")
            dialog.profile_list.setCurrentRow(1)
            self.app.processEvents()

            updated_first = dialog.config.find_profile(first.id)

            self.assertIsNotNone(updated_first)
            self.assertEqual(updated_first.name, "Profil pierwszy po zmianie")
            self.assertEqual(dialog.profile_list.item(0).text(), "Profil pierwszy po zmianie")
            self.assertEqual(dialog.profile_list.item(1).text(), "Profil drugi")
            self.assertEqual(dialog.current_profile_id, second.id)
            self.assertEqual(dialog.name_edit.text(), "Profil drugi")
        finally:
            dialog.close()
            dialog.deleteLater()


if __name__ == "__main__":
    unittest.main()
