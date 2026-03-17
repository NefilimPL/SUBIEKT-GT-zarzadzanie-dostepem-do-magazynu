from __future__ import annotations

import getpass
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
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
    QScrollArea,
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
    SERVER_PLACEHOLDER_TEXT,
)
from app.server_discovery import discover_sql_server_candidates


CONFIG_DIALOG_STYLESHEET = """
QDialog {
    background: #efe6da;
}
QWidget {
    color: #1f2f37;
    background: transparent;
    font-family: "Segoe UI";
    font-size: 10pt;
}
#sectionLabel {
    color: #1d3340;
    font-weight: 700;
    font-size: 10.5pt;
}
QGroupBox {
    margin-top: 16px;
    padding: 20px 16px 16px 16px;
    background: rgba(255, 250, 245, 0.98);
    border: 1px solid #d6c1aa;
    border-radius: 18px;
    font-weight: 700;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    top: -2px;
    left: 16px;
    padding: 0 6px;
    color: #1d3340;
    background: transparent;
}
QLabel {
    color: #1f2f37;
}
#helperText {
    color: #4c6069;
}
QLineEdit, QComboBox, QSpinBox {
    background: #fffdfa;
    color: #1f2f37;
    border: 1px solid #cfbca8;
    border-radius: 10px;
    padding: 5px 10px;
    min-height: 24px;
}
QLineEdit:read-only {
    color: #324750;
    background: #f4ecdf;
}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QPlainTextEdit:disabled {
    color: #5a6c74;
    background: #f1e6d8;
}
QComboBox QLineEdit {
    border: 0;
    padding: 0;
    min-height: 0;
    background: transparent;
}
QListWidget, QPlainTextEdit {
    background: #fffdfa;
    color: #1f2f37;
    border: 1px solid #cfbca8;
    border-radius: 12px;
    padding: 6px;
    selection-background-color: #a65f2b;
    selection-color: #fffaf3;
}
QListWidget::item {
    padding: 6px 8px;
    border-radius: 8px;
}
QListWidget::item:selected {
    background: #a65f2b;
    color: #fffaf3;
}
QComboBox::drop-down {
    border: 0;
    width: 28px;
}
QComboBox QAbstractItemView {
    background: #fffdfa;
    color: #1f2f37;
    selection-background-color: #a65f2b;
    selection-color: #fffaf3;
    border: 1px solid #cfbca8;
}
QComboBox QAbstractItemView::item {
    min-height: 24px;
    padding: 6px 8px;
}
QComboBox QAbstractItemView::item:selected {
    background: #a65f2b;
    color: #fffaf3;
}
QScrollArea {
    border: 0;
    background: transparent;
}
QScrollArea > QWidget > QWidget {
    background: transparent;
}
QPlainTextEdit {
    padding: 10px;
    font-family: "Consolas";
    font-size: 10pt;
}
QPushButton {
    background: #1d3340;
    color: #fffaf3;
    border: 0;
    border-radius: 12px;
    padding: 8px 14px;
    min-height: 22px;
    font-weight: 600;
}
QPushButton:hover {
    background: #294759;
}
QPushButton:pressed {
    background: #162933;
}
QPushButton:disabled {
    background: #7c8f99;
    color: #edf2f4;
}
QMessageBox {
    background: #efe6da;
}
QMessageBox QLabel {
    color: #1f2f37;
    min-width: 340px;
}
QToolTip {
    background: #1d3340;
    color: #fffaf3;
    border: 1px solid #cfbca8;
    padding: 6px 8px;
}
"""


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


