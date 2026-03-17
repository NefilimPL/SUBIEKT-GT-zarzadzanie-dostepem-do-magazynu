from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable


MODULE_NAME_OVERRIDES = {
    "PySide6": "PySide6",
    "pyodbc": "pyodbc",
}
BOOTSTRAP_RETRY_FLAG = "SUBIEKT_DEPENDENCIES_INSTALL_ATTEMPTED"


def parse_requirement_name(line: str) -> str | None:
    stripped = line.split("#", 1)[0].split(";", 1)[0].strip()
    if not stripped:
        return None
    match = re.match(r"([A-Za-z0-9_.-]+)", stripped)
    return match.group(1) if match else None


def module_name_for_requirement(requirement_name: str) -> str:
    return MODULE_NAME_OVERRIDES.get(requirement_name, requirement_name.replace("-", "_"))


def load_requirement_names(requirements_path: Path) -> list[str]:
    if not requirements_path.exists():
        return []
    names: list[str] = []
    for line in requirements_path.read_text(encoding="utf-8").splitlines():
        name = parse_requirement_name(line)
        if name:
            names.append(name)
    return names


def find_missing_requirements(
    requirement_names: list[str],
    module_exists: Callable[[str], bool] | None = None,
) -> list[str]:
    checker = module_exists or (lambda module_name: importlib.util.find_spec(module_name) is not None)
    missing: list[str] = []
    for requirement_name in requirement_names:
        module_name = module_name_for_requirement(requirement_name)
        if not checker(module_name):
            missing.append(requirement_name)
    return missing


def has_module(module_name: str) -> bool:
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


class DependencyBootstrapper:
    def __init__(self, requirements_path: Path, script_path: Path):
        self.requirements_path = requirements_path
        self.script_path = script_path

    def ensure_dependencies(self) -> bool:
        requirement_names = load_requirement_names(self.requirements_path)
        missing = find_missing_requirements(requirement_names)
        if not missing:
            return True

        if os.environ.get(BOOTSTRAP_RETRY_FLAG) == "1":
            self._show_error(
                "Brakujące zależności",
                self._missing_message(missing)
                + "\n\nAutomatyczna instalacja została już podjęta. "
                "Sprawdź połączenie z internetem i uruchom aplikację ponownie.",
            )
            return False

        if not self._ask_for_install(missing):
            self._show_error(
                "Instalacja anulowana",
                self._missing_message(missing)
                + "\n\nBez tych pakietów aplikacja nie może zostać uruchomiona.",
            )
            return False

        install_result = self._install_requirements()
        if not install_result[0]:
            self._show_error(
                "Błąd instalacji",
                "Nie udało się zainstalować wymaganych pakietów.\n\n"
                f"{install_result[1]}",
            )
            return False

        self._show_info(
            "Instalacja zakończona",
            "Wymagane pakiety zostały zainstalowane. "
            "Aplikacja uruchomi się ponownie.\n\n"
            "Uwaga: sterownik ODBC SQL Server nadal musi być zainstalowany w systemie.",
        )
        os.environ[BOOTSTRAP_RETRY_FLAG] = "1"
        os.execv(sys.executable, [sys.executable, str(self.script_path), *sys.argv[1:]])
        return False

    def _install_requirements(self) -> tuple[bool, str]:
        command = [sys.executable, "-m", "pip", "install", "-r", str(self.requirements_path)]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode == 0:
            return True, result.stdout.strip() or "Instalacja zakonczona powodzeniem."

        output = (result.stderr or result.stdout or "").strip()
        if "No module named pip" in output:
            ensurepip_result = subprocess.run(
                [sys.executable, "-m", "ensurepip", "--upgrade"],
                capture_output=True,
                text=True,
            )
            if ensurepip_result.returncode == 0:
                retry_result = subprocess.run(command, capture_output=True, text=True)
                if retry_result.returncode == 0:
                    return True, retry_result.stdout.strip() or "Instalacja zakonczona powodzeniem."
                output = (retry_result.stderr or retry_result.stdout or "").strip()
            else:
                output = (ensurepip_result.stderr or ensurepip_result.stdout or "").strip()

        return False, output or "Nieznany blad instalacji pakietow."

    def _missing_message(self, missing: list[str]) -> str:
        joined = "\n".join(f"- {name}" for name in missing)
        return f"Brakuje wymaganych pakietów Python:\n{joined}"

    def _ask_for_install(self, missing: list[str]) -> bool:
        title = "Instalacja zależności"
        message = (
            self._missing_message(missing)
            + "\n\nCzy zainstalować je teraz automatycznie?"
        )
        return self._show_question(title, message)

    def _show_question(self, title: str, message: str) -> bool:
        if self._can_use_pyside6_question():
            answer = self._show_pyside6_question(title, message)
            if answer is not None:
                return answer
        answer = self._show_tkinter_question(title, message)
        if answer is not None:
            return answer
        return self._show_console_question(title, message)

    def _show_info(self, title: str, message: str) -> None:
        if self._can_use_pyside6_message():
            if self._show_pyside6_message(title, message, level="info"):
                return
        if self._show_tkinter_message(title, message, level="info"):
            return
        print(f"{title}\n{message}", file=sys.stderr)

    def _show_error(self, title: str, message: str) -> None:
        if self._can_use_pyside6_message():
            if self._show_pyside6_message(title, message, level="error"):
                return
        if self._show_tkinter_message(title, message, level="error"):
            return
        print(f"{title}\n{message}", file=sys.stderr)

    def _can_use_pyside6_question(self) -> bool:
        return has_module("PySide6")

    def _can_use_pyside6_message(self) -> bool:
        return self._can_use_pyside6_question()

    def _show_pyside6_question(self, title: str, message: str) -> bool | None:
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
        except Exception:
            return None

        created_app = False
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
            created_app = True
        answer = QMessageBox.question(
            None,
            title,
            message,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if created_app:
            app.quit()
        return answer == QMessageBox.Yes

    def _show_pyside6_message(self, title: str, message: str, level: str) -> bool:
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
        except Exception:
            return False

        created_app = False
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
            created_app = True

        if level == "error":
            QMessageBox.critical(None, title, message)
        else:
            QMessageBox.information(None, title, message)

        if created_app:
            app.quit()
        return True

    def _show_tkinter_question(self, title: str, message: str) -> bool | None:
        try:
            import tkinter
            from tkinter import messagebox
        except Exception:
            return None

        root = tkinter.Tk()
        root.withdraw()
        try:
            return bool(messagebox.askyesno(title, message, parent=root))
        finally:
            root.destroy()

    def _show_tkinter_message(self, title: str, message: str, level: str) -> bool:
        try:
            import tkinter
            from tkinter import messagebox
        except Exception:
            return False

        root = tkinter.Tk()
        root.withdraw()
        try:
            if level == "error":
                messagebox.showerror(title, message, parent=root)
            else:
                messagebox.showinfo(title, message, parent=root)
        finally:
            root.destroy()
        return True

    def _show_console_question(self, title: str, message: str) -> bool:
        print(f"{title}\n{message}", file=sys.stderr)
        if not sys.stdin or not sys.stdin.isatty():
            return False
        answer = input("Wpisz 't' aby zainstalowac teraz [t/N]: ").strip().lower()
        return answer in {"t", "tak", "y", "yes"}
