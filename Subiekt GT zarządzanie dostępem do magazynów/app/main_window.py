from __future__ import annotations

import json
from contextlib import contextmanager

from PySide6.QtCore import QMimeData, Qt, Signal
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFrame,
    QGroupBox,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import ConfigStore, DatabaseProfile
from app.config_dialog import ConfigDialog, ConnectToServerDialog
from app.database import DatabaseClient
from app.defaults import APP_NAME


class UserListWidget(QListWidget):
    access_change_requested = Signal(str, object)
    MIME_TYPE = "application/x-subiekt-user"

    def __init__(self, mode: str, parent=None):
        super().__init__(parent)
        self.mode = mode
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDefaultDropAction(Qt.MoveAction)

    def startDrag(self, supported_actions) -> None:  # noqa: ARG002
        item = self.currentItem()
        if item is None:
            return
        payload = {
            "source_mode": self.mode,
            "user": item.data(Qt.UserRole),
        }
        mime = QMimeData()
        mime.setData(self.MIME_TYPE, json.dumps(payload).encode("utf-8"))
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.MoveAction)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasFormat(self.MIME_TYPE):
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasFormat(self.MIME_TYPE):
            event.acceptProposedAction()
            return
        super().dragMoveEvent(event)

    def dropEvent(self, event) -> None:
        if not event.mimeData().hasFormat(self.MIME_TYPE):
            super().dropEvent(event)
            return
        payload = json.loads(bytes(event.mimeData().data(self.MIME_TYPE)).decode("utf-8"))
        if payload.get("source_mode") == self.mode:
            event.ignore()
            return
        self.access_change_requested.emit(self.mode, payload.get("user"))
        event.acceptProposedAction()

    def selected_user(self):
        item = self.currentItem()
        return item.data(Qt.UserRole) if item is not None else None


