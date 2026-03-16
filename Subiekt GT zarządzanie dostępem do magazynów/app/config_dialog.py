from __future__ import annotations

import getpass
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app.config import AppConfig, ConfigStore, DatabaseProfile
from app.database import DatabaseClient
from app.defaults import (
    AUTH_MODE_WINDOWS,
    AUTHENTICATION_OPTIONS,
    DEFAULT_TEST_VALUES,
    PLACEHOLDER_HELP,
    QUERY_DEFINITIONS,
)


def detect_windows_identity() -> str:
    domain = os.environ.get("USERDOMAIN", "").strip()
    username = (
        os.environ.get("USERNAME", "").strip()
        or os.environ.get("USER", "").strip()
        or getpass.getuser()
    )
    if domain and username:
        return f"{domain}\\{username}"
    return username or "Biezacy uzytkownik systemu"


class ConfigDialog(QDialog):
    def __init__(
        self,
        store: ConfigStore,
        config: AppConfig,
        db_client: DatabaseClient,
        logger,
        parent=None,
    ):
        super().__init__(parent)
        self.store = store
        self.db_client = db_client
        self.logger = logger
        self.config = AppConfig.from_dict(config.to_dict())
        self.current_profile_id = ""
        self.current_query_key = next(iter(QUERY_DEFINITIONS))
        self.windows_identity = detect_windows_identity()

        self.setWindowTitle("Konfiguracja SQL i baz danych")
        self.resize(1280, 820)

        self._build_ui()
        self._load_profiles()

    def _build_ui(self) -> None:
        root_layout = QVBoxLayout(self)

        splitter = QSplitter(Qt.Horizontal, self)
        root_layout.addWidget(splitter, 1)

        left_panel = QWidget(self)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(QLabel("Profile połączeń", self))

        self.profile_list = QListWidget(self)
        self.profile_list.currentItemChanged.connect(self._on_profile_changed)
        left_layout.addWidget(self.profile_list, 1)

        profile_buttons = QHBoxLayout()
        add_button = QPushButton("Dodaj profil", self)
        add_button.clicked.connect(self._add_profile)
        remove_button = QPushButton("Usuń profil", self)
        remove_button.clicked.connect(self._remove_profile)
        profile_buttons.addWidget(add_button)
        profile_buttons.addWidget(remove_button)
        left_layout.addLayout(profile_buttons)

        splitter.addWidget(left_panel)

        right_panel = QWidget(self)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)

        connection_group = QGroupBox("Połączenie z serwerem SQL", self)
        connection_layout = QFormLayout(connection_group)

        self.name_edit = QLineEdit(self)
        self.server_type_combo = QComboBox(self)
        self.server_type_combo.addItem("Database Engine")
        self.server_type_combo.setEnabled(False)

        self.server_edit = QLineEdit(self)
        self.server_edit.setPlaceholderText(r"np. .\SQLEXPRESS lub virtiv005")

        self.port_edit = QLineEdit(self)
        self.port_edit.setPlaceholderText("opcjonalnie")

        self.authentication_combo = QComboBox(self)
        for key, label in AUTHENTICATION_OPTIONS.items():
            self.authentication_combo.addItem(label, key)
        self.authentication_combo.currentIndexChanged.connect(self._update_auth_fields)

        self.windows_identity_edit = QLineEdit(self)
        self.windows_identity_edit.setReadOnly(True)
        self.windows_identity_edit.setText(self.windows_identity)

        self.username_edit = QLineEdit(self)
        self.username_edit.setPlaceholderText("Login SQL")

        self.password_edit = QLineEdit(self)
        self.password_edit.setEchoMode(QLineEdit.Password)

        self.database_combo = QComboBox(self)
        self.database_combo.setEditable(True)
        self.database_combo.setInsertPolicy(QComboBox.NoInsert)
        self.fetch_databases_button = QPushButton("Pobierz bazy", self)
        self.fetch_databases_button.clicked.connect(self._fetch_databases)
        database_row = QWidget(self)
        database_row_layout = QHBoxLayout(database_row)
        database_row_layout.setContentsMargins(0, 0, 0, 0)
        database_row_layout.setSpacing(8)
        database_row_layout.addWidget(self.database_combo, 1)
        database_row_layout.addWidget(self.fetch_databases_button)

        self.driver_edit = QLineEdit(self)
        self.timeout_spin = QSpinBox(self)
        self.timeout_spin.setRange(1, 120)
        self.extra_params_edit = QLineEdit(self)

        connection_layout.addRow("Nazwa profilu", self.name_edit)
        connection_layout.addRow("Typ serwera", self.server_type_combo)
        connection_layout.addRow("Nazwa serwera", self.server_edit)
        connection_layout.addRow("Port", self.port_edit)
        connection_layout.addRow("Uwierzytelnianie", self.authentication_combo)
        connection_layout.addRow("Konto Windows", self.windows_identity_edit)
        connection_layout.addRow("Login SQL", self.username_edit)
        connection_layout.addRow("Hasło SQL", self.password_edit)
        connection_layout.addRow("Domyślna baza danych", database_row)
        connection_layout.addRow("Sterownik ODBC", self.driver_edit)
        connection_layout.addRow("Timeout [s]", self.timeout_spin)
        connection_layout.addRow("Dodatkowe parametry", self.extra_params_edit)
        right_layout.addWidget(connection_group)

        sql_group = QGroupBox("Zapytania SQL", self)
        sql_layout = QVBoxLayout(sql_group)
        sql_selector_layout = QHBoxLayout()
        sql_selector_layout.addWidget(QLabel("Edytowane zapytanie", self))
        self.query_selector = QComboBox(self)
        for key, meta in QUERY_DEFINITIONS.items():
            self.query_selector.addItem(meta["label"], key)
        self.query_selector.currentIndexChanged.connect(self._on_query_selection_changed)
        sql_selector_layout.addWidget(self.query_selector, 1)
        sql_layout.addLayout(sql_selector_layout)

        self.query_description_label = QLabel(self)
        self.query_description_label.setWordWrap(True)
        sql_layout.addWidget(self.query_description_label)

        self.placeholder_label = QLabel(PLACEHOLDER_HELP, self)
        self.placeholder_label.setWordWrap(True)
        sql_layout.addWidget(self.placeholder_label)

        self.query_editor = QPlainTextEdit(self)
        self.query_editor.setMinimumHeight(300)
        sql_layout.addWidget(self.query_editor, 1)
        right_layout.addWidget(sql_group, 1)

        test_group = QGroupBox("Test połączenia i zapytania", self)
        test_layout = QGridLayout(test_group)
        self.test_warehouse_edit = QLineEdit(str(DEFAULT_TEST_VALUES["warehouse_symbol"]), self)
        self.test_user_id_edit = QLineEdit(str(DEFAULT_TEST_VALUES["user_id"]), self)

        test_connection_button = QPushButton("Test połączenia", self)
        test_connection_button.clicked.connect(self._test_connection)
        test_query_button = QPushButton("Test aktualnego SQL", self)
        test_query_button.clicked.connect(self._test_query)

        test_layout.addWidget(QLabel("Symbol magazynu", self), 0, 0)
        test_layout.addWidget(self.test_warehouse_edit, 0, 1)
        test_layout.addWidget(QLabel("ID użytkownika", self), 0, 2)
        test_layout.addWidget(self.test_user_id_edit, 0, 3)
        test_layout.addWidget(test_connection_button, 1, 2)
        test_layout.addWidget(test_query_button, 1, 3)
        right_layout.addWidget(test_group)

        action_layout = QHBoxLayout()
        action_layout.addStretch(1)
        save_button = QPushButton("Zapisz konfigurację", self)
        save_button.clicked.connect(self._save_config)
        close_button = QPushButton("Zamknij", self)
        close_button.clicked.connect(self.accept)
        action_layout.addWidget(save_button)
        action_layout.addWidget(close_button)
        right_layout.addLayout(action_layout)

        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)

    def _add_profile(self, *_args) -> None:
        self._persist_form()
        profile = DatabaseProfile.create_default(
            name=f"Nowy profil {len(self.config.profiles) + 1}"
        )
        self.config.profiles.append(profile)
        self._load_profiles(select_id=profile.id)

    def _remove_profile(self, *_args) -> None:
        item = self.profile_list.currentItem()
        if item is None:
            return
        profile_id = item.data(Qt.UserRole)
        self.config.profiles = [
            profile for profile in self.config.profiles if profile.id != profile_id
        ]
        if self.config.selected_profile_id == profile_id:
            self.config.selected_profile_id = self.config.profiles[0].id if self.config.profiles else ""
        self.current_profile_id = ""
        self._load_profiles()

    def _load_profiles(self, select_id: str | None = None) -> None:
        self.profile_list.blockSignals(True)
        self.profile_list.clear()
        for profile in self.config.profiles:
            item = QListWidgetItem(profile.name)
            item.setData(Qt.UserRole, profile.id)
            self.profile_list.addItem(item)
        self.profile_list.blockSignals(False)

        target_id = select_id or self.config.selected_profile_id
        if target_id:
            for row in range(self.profile_list.count()):
                item = self.profile_list.item(row)
                if item.data(Qt.UserRole) == target_id:
                    self.profile_list.setCurrentRow(row)
                    return
        if self.profile_list.count():
            self.profile_list.setCurrentRow(0)
        else:
            self._clear_form()

    def _on_profile_changed(self, current, previous) -> None:
        if self.current_profile_id:
            self._persist_form()
        if current is None:
            self.current_profile_id = ""
            self._clear_form()
            return

        profile_id = current.data(Qt.UserRole)
        profile = self.config.find_profile(profile_id)
        if profile is None:
            return

        self.current_profile_id = profile.id
        self.config.selected_profile_id = profile.id
        self._populate_form(profile)

    def _populate_form(self, profile: DatabaseProfile) -> None:
        self.name_edit.setText(profile.name)
        self.server_edit.setText(profile.server)
        self.port_edit.setText(profile.port)
        self._set_database_options([profile.database] if profile.database else [], profile.database)
        self.driver_edit.setText(profile.driver)
        self.username_edit.setText(profile.username)
        self.password_edit.setText(profile.password)
        self.timeout_spin.setValue(profile.timeout_seconds)
        self.extra_params_edit.setText(profile.extra_connection_string)

        auth_index = self.authentication_combo.findData(profile.authentication_mode)
        if auth_index < 0:
            auth_index = self.authentication_combo.findData(AUTH_MODE_WINDOWS)
        self.authentication_combo.blockSignals(True)
        self.authentication_combo.setCurrentIndex(auth_index)
        self.authentication_combo.blockSignals(False)
        self._update_auth_fields()
        self._load_query_text(profile, self.current_query_key)

    def _clear_form(self) -> None:
        self.name_edit.clear()
        self.server_edit.clear()
        self.port_edit.clear()
        self.database_combo.clear()
        self.driver_edit.clear()
        self.username_edit.clear()
        self.password_edit.clear()
        self.timeout_spin.setValue(5)
        self.extra_params_edit.clear()
        self.query_editor.clear()
        self.query_description_label.clear()

    def _persist_form(self) -> None:
        profile = self.config.find_profile(self.current_profile_id)
        if profile is None:
            return

        profile.name = self.name_edit.text().strip() or "Nowy profil"
        profile.server = self.server_edit.text().strip()
        profile.port = self.port_edit.text().strip()
        profile.database = self.database_combo.currentText().strip()
        profile.authentication_mode = DatabaseProfile.normalize_authentication_mode(
            self.authentication_combo.currentData()
        )
        profile.driver = self.driver_edit.text().strip()
        profile.username = self.username_edit.text().strip()
        profile.password = self.password_edit.text()
        profile.timeout_seconds = self.timeout_spin.value()
        profile.extra_connection_string = self.extra_params_edit.text().strip()
        setattr(profile.sql, self.current_query_key, self.query_editor.toPlainText().strip())

        current_item = self.profile_list.currentItem()
        if current_item is not None:
            current_item.setText(profile.name)

    def _load_query_text(self, profile: DatabaseProfile, query_key: str) -> None:
        self.current_query_key = query_key
        self.query_editor.setPlainText(getattr(profile.sql, query_key))
        self.query_description_label.setText(QUERY_DEFINITIONS[query_key]["description"])
        index = self.query_selector.findData(query_key)
        if index >= 0 and self.query_selector.currentIndex() != index:
            self.query_selector.blockSignals(True)
            self.query_selector.setCurrentIndex(index)
            self.query_selector.blockSignals(False)

    def _on_query_selection_changed(self, *_args) -> None:
        profile = self.config.find_profile(self.current_profile_id)
        if profile is None:
            return
        setattr(profile.sql, self.current_query_key, self.query_editor.toPlainText().strip())
        next_query_key = self.query_selector.currentData()
        self._load_query_text(profile, next_query_key)

    def _update_auth_fields(self, *_args) -> None:
        is_windows_auth = self.authentication_combo.currentData() == AUTH_MODE_WINDOWS
        self.windows_identity_edit.setEnabled(is_windows_auth)
        self.username_edit.setEnabled(not is_windows_auth)
        self.password_edit.setEnabled(not is_windows_auth)

    def _current_profile(self) -> DatabaseProfile | None:
        self._persist_form()
        return self.config.find_profile(self.current_profile_id)

    def _set_database_options(self, databases: list[str], current_database: str) -> None:
        ordered_names: list[str] = []
        seen: set[str] = set()
        for name in [*databases, current_database]:
            normalized = name.strip()
            if not normalized or normalized.lower() in seen:
                continue
            seen.add(normalized.lower())
            ordered_names.append(normalized)

        self.database_combo.blockSignals(True)
        self.database_combo.clear()
        for name in ordered_names:
            self.database_combo.addItem(name, name)
        self.database_combo.setCurrentText(current_database.strip())
        self.database_combo.blockSignals(False)

    def _fetch_databases(self, *_args) -> None:
        profile = self._current_profile()
        if profile is None:
            QMessageBox.warning(self, "Brak profilu", "Najpierw dodaj lub wybierz profil.")
            return
        try:
            databases = self.db_client.list_databases(profile)
        except Exception as exc:
            self.logger.exception("Pobieranie listy baz zakończyło się błędem.")
            QMessageBox.critical(self, "Błąd pobierania baz", str(exc))
            return

        names = [item["name"] for item in databases if item.get("name")]
        self._set_database_options(names, profile.database or (names[0] if names else ""))
        QMessageBox.information(
            self,
            "Lista baz danych",
            f"Pobrano {len(names)} baz(y) danych z serwera.",
        )

    def _test_connection(self, *_args) -> None:
        profile = self._current_profile()
        if profile is None:
            QMessageBox.warning(self, "Brak profilu", "Najpierw dodaj lub wybierz profil.")
            return
        try:
            result = self.db_client.test_connection(profile)
        except Exception as exc:
            self.logger.exception("Test połączenia zakończył się błędem.")
            QMessageBox.critical(self, "Błąd testu połączenia", str(exc))
            return
        QMessageBox.information(self, "Test połączenia", result)

    def _test_query(self, *_args) -> None:
        profile = self._current_profile()
        if profile is None:
            QMessageBox.warning(self, "Brak profilu", "Najpierw dodaj lub wybierz profil.")
            return
        query_name = self.query_selector.currentData()
        params = {
            "warehouse_symbol": self.test_warehouse_edit.text().strip(),
            "user_id": self.test_user_id_edit.text().strip(),
        }
        try:
            result = self.db_client.test_query(profile, query_name, params)
        except Exception as exc:
            self.logger.exception("Test zapytania zakończył się błędem.")
            QMessageBox.critical(self, "Błąd testu SQL", str(exc))
            return
        QMessageBox.information(self, "Test SQL", result)

    def _save_config(self, *_args) -> None:
        self._persist_form()
        if self.config.profiles and not self.config.selected_profile_id:
            self.config.selected_profile_id = self.config.profiles[0].id
        try:
            self.store.save(self.config)
        except Exception as exc:
            self.logger.exception("Nie udało się zapisać konfiguracji.")
            QMessageBox.critical(self, "Błąd zapisu", str(exc))
            return
        QMessageBox.information(self, "Konfiguracja", "Konfiguracja została zapisana.")
