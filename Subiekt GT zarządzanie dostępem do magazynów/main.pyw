from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from app.bootstrap import DependencyBootstrapper


SCRIPT_PATH = Path(__file__).resolve()
PROJECT_DIR = SCRIPT_PATH.parent
REQUIREMENTS_PATH = PROJECT_DIR / "requirements.txt"


if __name__ == "__main__" and sys.platform == "win32" and sys.prefix == sys.base_prefix:
    # Explorer opens .pyw with the registered Python, which may be outside the project environment.
    executable_name = "pythonw.exe" if Path(sys.executable).stem.lower() == "pythonw" else "python.exe"
    project_python = PROJECT_DIR / ".venv" / "Scripts" / executable_name
    if project_python.is_file():
        raise SystemExit(subprocess.call([str(project_python), str(SCRIPT_PATH), *sys.argv[1:]]))


def ensure_runtime_dependencies() -> None:
    bootstrapper = DependencyBootstrapper(
        requirements_path=REQUIREMENTS_PATH,
        script_path=SCRIPT_PATH,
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
