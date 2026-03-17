from __future__ import annotations

import logging
import re
from typing import Any

from app.config import DatabaseProfile

try:
    import pyodbc  # type: ignore
except Exception as exc:  # pragma: no cover - zalezne od srodowiska
    pyodbc = None
    PYODBC_IMPORT_ERROR = exc
else:  # pragma: no cover - zalezne od srodowiska
    PYODBC_IMPORT_ERROR = None


PLACEHOLDER_PATTERN = re.compile(r"{{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*}}")


class DatabaseClientError(RuntimeError):
    """Application-level database error."""


def render_sql_template(template: str, values: dict[str, Any]) -> tuple[str, list[Any]]:
    parameters: list[Any] = []

    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in values or values[key] in ("", None):
            raise DatabaseClientError(f"Brak wartosci dla placeholdera: {key}")
        parameters.append(values[key])
        return "?"

    rendered = PLACEHOLDER_PATTERN.sub(replace, template)
    return rendered, parameters


def _first_present(record: dict[str, Any], candidates: tuple[str, ...]) -> Any:
    lowered = {str(key).lower(): value for key, value in record.items()}
    for candidate in candidates:
        if candidate.lower() in lowered and lowered[candidate.lower()] not in (None, ""):
            return lowered[candidate.lower()]
    for value in record.values():
        if value not in (None, ""):
            return value
    return ""