class ConnectToServerDialog(QDialog):
    def __init__(self, db_client: DatabaseClient, logger, parent=None):
        super().__init__(parent)
        self.db_client = db_client
        self.logger = logger
        self.windows_identity = detect_windows_identity()
        self.connected_profile: DatabaseProfile | None = None
        self.connection_result = ""

        self.setWindowTitle("Połącz z serwerem SQL")
        self.resize(720, 360)
        self.setMinimumSize(660, 340)

        self._build_ui()
        self._apply_styles()
        self._update_auth_fields()

    def _build_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(18, 18, 18, 18)
        root_layout.setSpacing(16)

        intro_label = QLabel(
            "Kliknij 'Wykryj dostępne połączenia' albo wpisz nazwę serwera ręcznie, "
            "następnie wybierz sposób logowania i kliknij 'Połącz'. "
            "Po udanym teście aplikacja utworzy lub wybierze odpowiedni profil.",
            self,
        )
        intro_label.setObjectName("helperText")
        intro_label.setWordWrap(True)
        root_layout.addWidget(intro_label)

        connection_group = QGroupBox("Connect to Server", self)
        connection_layout = QFormLayout(connection_group)
        connection_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        connection_layout.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        connection_layout.setHorizontalSpacing(14)
        connection_layout.setVerticalSpacing(10)

        self.server_type_combo = QComboBox(self)
        self.server_type_combo.addItem("Database Engine")
        self.server_type_combo.setEnabled(False)

        self.server_name_combo = QComboBox(self)
        self.server_name_combo.setEditable(True)
        self.server_name_combo.setInsertPolicy(QComboBox.NoInsert)
        if self.server_name_combo.lineEdit() is not None:
            self.server_name_combo.lineEdit().setPlaceholderText(SERVER_PLACEHOLDER_TEXT)
        detect_button = QPushButton("Wykryj dostępne połączenia", self)
        detect_button.clicked.connect(self._reload_server_candidates)
        server_row = QWidget(self)
        server_row_layout = QHBoxLayout(server_row)
        server_row_layout.setContentsMargins(0, 0, 0, 0)
        server_row_layout.setSpacing(8)
        server_row_layout.addWidget(self.server_name_combo, 1)
        server_row_layout.addWidget(detect_button)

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

        connection_layout.addRow("Server type", self.server_type_combo)
        connection_layout.addRow("Server name", server_row)
        connection_layout.addRow("Authentication", self.authentication_combo)
        connection_layout.addRow("Konto Windows", self.windows_identity_edit)
        connection_layout.addRow("Login SQL", self.username_edit)
        connection_layout.addRow("Hasło SQL", self.password_edit)
        root_layout.addWidget(connection_group)

        actions_layout = QHBoxLayout()
        actions_layout.addStretch(1)
        connect_button = QPushButton("Połącz", self)
        connect_button.clicked.connect(self._connect)
        cancel_button = QPushButton("Anuluj", self)
        cancel_button.clicked.connect(self.reject)
        actions_layout.addWidget(connect_button)
        actions_layout.addWidget(cancel_button)
        root_layout.addLayout(actions_layout)

    def _apply_styles(self) -> None:
        self.setStyleSheet(CONFIG_DIALOG_STYLESHEET)

    def _reload_server_candidates(self, *_args) -> None:
        current_value = self.server_name_combo.currentText().strip()
        detected = discover_sql_server_candidates()
        ordered: list[str] = []
        seen: set[str] = set()
        for value in [current_value, *detected]:
            normalized = value.strip()
            if not normalized or normalized.casefold() in seen:
                continue
            seen.add(normalized.casefold())
            ordered.append(normalized)

        self.server_name_combo.blockSignals(True)
        self.server_name_combo.clear()
        for value in ordered:
            self.server_name_combo.addItem(value, value)
        if current_value:
            self.server_name_combo.setCurrentText(current_value)
        elif ordered:
            self.server_name_combo.setCurrentIndex(0)
        self.server_name_combo.blockSignals(False)
        if not ordered:
            QMessageBox.information(
                self,
                "Wykrywanie połączeń",
                "Nie wykryto automatycznie żadnych lokalnych instancji SQL Server. "
                "Nazwę serwera możesz wpisać ręcznie.",
            )

    def _update_auth_fields(self, *_args) -> None:
        is_windows_auth = self.authentication_combo.currentData() == AUTH_MODE_WINDOWS
        self.windows_identity_edit.setEnabled(is_windows_auth)
        self.username_edit.setEnabled(not is_windows_auth)
        self.password_edit.setEnabled(not is_windows_auth)

    def _build_connected_profile(self) -> DatabaseProfile:
        server_name = self.server_name_combo.currentText().strip()
        profile = DatabaseProfile.create_blank(name=server_name or "Nowy profil")
        profile.server = server_name
        profile.authentication_mode = DatabaseProfile.normalize_authentication_mode(
            self.authentication_combo.currentData()
        )
        profile.username = self.username_edit.text().strip()
        profile.password = self.password_edit.text()
        return profile

    def _connect(self, *_args) -> None:
        profile = self._build_connected_profile()
        if not profile.server.strip():
            QMessageBox.warning(self, "Brak serwera", "Uzupełnij nazwę serwera SQL.")
            return
        try:
            result = self.db_client.test_connection(profile)
        except Exception as exc:
            self.logger.exception("Szybkie połączenie z serwerem zakończyło się błędem.")
            QMessageBox.critical(self, "Błąd połączenia", str(exc))
            return

        self.connected_profile = profile
        self.connection_result = result
        self.accept()


