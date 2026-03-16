from __future__ import annotations

import sys

try:
    from PySide6.QtWidgets import QApplication, QMessageBox
except Exception as exc:  # pragma: no cover - zalezne od srodowiska
    raise SystemExit(
        "Brak biblioteki PySide6. Zainstaluj zaleznosci poleceniem: pip install -r requirements.txt"
    ) from exc

from app.config import ConfigStore
from app.database import DatabaseClient
from app.exceptions import ExceptionCatcher
from app.logging_setup import configure_logging
from app.main_window import MainWindow


class SafeApplication(QApplication):
    def __init__(self, argv: list[str], catcher: ExceptionCatcher):
        super().__init__(argv)
        self.catcher = catcher

    def notify(self, receiver, event):  # pragma: no cover - zalezne od GUI
        try:
            return super().notify(receiver, event)
        except Exception:
            self.catcher.capture_current()
            return False


def main() -> int:
    logger = configure_logging()
    catcher = ExceptionCatcher(logger)
    catcher.install()

    store = ConfigStore()
    store.write_example_if_missing()

    app = SafeApplication(sys.argv, catcher)
    app.setStyle("Fusion")

    window = MainWindow(store, DatabaseClient(logger), logger)

    def show_critical_error(_details: str) -> None:
        QMessageBox.critical(
            QApplication.activeWindow(),
            "Krytyczny błąd aplikacji",
            "Wystąpił nieobsłużony wyjątek. Szczegóły zostały zapisane w katalogu logs.",
        )

    catcher.on_exception = show_critical_error

    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