class DatabaseClient:
    def __init__(self, logger: logging.Logger):
        self.logger = logger

    def _ensure_driver(self) -> None:
        if pyodbc is None:
            raise DatabaseClientError(
                "Brak biblioteki pyodbc. Zainstaluj zaleznosci z requirements.txt."
            ) from PYODBC_IMPORT_ERROR

    def _server_label(self, profile: DatabaseProfile) -> str:
        server = profile.server.strip()
        if profile.port.strip():
            server = f"{server},{profile.port.strip()}"
        return server

    def _translate_connection_error(
        self,
        profile: DatabaseProfile,
        exc: Exception,
        database_name: str | None = None,
    ) -> DatabaseClientError:
        raw_message = str(exc)
        lowered_message = raw_message.lower()
        server_label = self._server_label(profile) or "(brak nazwy serwera)"
        selected_database = (database_name if database_name is not None else profile.database).strip()
        if not selected_database:
            selected_database = "master"

        if profile.is_example_profile:
            return DatabaseClientError(
                "Wybrany jest przykładowy profil połączenia. "
                "Otwórz 'Konfiguracja SQL' i wpisz rzeczywistą nazwę serwera oraz bazy danych."
            )
        if "login failed for user" in lowered_message:
            return DatabaseClientError(
                "Logowanie do SQL Server zostało odrzucone. "
                "Sprawdź tryb uwierzytelniania, login i hasło."
            )
        if "cannot open database" in lowered_message:
            return DatabaseClientError(
                f"Nie można otworzyć bazy '{selected_database}' na serwerze '{server_label}'. "
                "Sprawdź nazwę bazy i uprawnienia użytkownika."
            )
        if (
            "error locating server/instance specified" in lowered_message
            or "server is not found or not accessible" in lowered_message
        ):
            return DatabaseClientError(
                f"Nie można połączyć się z serwerem SQL '{server_label}'. "
                "Sprawdź nazwę serwera lub instancji, czy usługa SQL Server działa "
                "oraz czy serwer jest dostępny z tego komputera."
            )
        if "login timeout expired" in lowered_message:
            return DatabaseClientError(
                f"Upłynął limit czasu połączenia z serwerem SQL '{server_label}'. "
                "Sprawdź połączenie sieciowe, VPN oraz dostępność instancji."
            )
        return DatabaseClientError(
            "Nie udało się połączyć z SQL Server. "
            "Sprawdź konfigurację profilu i szczegóły zapisane w logu."
        )

    def _connection_string(
        self,
        profile: DatabaseProfile,
        database_name: str | None = None,
    ) -> str:
        server = self._server_label(profile)
        selected_database = (database_name if database_name is not None else profile.database).strip()
        if not selected_database:
            selected_database = "master"

        parts = [
            f"DRIVER={{{profile.driver}}}",
            f"SERVER={server}",
            f"DATABASE={selected_database}",
        ]
        if profile.uses_windows_auth:
            parts.append("Trusted_Connection=yes")
        else:
            if not profile.username.strip():
                raise DatabaseClientError("Dla SQL Server Authentication podaj login SQL.")
            parts.extend(
                [
                    f"UID={profile.username}",
                    f"PWD={profile.password}",
                ]
            )
        extra = profile.extra_connection_string.strip()
        if extra:
            parts.append(extra.rstrip(";"))
        return ";".join(parts) + ";"

    def _connect(
        self,
        profile: DatabaseProfile,
        database_name: str | None = None,
    ):
        self._ensure_driver()
        if profile.is_example_profile:
            raise DatabaseClientError(
                "Wybrany jest przykładowy profil połączenia. "
                "Otwórz 'Konfiguracja SQL' i wpisz rzeczywistą nazwę serwera oraz bazy danych."
            )
        if not profile.server.strip():
            raise DatabaseClientError("Uzupełnij nazwę serwera SQL w konfiguracji profilu.")
        try:
            return pyodbc.connect(
                self._connection_string(profile, database_name=database_name),
                timeout=profile.timeout_seconds,
            )
        except DatabaseClientError:
            raise
        except Exception as exc:
            raise self._translate_connection_error(
                profile,
                exc,
                database_name=database_name,
            ) from exc

    def _rows_to_dicts(self, cursor, rows: list[Any]) -> list[dict[str, Any]]:
        columns = [column[0] for column in cursor.description or []]
        return [dict(zip(columns, row)) for row in rows]

    def _execute(
        self,
        profile: DatabaseProfile,
        sql_text: str,
        params: dict[str, Any] | None = None,
        fetch: bool = True,
        commit: bool = False,
        rollback_after: bool = False,
        database_name: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        rendered_sql, ordered_params = render_sql_template(sql_text, params or {})
        self.logger.info(
            "Wykonanie SQL dla profilu '%s' na bazie '%s'.",
            profile.name,
            (database_name or profile.database or "master"),
        )
        connection = self._connect(profile, database_name=database_name)
        try:
            cursor = connection.cursor()
            cursor.execute(rendered_sql, ordered_params)
            rows: list[dict[str, Any]] = []
            rowcount = cursor.rowcount
            if fetch and cursor.description:
                rows = self._rows_to_dicts(cursor, cursor.fetchall())
            if commit:
                connection.commit()
            if rollback_after:
                connection.rollback()
            return rows, rowcount
        finally:
            connection.close()

    def test_connection(self, profile: DatabaseProfile) -> str:
        connection = self._connect(profile)
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT DB_NAME() AS database_name, @@SERVERNAME AS server_name;")
            row = cursor.fetchone()
        finally:
            connection.close()
        database_name = row[0] if row else profile.database
        server_name = row[1] if row and len(row) > 1 else profile.server
        return f"Polaczenie OK. Serwer: {server_name}, baza: {database_name}"

    def test_query(
        self,
        profile: DatabaseProfile,
        query_name: str,
        params: dict[str, Any] | None = None,
    ) -> str:
        sql_text = getattr(profile.sql, query_name)
        rows, rowcount = self._execute(
            profile,
            sql_text,
            params=params,
            fetch=True,
            rollback_after=True,
            database_name="master" if query_name == "list_databases" else None,
        )
        if rows:
            return f"Test OK. Zapytanie zwrocilo {len(rows)} rekord(ow)."
        return f"Test OK. Zapytanie wykonane, rowcount={rowcount}."

    def list_databases(self, profile: DatabaseProfile) -> list[dict[str, Any]]:
        try:
            rows, _ = self._execute(
                profile,
                profile.sql.list_databases,
                database_name="master",
            )
        except Exception:
            self.logger.warning(
                "Nie udalo sie pobrac listy baz z 'master' dla profilu '%s'. Uzywam zapisanej bazy.",
                profile.name,
                exc_info=True,
            )
            fallback_database = profile.database.strip()
            if not fallback_database:
                raise
            return [{"name": fallback_database}]

        normalized: list[dict[str, Any]] = []
        for row in rows:
            name = str(_first_present(row, ("database_name", "name")))
            if name:
                normalized.append({"name": name})
        if not normalized and profile.database.strip():
            normalized.append({"name": profile.database.strip()})
        return normalized

    def list_warehouses(self, profile: DatabaseProfile) -> list[dict[str, Any]]:
        rows, _ = self._execute(profile, profile.sql.list_warehouses)
        normalized: list[dict[str, Any]] = []
        for row in rows:
            normalized.append(
                {
                    "id": _first_present(row, ("warehouse_id", "mag_Id", "id")),
                    "symbol": str(
                        _first_present(row, ("warehouse_symbol", "mag_Symbol", "symbol"))
                    ),
                    "name": str(
                        _first_present(row, ("warehouse_name", "mag_Nazwa", "name"))
                    ),
                }
            )
        return normalized

    def list_all_users(self, profile: DatabaseProfile) -> list[dict[str, Any]]:
        rows, _ = self._execute(profile, profile.sql.list_all_users)
        return self._normalize_users(rows)

    def list_users_with_access(
        self,
        profile: DatabaseProfile,
        warehouse_symbol: str,
    ) -> list[dict[str, Any]]:
        rows, _ = self._execute(
            profile,
            profile.sql.list_users_with_access,
            params={"warehouse_symbol": warehouse_symbol},
        )
        return self._normalize_users(rows)

    def list_users_without_access(
        self,
        profile: DatabaseProfile,
        warehouse_symbol: str,
    ) -> list[dict[str, Any]]:
        rows, _ = self._execute(
            profile,
            profile.sql.list_users_without_access,
            params={"warehouse_symbol": warehouse_symbol},
        )
        return self._normalize_users(rows)

    def grant_access(
        self,
        profile: DatabaseProfile,
        warehouse_symbol: str,
        user_id: Any,
    ) -> int:
        _, rowcount = self._execute(
            profile,
            profile.sql.grant_access,
            params={"warehouse_symbol": warehouse_symbol, "user_id": user_id},
            fetch=False,
            commit=True,
        )
        return rowcount

    def revoke_access(
        self,
        profile: DatabaseProfile,
        warehouse_symbol: str,
        user_id: Any,
    ) -> int:
        _, rowcount = self._execute(
            profile,
            profile.sql.revoke_access,
            params={"warehouse_symbol": warehouse_symbol, "user_id": user_id},
            fetch=False,
            commit=True,
        )
        return rowcount

    def _normalize_users(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        for row in rows:
            user_id = _first_present(row, ("user_id", "uz_Id", "id"))
            identifier = _first_present(
                row,
                ("user_identifier", "uz_Identyfikator", "identifier"),
            )
            full_name = _first_present(
                row,
                (
                    "user_full_name",
                    "full_name",
                    "display_name",
                    "user_name",
                    "name",
                ),
            )
            full_name_text = str(full_name).strip()
            identifier_text = str(identifier).strip()
            display_name = full_name_text or identifier_text or str(user_id)
            if identifier_text and display_name.casefold() != identifier_text.casefold():
                display = f"{display_name} ({identifier_text}, ID: {user_id})"
            else:
                display = f"{display_name} (ID: {user_id})"
            normalized.append(
                {
                    "id": user_id,
                    "identifier": identifier_text,
                    "full_name": display_name,
                    "display": display,
                }
            )
        return normalized