class MainWindow(QMainWindow):
    def __init__(
        self,
        store: ConfigStore,
        db_client: DatabaseClient,
        logger,
        parent=None,
    ):
        super().__init__(parent)
        self.store = store
        self.db_client = db_client
        self.logger = logger
        self.config = self.store.load()

        self.setWindowTitle(APP_NAME)
        self.resize(1540, 960)
        self.setMinimumSize(1180, 780)

        self._build_ui()
        self._apply_styles()
        self._load_profiles()

    def _build_ui(self) -> None:
        root = QWidget(self)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(20, 20, 20, 20)
        root_layout.setSpacing(16)
        self.setCentralWidget(root)

        hero = QFrame(self)
        hero.setObjectName("heroFrame")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(24, 20, 24, 20)
        title = QLabel("Subiekt GT: dostęp do magazynów", self)
        title.setObjectName("heroTitle")
        title.setWordWrap(True)
        subtitle = QLabel(
            "Wybierz profil serwera, bazę danych i magazyn, a następnie przeciągaj użytkowników między listami.",
            self,
        )
        subtitle.setWordWrap(True)
        subtitle.setObjectName("heroSubtitle")
        hero_layout.addWidget(title)
        hero_layout.addWidget(subtitle)

        metrics_layout = QHBoxLayout()
        metrics_layout.setSpacing(12)
        self.total_users_value = self._create_metric_card(metrics_layout, "Wszyscy użytkownicy")
        self.with_access_value = self._create_metric_card(metrics_layout, "Z dostępem")
        self.without_access_value = self._create_metric_card(metrics_layout, "Bez dostępu")
        hero_layout.addLayout(metrics_layout)
        root_layout.addWidget(hero)

        toolbar = QFrame(self)
        toolbar.setObjectName("toolbarFrame")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(18, 16, 18, 16)
        toolbar_layout.setSpacing(12)

        self.profile_combo = QComboBox(self)
        self.profile_combo.currentIndexChanged.connect(self._on_profile_selected)

        self.database_combo = QComboBox(self)
        self.database_combo.currentIndexChanged.connect(self._on_database_selected)

        self.warehouse_combo = QComboBox(self)
        self.warehouse_combo.currentIndexChanged.connect(self._on_warehouse_selected)

        self.refresh_button = QPushButton("Odśwież", self)
        self.refresh_button.clicked.connect(self.refresh_all)
        self.connect_button = QPushButton("Połącz z serwerem", self)
        self.connect_button.clicked.connect(self._open_connect_dialog)
        self.config_button = QPushButton("Konfiguracja SQL", self)
        self.config_button.clicked.connect(self._open_config_dialog)

        toolbar_layout.addWidget(QLabel("Profil serwera", self))
        toolbar_layout.addWidget(self.profile_combo, 2)
        toolbar_layout.addWidget(QLabel("Baza danych", self))
        toolbar_layout.addWidget(self.database_combo, 1)
        toolbar_layout.addWidget(QLabel("Magazyn", self))
        toolbar_layout.addWidget(self.warehouse_combo, 1)
        toolbar_layout.addWidget(self.refresh_button)
        toolbar_layout.addWidget(self.connect_button)
        toolbar_layout.addWidget(self.config_button)
        root_layout.addWidget(toolbar)

        content_splitter = QSplitter(Qt.Vertical, self)

        lists_container = QWidget(self)
        lists_layout = QHBoxLayout(lists_container)
        lists_layout.setContentsMargins(0, 0, 0, 0)
        lists_layout.setSpacing(16)

        self.users_without_access_list = UserListWidget("without_access", self)
        self.users_without_access_list.itemDoubleClicked.connect(
            lambda _item: self._move_selected_user("with_access")
        )
        self.users_without_access_list.access_change_requested.connect(
            self._change_access_via_drag
        )

        self.users_with_access_list = UserListWidget("with_access", self)
        self.users_with_access_list.itemDoubleClicked.connect(
            lambda _item: self._move_selected_user("without_access")
        )
        self.users_with_access_list.access_change_requested.connect(
            self._change_access_via_drag
        )

        left_group = self._build_user_group(
            "Użytkownicy bez dostępu",
            "Przeciągnij do prawej lub użyj przycisku, aby nadać dostęp.",
            self.users_without_access_list,
            "Nadaj dostęp",
            lambda: self._move_selected_user("with_access"),
        )
        right_group = self._build_user_group(
            "Użytkownicy z dostępem",
            "Przeciągnij do lewej lub użyj przycisku, aby odebrać dostęp.",
            self.users_with_access_list,
            "Odbierz dostęp",
            lambda: self._move_selected_user("without_access"),
        )
        left_group.setMinimumWidth(420)
        right_group.setMinimumWidth(420)
        lists_layout.addWidget(left_group, 1)
        lists_layout.addWidget(right_group, 1)
        content_splitter.addWidget(lists_container)
        content_splitter.setChildrenCollapsible(False)

        all_users_group = QGroupBox("Wszyscy użytkownicy w wybranej bazie", self)
        all_users_layout = QVBoxLayout(all_users_group)
        self.all_users_table = QTableWidget(0, 3, self)
        self.all_users_table.setHorizontalHeaderLabels(
            ["ID użytkownika", "Użytkownik", "Identyfikator"]
        )
        header = self.all_users_table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setMinimumSectionSize(120)
        self.all_users_table.verticalHeader().setVisible(False)
        self.all_users_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.all_users_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.all_users_table.setSelectionMode(QAbstractItemView.SingleSelection)
        all_users_layout.addWidget(self.all_users_table)
        content_splitter.addWidget(all_users_group)
        content_splitter.setStretchFactor(0, 3)
        content_splitter.setStretchFactor(1, 2)
        root_layout.addWidget(content_splitter, 1)

        status_bar = QStatusBar(self)
        self.setStatusBar(status_bar)
        self._set_status("Otwórz konfigurację lub wybierz zapisany profil połączenia.")

    def _create_metric_card(self, layout: QHBoxLayout, title: str) -> QLabel:
        frame = QFrame(self)
        frame.setObjectName("metricCard")
        frame.setMinimumHeight(104)
        frame.setMinimumWidth(220)
        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(16, 14, 16, 14)
        frame_layout.setSpacing(6)
        label = QLabel(title, frame)
        label.setObjectName("metricTitle")
        label.setWordWrap(True)
        value = QLabel("0", frame)
        value.setObjectName("metricValue")
        frame_layout.addWidget(label)
        frame_layout.addWidget(value)
        layout.addWidget(frame)
        return value

    def _build_user_group(
        self,
        title: str,
        description: str,
        widget: UserListWidget,
        button_text: str,
        action,
    ) -> QGroupBox:
        group = QGroupBox(title, self)
        layout = QVBoxLayout(group)
        info = QLabel(description, self)
        info.setWordWrap(True)
        info.setObjectName("groupDescription")
        layout.addWidget(info)
        layout.addWidget(widget, 1)
        button = QPushButton(button_text, self)
        button.clicked.connect(action)
        layout.addWidget(button)
        return group

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            """
            QWidget {
                color: #1f2f37;
                background: transparent;
                font-family: "Segoe UI";
                font-size: 10pt;
            }
            QMainWindow {
                background: #efe6da;
            }
            #heroFrame {
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 1,
                    stop: 0 #1d3340,
                    stop: 0.55 #35566a,
                    stop: 1 #8f5a2b
                );
                border-radius: 20px;
            }
            #heroTitle {
                color: #fffaf3;
                font-size: 18pt;
                font-weight: 700;
            }
            #heroSubtitle {
                color: #f7ead8;
                font-size: 10pt;
                padding-bottom: 8px;
            }
            #toolbarFrame, QGroupBox, #metricCard {
                background: rgba(255, 250, 245, 0.98);
                border: 1px solid #d6c1aa;
                border-radius: 18px;
            }
            QGroupBox {
                margin-top: 14px;
                padding: 18px 16px 16px 16px;
                font-weight: 600;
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
            #groupDescription {
                color: #455963;
            }
            #metricTitle {
                color: #594635;
                font-size: 10pt;
                font-weight: 700;
            }
            #metricValue {
                color: #1d3340;
                font-size: 17pt;
                font-weight: 700;
            }
            QPushButton {
                background: #1d3340;
                color: #fffaf3;
                border: 0;
                border-radius: 12px;
                padding: 8px 16px;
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
            QComboBox, QLineEdit, QSpinBox {
                background: #fffdfa;
                color: #1f2f37;
                border: 1px solid #cfbca8;
                border-radius: 12px;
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
            QListWidget, QTableWidget, QPlainTextEdit {
                background: #fffdfa;
                color: #1f2f37;
                border: 1px solid #cfbca8;
                border-radius: 12px;
                padding: 6px;
                selection-background-color: #a65f2b;
                selection-color: #fffaf3;
            }
            QComboBox QLineEdit {
                border: 0;
                padding: 0;
                min-height: 0;
                background: transparent;
            }
            QComboBox::drop-down {
                border: 0;
                width: 28px;
            }
            QComboBox QAbstractItemView,
            QListWidget::item:selected,
            QTableWidget::item:selected {
                background: #a65f2b;
                color: #fffaf3;
            }
            QComboBox QAbstractItemView::item {
                min-height: 24px;
                padding: 6px 8px;
            }
            QListWidget::item {
                padding: 6px 8px;
                border-radius: 8px;
            }
            QTableWidget {
                gridline-color: #e4d4c3;
                alternate-background-color: #faf3ea;
            }
            QHeaderView::section {
                background: #ead9c5;
                color: #1d3340;
                border: 0;
                border-bottom: 1px solid #cfbca8;
                padding: 8px 10px;
                font-weight: 700;
            }
            QStatusBar {
                background: #1d3340;
                color: #fffaf3;
            }
            QStatusBar QLabel {
                color: #fffaf3;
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
        )

    @contextmanager
    def _busy(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            yield
        finally:
            QApplication.restoreOverrideCursor()

    def _set_status(self, text: str) -> None:
        if self.statusBar() is not None:
            self.statusBar().showMessage(text)

    def _load_profiles(self) -> None:
        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        for profile in self.config.profiles:
            self.profile_combo.addItem(profile.name, profile.id)

        if not self.config.profiles:
            self.profile_combo.blockSignals(False)
            self._clear_screen()
            self._set_status("Brak profili połączeń. Otwórz konfigurację SQL.")
            return

        selected_id = self.config.selected_profile_id or self.config.profiles[0].id
        index = self.profile_combo.findData(selected_id)
        if index < 0:
            index = 0
        self.profile_combo.setCurrentIndex(index)
        self.profile_combo.blockSignals(False)
        self._auto_activate_selected_profile()

    def _current_profile(self) -> DatabaseProfile | None:
        profile_id = self.profile_combo.currentData()
        return self.config.find_profile(profile_id) if profile_id else None

    def _current_database_name(self) -> str:
        database_name = self.database_combo.currentData()
        return database_name or self.database_combo.currentText().strip()

    def _current_warehouse_symbol(self) -> str:
        warehouse_symbol = self.warehouse_combo.currentData()
        return warehouse_symbol or self.warehouse_combo.currentText().strip()

    def _profile_validation_message(self, profile: DatabaseProfile | None) -> str | None:
        if profile is None:
            return None
        if profile.is_example_profile:
            return (
                "Wybrany jest przykładowy profil SQL. "
                "Otwórz 'Konfiguracja SQL' i wpisz rzeczywisty serwer oraz bazę danych."
            )
        if not profile.server.strip() or not profile.database.strip():
            return (
                "Profil połączenia jest niekompletny. "
                "Uzupełnij serwer i bazę danych w 'Konfiguracja SQL'."
            )
        return None

    def _set_runtime_controls_enabled(self, enabled: bool) -> None:
        self.refresh_button.setEnabled(enabled)
        self.database_combo.setEnabled(enabled)
        self.warehouse_combo.setEnabled(enabled)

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

    def _auto_activate_selected_profile(self) -> None:
        profile = self._current_profile()
        if profile is None:
            self._set_runtime_controls_enabled(False)
            self._clear_screen()
            return
        message = self._profile_validation_message(profile)
        if message:
            self._set_runtime_controls_enabled(False)
            self._clear_screen()
            self._set_status(message)
            return
        self._set_runtime_controls_enabled(True)
        self.refresh_all()

    def refresh_all(self, *_args) -> None:
        profile = self._current_profile()
        if profile is None:
            self._set_runtime_controls_enabled(False)
            self._clear_screen()
            return
        message = self._profile_validation_message(profile)
        if message:
            self._set_runtime_controls_enabled(False)
            self._clear_screen()
            self._set_status(message)
            return
        self._set_runtime_controls_enabled(True)

        try:
            with self._busy():
                databases = self.db_client.list_databases(profile)
        except Exception as exc:
            self.logger.exception("Nie udało się pobrać listy baz danych.")
            self._show_error("Błąd pobierania baz danych", exc)
            return

        self._populate_databases(profile, databases)
        self._refresh_selected_database_data()

    def _populate_databases(
        self,
        profile: DatabaseProfile,
        databases: list[dict],
    ) -> None:
        current_database = profile.database.strip()
        names = profile.filter_available_databases(
            [str(database.get("name", "")).strip() for database in databases]
        )

        self.database_combo.blockSignals(True)
        self.database_combo.clear()
        for name in names:
            self.database_combo.addItem(name, name)

        if names:
            selected_index = 0
            if current_database:
                existing_index = self.database_combo.findData(current_database)
                if existing_index >= 0:
                    selected_index = existing_index
            self.database_combo.setCurrentIndex(selected_index)
        self.database_combo.blockSignals(False)

    def _refresh_selected_database_data(self) -> None:
        profile = self._current_profile()
        database_name = self._current_database_name()
        if profile is None or not database_name:
            self._clear_database_data()
            return
        message = self._profile_validation_message(profile)
        if message:
            self._set_runtime_controls_enabled(False)
            self._clear_database_data()
            self._set_status(message)
            return

        profile.database = database_name
        self.store.save(self.config)

        try:
            with self._busy():
                warehouses = self.db_client.list_warehouses(profile)
                all_users = self.db_client.list_all_users(profile)
        except Exception as exc:
            self.logger.exception("Nie udało się odświeżyć danych wybranej bazy.")
            self._show_error("Błąd odświeżania danych bazy", exc)
            return

        self._populate_warehouses(profile, warehouses)
        self._populate_all_users(all_users)
        self.total_users_value.setText(str(len(all_users)))
        self._set_status(
            f"Załadowano bazę '{database_name}' z profilu '{profile.name}'."
        )
        self._refresh_access_lists()

    def _populate_warehouses(
        self,
        profile: DatabaseProfile,
        warehouses: list[dict],
    ) -> None:
        preferred_symbol = profile.last_warehouse_symbol
        self.warehouse_combo.blockSignals(True)
        self.warehouse_combo.clear()
        for warehouse in warehouses:
            label = warehouse["symbol"]
            if warehouse["name"]:
                label = f"{warehouse['symbol']} - {warehouse['name']}"
            self.warehouse_combo.addItem(label, warehouse["symbol"])

        if not warehouses:
            self.warehouse_combo.blockSignals(False)
            self._clear_access_lists()
            return

        selected_index = 0
        if preferred_symbol:
            existing_index = self.warehouse_combo.findData(preferred_symbol)
            if existing_index >= 0:
                selected_index = existing_index
        self.warehouse_combo.setCurrentIndex(selected_index)
        self.warehouse_combo.blockSignals(False)

    def _populate_all_users(self, users: list[dict]) -> None:
        self.all_users_table.setRowCount(len(users))
        for row, user in enumerate(users):
            full_name = str(user.get("full_name") or user["identifier"])
            identifier = str(user.get("identifier") or "")
            identifier_value = identifier if identifier.casefold() != full_name.casefold() else ""
            self.all_users_table.setItem(row, 0, QTableWidgetItem(str(user["id"])))
            self.all_users_table.setItem(row, 1, QTableWidgetItem(full_name))
            self.all_users_table.setItem(row, 2, QTableWidgetItem(identifier_value))

    def _refresh_access_lists(self) -> None:
        profile = self._current_profile()
        warehouse_symbol = self._current_warehouse_symbol()
        if profile is None:
            self._clear_access_lists()
            return
        message = self._profile_validation_message(profile)
        if message:
            self._set_runtime_controls_enabled(False)
            self._clear_access_lists()
            self._set_status(message)
            return
        if not warehouse_symbol:
            self._clear_access_lists()
            return

        profile.last_warehouse_symbol = warehouse_symbol
        self.store.save(self.config)

        try:
            with self._busy():
                without_access = self.db_client.list_users_without_access(
                    profile, warehouse_symbol
                )
                with_access = self.db_client.list_users_with_access(profile, warehouse_symbol)
        except Exception as exc:
            self.logger.exception("Nie udało się odświeżyć list dostępu.")
            self._show_error("Błąd odświeżania dostępu", exc)
            return

        self._populate_user_list(self.users_without_access_list, without_access)
        self._populate_user_list(self.users_with_access_list, with_access)
        self.without_access_value.setText(str(len(without_access)))
        self.with_access_value.setText(str(len(with_access)))
        self._set_status(
            f"Magazyn '{warehouse_symbol}' w bazie '{profile.database}' został odświeżony."
        )

    def _populate_user_list(self, widget: UserListWidget, users: list[dict]) -> None:
        widget.clear()
        for user in users:
            item = QListWidgetItem(user["display"])
            item.setData(Qt.UserRole, user)
            widget.addItem(item)

    def _change_access_via_drag(self, target_mode: str, user: dict) -> None:
        self._change_access(target_mode, user)

    def _move_selected_user(self, target_mode: str) -> None:
        source_widget = (
            self.users_without_access_list
            if target_mode == "with_access"
            else self.users_with_access_list
        )
        user = source_widget.selected_user()
        if user is None:
            return
        self._change_access(target_mode, user)

    def _change_access(self, target_mode: str, user: dict) -> None:
        profile = self._current_profile()
        database_name = self._current_database_name()
        warehouse_symbol = self._current_warehouse_symbol()
        if profile is None or not database_name or not warehouse_symbol:
            QMessageBox.warning(
                self,
                "Brak kontekstu",
                "Najpierw wybierz profil serwera, bazę danych i magazyn.",
            )
            return

        try:
            with self._busy():
                if target_mode == "with_access":
                    self.db_client.grant_access(profile, warehouse_symbol, user["id"])
                    action_name = "nadano dostęp"
                else:
                    self.db_client.revoke_access(profile, warehouse_symbol, user["id"])
                    action_name = "odebrano dostęp"
                without_access = self.db_client.list_users_without_access(
                    profile, warehouse_symbol
                )
                with_access = self.db_client.list_users_with_access(profile, warehouse_symbol)
        except Exception as exc:
            self.logger.exception("Zmiana dostępu zakończyła się błędem.")
            self._show_error("Błąd zmiany dostępu", exc)
            return

        self._populate_user_list(self.users_without_access_list, without_access)
        self._populate_user_list(self.users_with_access_list, with_access)
        self.without_access_value.setText(str(len(without_access)))
        self.with_access_value.setText(str(len(with_access)))
        self._set_status(
            f"Użytkownikowi '{user['identifier']}' {action_name} w bazie '{database_name}' dla magazynu '{warehouse_symbol}'."
        )

    def _on_profile_selected(self, *_args) -> None:
        profile = self._current_profile()
        if profile is None:
            return
        self.config.selected_profile_id = profile.id
        self.store.save(self.config)
        self._auto_activate_selected_profile()

    def _on_database_selected(self, *_args) -> None:
        profile = self._current_profile()
        database_name = self._current_database_name()
        if profile is None or not database_name:
            return
        profile.database = database_name
        self.store.save(self.config)
        self._refresh_selected_database_data()

    def _on_warehouse_selected(self, *_args) -> None:
        self._refresh_access_lists()

    def _open_config_dialog(self, *_args, select_profile_id: str | None = None) -> None:
        dialog = ConfigDialog(
            self.store,
            self.config,
            self.db_client,
            self.logger,
            select_profile_id=select_profile_id,
            parent=self,
        )
        dialog.exec()
        self.config = self.store.load()
        self._load_profiles()

    def _open_connect_dialog(self, *_args) -> None:
        dialog = ConnectToServerDialog(self.db_client, self.logger, self)
        if dialog.exec() != dialog.Accepted or dialog.connected_profile is None:
            return

        profile, created = self._merge_connected_profile(dialog.connected_profile)
        self.store.save(self.config)
        self.config = self.store.load()
        message = dialog.connection_result or "Połączenie z serwerem zostało zweryfikowane."
        if created:
            summary = "Utworzono nowy profil. Dokończ konfigurację bazy danych i zapytań SQL."
        else:
            summary = "To połączenie ma już profil. Otwieram jego konfigurację."
        QMessageBox.information(self, "Połączenie z serwerem", f"{message}\n\n{summary}")
        self._open_config_dialog(select_profile_id=profile.id)

    def _clear_access_lists(self) -> None:
        self.users_without_access_list.clear()
        self.users_with_access_list.clear()
        self.without_access_value.setText("0")
        self.with_access_value.setText("0")

    def _clear_database_data(self) -> None:
        self.warehouse_combo.clear()
        self.all_users_table.setRowCount(0)
        self.total_users_value.setText("0")
        self._clear_access_lists()

    def _clear_screen(self) -> None:
        self.database_combo.clear()
        self._clear_database_data()

    def _show_error(self, title: str, exc: Exception) -> None:
        QMessageBox.critical(
            self,
            title,
            f"{exc}\n\nSzczegóły techniczne zostały zapisane w logach TXT.",
        )
