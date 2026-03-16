from __future__ import annotations

import sys
from pathlib import Path

from app.bootstrap import DependencyBootstrapper


PROJECT_DIR = Path(__file__).resolve().parent
REQUIREMENTS_PATH = PROJECT_DIR / "requirements.txt"


def ensure_runtime_dependencies() -> None:
    bootstrapper = DependencyBootstrapper(
        requirements_path=REQUIREMENTS_PATH,
        script_path=Path(__file__).resolve(),
    )
    if not bootstrapper.ensure_dependencies():
        raise SystemExit(1)


ensure_runtime_dependencies()

from PySide6.QtWidgets import QApplication, QMessageBox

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