class ConfigDialog(QDialog):
    def __init__(
        self,
        store: ConfigStore,
        config: AppConfig,
        db_client: DatabaseClient,
        logger,
        select_profile_id: str | None = None,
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
        self.initial_profile_id = select_profile_id

        self.setWindowTitle("Konfiguracja SQL i baz danych")
        self.resize(1280, 820)
        self.setMinimumSize(1220, 820)

        self._build_ui()
        self._apply_styles()
        self._load_profiles()

    def _build_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(18, 18, 18, 18)
        root_layout.setSpacing(16)

        splitter = QSplitter(Qt.Horizontal, self)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(10)
        root_layout.addWidget(splitter, 1)

        left_panel = QWidget(self)
        left_panel.setObjectName("configSidebar")
        left_panel.setMinimumWidth(250)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(12)
        profiles_label = QLabel("Profile połączeń", left_panel)
        profiles_label.setObjectName("sectionLabel")
        left_layout.addWidget(profiles_label)

        quick_connect_button = QPushButton("Wykryj dostępne połączenia", self)
        quick_connect_button.clicked.connect(self._open_connect_dialog)
        left_layout.addWidget(quick_connect_button)

        self.profile_list = QListWidget(self)
        self.profile_list.currentItemChanged.connect(self._on_profile_changed)
        left_layout.addWidget(self.profile_list, 1)

        profile_buttons = QHBoxLayout()
        profile_buttons.setSpacing(8)
        add_button = QPushButton("Dodaj profil", self)
        add_button.clicked.connect(self._add_profile)
        remove_button = QPushButton("Usuń profil", self)
        remove_button.clicked.connect(self._remove_profile)
        profile_buttons.addWidget(add_button)
        profile_buttons.addWidget(remove_button)
        left_layout.addLayout(profile_buttons)

        splitter.addWidget(left_panel)

        right_scroll = QScrollArea(self)
        right_scroll.setWidgetResizable(True)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        right_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        right_panel = QWidget(self)
        right_panel.setObjectName("configContent")
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(16)

        connection_group = QGroupBox("Połączenie z serwerem SQL", self)
        connection_layout = QFormLayout(connection_group)
        connection_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        connection_layout.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        connection_layout.setHorizontalSpacing(14)
        connection_layout.setVerticalSpacing(10)

        self.name_edit = QLineEdit(self)
        self.server_type_combo = QComboBox(self)
        self.server_type_combo.addItem("Database Engine")
        self.server_type_combo.setEnabled(False)

        self.server_edit = QLineEdit(self)
        self.server_edit.setPlaceholderText(SERVER_PLACEHOLDER_TEXT)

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

        self.visible_databases_list = QListWidget(self)
        self.visible_databases_list.setSelectionMode(QAbstractItemView.NoSelection)
        self.visible_databases_list.setMinimumHeight(140)
        visible_databases_helper = QLabel(
            "Zaznaczone bazy będą widoczne w głównym oknie. "
            "Jeśli nie zaznaczysz żadnej, aplikacja pokaże wszystkie wykryte bazy.",
            self,
        )
        visible_databases_helper.setObjectName("helperText")
        visible_databases_helper.setWordWrap(True)
        visible_databases_buttons = QHBoxLayout()
        visible_databases_buttons.setContentsMargins(0, 0, 0, 0)
        visible_databases_buttons.setSpacing(8)
        select_all_databases_button = QPushButton("Zaznacz wszystkie", self)
        select_all_databases_button.clicked.connect(
            lambda: self._set_all_visible_database_checks(Qt.Checked)
        )
        clear_visible_databases_button = QPushButton("Wyczyść wybór", self)
        clear_visible_databases_button.clicked.connect(
            lambda: self._set_all_visible_database_checks(Qt.Unchecked)
        )
        visible_databases_buttons.addWidget(select_all_databases_button)
        visible_databases_buttons.addWidget(clear_visible_databases_button)
        visible_databases_buttons.addStretch(1)
        visible_databases_container = QWidget(self)
        visible_databases_layout = QVBoxLayout(visible_databases_container)
        visible_databases_layout.setContentsMargins(0, 0, 0, 0)
        visible_databases_layout.setSpacing(8)
        visible_databases_layout.addWidget(visible_databases_helper)
        visible_databases_layout.addWidget(self.visible_databases_list)
        visible_databases_layout.addLayout(visible_databases_buttons)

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
        connection_layout.addRow("Bazy widoczne w głównym oknie", visible_databases_container)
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
        self.query_description_label.setObjectName("helperText")
        self.query_description_label.setWordWrap(True)
        sql_layout.addWidget(self.query_description_label)

        self.placeholder_label = QLabel(PLACEHOLDER_HELP, self)
        self.placeholder_label.setObjectName("helperText")
        self.placeholder_label.setWordWrap(True)
        sql_layout.addWidget(self.placeholder_label)

        self.query_editor = QPlainTextEdit(self)
        self.query_editor.setMinimumHeight(300)
        sql_layout.addWidget(self.query_editor, 1)
        right_layout.addWidget(sql_group, 1)

        test_group = QGroupBox("Test połączenia i zapytania", self)
        test_layout = QGridLayout(test_group)
        test_layout.setHorizontalSpacing(12)
        test_layout.setVerticalSpacing(10)
        test_layout.setColumnStretch(1, 1)
        test_layout.setColumnStretch(3, 1)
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
        right_layout.addStretch(1)

        right_scroll.setWidget(right_panel)
        splitter.addWidget(right_scroll)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        splitter.setSizes([280, 940])

    def _apply_styles(self) -> None:
        self.setStyleSheet(CONFIG_DIALOG_STYLESHEET)

    def _add_profile(self, *_args) -> None:
        self._persist_form()
        profile = DatabaseProfile.create_blank(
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

        target_id = select_id or self.initial_profile_id or self.config.selected_profile_id
        self.initial_profile_id = None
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
        self._set_visible_database_options(
            profile.visible_databases,
            profile.visible_databases,
            current_database=profile.database,
        )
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
        self.visible_databases_list.clear()
        self.driver_edit.clear()
        self.username_edit.clear()
        self.password_edit.clear()
        self.timeout_spin.setValue(5)
        self.extra_params_edit.clear()
        self.query_editor.clear()
        self.query_description_label.clear()

    def _profile_list_item(self, profile_id: str) -> QListWidgetItem | None:
        for row in range(self.profile_list.count()):
            item = self.profile_list.item(row)
            if item.data(Qt.UserRole) == profile_id:
                return item
        return None

    def _persist_form(self) -> None:
        profile = self.config.find_profile(self.current_profile_id)
        if profile is None:
            return

        profile.name = self.name_edit.text().strip() or "Nowy profil"
        profile.server = self.server_edit.text().strip()
        profile.port = self.port_edit.text().strip()
        profile.database = self.database_combo.currentText().strip()
        profile.visible_databases = self._checked_visible_databases()
        profile.authentication_mode = DatabaseProfile.normalize_authentication_mode(
            self.authentication_combo.currentData()
        )
        profile.driver = self.driver_edit.text().strip()
        profile.username = self.username_edit.text().strip()
        profile.password = self.password_edit.text()
        profile.timeout_seconds = self.timeout_spin.value()
        profile.extra_connection_string = self.extra_params_edit.text().strip()
        setattr(profile.sql, self.current_query_key, self.query_editor.toPlainText().strip())

        item = self._profile_list_item(profile.id)
        if item is not None:
            item.setText(profile.name)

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

    def _merge_connected_profile(
        self,
        candidate: DatabaseProfile,
    ) -> tuple[DatabaseProfile, bool]:
        existing = self.config.find_profile_by_connection(candidate)
        if existing is not None:
            self.config.selected_profile_id = existing.id
            return existing, False
        self.config.profiles.append(candidate)
        self.config.selected_profile_id = candidate.id
        return candidate, True

    def _profile_validation_message(
        self,
        profile: DatabaseProfile | None,
        *,
        require_database: bool = False,
    ) -> str | None:
        if profile is None:
            return "Najpierw dodaj lub wybierz profil."
        if profile.is_example_profile:
            return (
                "Wybrany jest przykładowy profil połączenia. "
                "Wpisz rzeczywistą nazwę serwera i bazy danych, a następnie spróbuj ponownie."
            )
        if not profile.server.strip():
            return "Uzupełnij nazwę serwera SQL."
        if require_database and not profile.database.strip():
            return "Uzupełnij domyślną bazę danych."
        return None

    def _open_connect_dialog(self, *_args) -> None:
        dialog = ConnectToServerDialog(self.db_client, self.logger, self)
        if dialog.exec() != QDialog.Accepted or dialog.connected_profile is None:
            return

        profile, created = self._merge_connected_profile(dialog.connected_profile)
        self.store.save(self.config)
        self._load_profiles(select_id=profile.id)
        message = dialog.connection_result or "Połączenie z serwerem zostało zweryfikowane."
        if created:
            summary = "Utworzono nowy profil. Możesz teraz dokończyć konfigurację bazy i zapytań SQL."
        else:
            summary = "Wybrano istniejący profil dla tego połączenia."
        QMessageBox.information(self, "Połączenie z serwerem", f"{message}\n\n{summary}")

    def _set_database_options(self, databases: list[str], current_database: str) -> None:
        ordered_names = DatabaseProfile.normalize_database_names([*databases, current_database])

        self.database_combo.blockSignals(True)
        self.database_combo.clear()
        for name in ordered_names:
            self.database_combo.addItem(name, name)
        self.database_combo.setCurrentText(current_database.strip())
        self.database_combo.blockSignals(False)

    def _checked_visible_databases(self) -> list[str]:
        selected_names: list[str] = []
        for row in range(self.visible_databases_list.count()):
            item = self.visible_databases_list.item(row)
            if item.checkState() == Qt.Checked:
                selected_names.append(item.data(Qt.UserRole) or item.text())
        return DatabaseProfile.normalize_database_names(selected_names)

    def _set_visible_database_options(
        self,
        available_databases: list[str],
        checked_databases: list[str],
        *,
        current_database: str = "",
    ) -> None:
        ordered_names = DatabaseProfile.normalize_database_names(
            [*available_databases, *checked_databases, current_database]
        )
        checked_names = {
            name.casefold()
            for name in DatabaseProfile.normalize_database_names(checked_databases)
        }

        self.visible_databases_list.clear()
        for name in ordered_names:
            item = QListWidgetItem(name)
            item.setData(Qt.UserRole, name)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            item.setCheckState(
                Qt.Checked if name.casefold() in checked_names else Qt.Unchecked
            )
            self.visible_databases_list.addItem(item)

    def _set_all_visible_database_checks(self, state: Qt.CheckState) -> None:
        for row in range(self.visible_databases_list.count()):
            self.visible_databases_list.item(row).setCheckState(state)

    def _fetch_databases(self, *_args) -> None:
        profile = self._current_profile()
        message = self._profile_validation_message(profile)
        if message:
            QMessageBox.warning(self, "Brak konfiguracji", message)
            return
        try:
            databases = self.db_client.list_databases(profile)
        except Exception as exc:
            self.logger.exception("Pobieranie listy baz zakończyło się błędem.")
            QMessageBox.critical(self, "Błąd pobierania baz", str(exc))
            return

        names = [item["name"] for item in databases if item.get("name")]
        self._set_database_options(names, profile.database or (names[0] if names else ""))
        self._set_visible_database_options(
            names,
            self._checked_visible_databases(),
            current_database=profile.database,
        )
        QMessageBox.information(
            self,
            "Lista baz danych",
            f"Pobrano {len(names)} baz(y) danych z serwera.",
        )

    def _test_connection(self, *_args) -> None:
        profile = self._current_profile()
        message = self._profile_validation_message(profile)
        if message:
            QMessageBox.warning(self, "Brak konfiguracji", message)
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
        query_name = self.query_selector.currentData()
        message = self._profile_validation_message(
            profile,
            require_database=query_name != "list_databases",
        )
        if message:
            QMessageBox.warning(self, "Brak konfiguracji", message)
            return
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
