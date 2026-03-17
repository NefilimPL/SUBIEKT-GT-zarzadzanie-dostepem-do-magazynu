from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import uuid4

from app.defaults import (
    AUTH_MODE_SQL_SERVER,
    AUTH_MODE_WINDOWS,
    AUTHENTICATION_OPTIONS,
    CONFIG_PATH,
    DEFAULT_SQL,
    EXAMPLE_CONFIG_PATH,
)

EXAMPLE_PROFILE_NAMES = frozenset(
    {
        "Przykladowy serwer WIP".casefold(),
        "Przykładowy serwer WIP".casefold(),
    }
)


@dataclass
class SqlTemplates:
    list_databases: str = DEFAULT_SQL["list_databases"]
    list_warehouses: str = DEFAULT_SQL["list_warehouses"]
    list_all_users: str = DEFAULT_SQL["list_all_users"]
    list_users_with_access: str = DEFAULT_SQL["list_users_with_access"]
    list_users_without_access: str = DEFAULT_SQL["list_users_without_access"]
    grant_access: str = DEFAULT_SQL["grant_access"]
    revoke_access: str = DEFAULT_SQL["revoke_access"]

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "SqlTemplates":
        merged = dict(DEFAULT_SQL)
        if data:
            merged.update({key: value for key, value in data.items() if key in merged and value})
        return cls(**merged)

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass
class DatabaseProfile:
    id: str
    name: str
    server: str = r".\SQLEXPRESS"
    port: str = ""
    database: str = "WIP"
    authentication_mode: str = AUTH_MODE_WINDOWS
    username: str = ""
    password: str = ""
    driver: str = "ODBC Driver 17 for SQL Server"
    timeout_seconds: int = 5
    extra_connection_string: str = "TrustServerCertificate=yes;"
    sql: SqlTemplates = field(default_factory=SqlTemplates)
    last_warehouse_symbol: str = ""

    @classmethod
    def create_default(cls, name: str = "Przykladowy serwer WIP") -> "DatabaseProfile":
        return cls(id=str(uuid4()), name=name)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DatabaseProfile":
        payload = dict(data)
        payload["sql"] = SqlTemplates.from_dict(payload.get("sql"))
        legacy_windows_auth = payload.pop("use_windows_auth", None)
        payload["authentication_mode"] = cls.normalize_authentication_mode(
            payload.get("authentication_mode"),
            legacy_windows_auth,
        )
        payload.setdefault("id", str(uuid4()))
        payload.setdefault("name", "Nowy profil")
        payload.setdefault("server", r".\SQLEXPRESS")
        payload.setdefault("database", "WIP")
        payload.setdefault("driver", "ODBC Driver 17 for SQL Server")
        payload.setdefault("timeout_seconds", 5)
        payload.setdefault("extra_connection_string", "TrustServerCertificate=yes;")
        payload.setdefault("port", "")
        payload.setdefault("username", "")
        payload.setdefault("password", "")
        payload.setdefault("last_warehouse_symbol", "")
        return cls(**payload)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["sql"] = self.sql.to_dict()
        data["use_windows_auth"] = self.uses_windows_auth
        return data

    @property
    def uses_windows_auth(self) -> bool:
        return self.authentication_mode == AUTH_MODE_WINDOWS

    @property
    def is_example_profile(self) -> bool:
        return (
            self.name.strip().casefold() in EXAMPLE_PROFILE_NAMES
            and self.server.strip().casefold() == r".\SQLEXPRESS".casefold()
            and not self.port.strip()
            and self.database.strip().casefold() == "wip"
            and self.authentication_mode == AUTH_MODE_WINDOWS
            and not self.username.strip()
            and not self.password
        )

    @classmethod
    def normalize_authentication_mode(
        cls,
        value: str | None,
        legacy_windows_auth: bool | None = None,
    ) -> str:
        if value in AUTHENTICATION_OPTIONS:
            return value
        if legacy_windows_auth is False:
            return AUTH_MODE_SQL_SERVER
        return AUTH_MODE_WINDOWS


@dataclass
class AppConfig:
    selected_profile_id: str = ""
    profiles: list[DatabaseProfile] = field(default_factory=list)

    @classmethod
    def create_default(cls) -> "AppConfig":
        profile = DatabaseProfile.create_default()
        return cls(selected_profile_id=profile.id, profiles=[profile])

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "AppConfig":
        if not data:
            return cls.create_default()
        profiles = [DatabaseProfile.from_dict(item) for item in data.get("profiles", [])]
        if not profiles:
            default = DatabaseProfile.create_default()
            profiles = [default]
        selected_profile_id = data.get("selected_profile_id") or profiles[0].id
        return cls(selected_profile_id=selected_profile_id, profiles=profiles)

    def to_dict(self) -> dict[str, Any]:
        return {
            "selected_profile_id": self.selected_profile_id,
            "profiles": [profile.to_dict() for profile in self.profiles],
        }

    def find_profile(self, profile_id: str) -> DatabaseProfile | None:
        for profile in self.profiles:
            if profile.id == profile_id:
                return profile
        return None


class ConfigStore:
    def __init__(self, path=CONFIG_PATH, example_path=EXAMPLE_CONFIG_PATH):
        self.path = path
        self.example_path = example_path

    def load(self) -> AppConfig:
        self.write_example_if_missing()
        if not self.path.exists():
            config = AppConfig.create_default()
            self.save(config)
            return config
        return AppConfig.from_dict(json.loads(self.path.read_text(encoding="utf-8")))

    def save(self, config: AppConfig) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(config.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def write_example_if_missing(self) -> None:
        if self.example_path.exists():
            return
        self.example_path.parent.mkdir(parents=True, exist_ok=True)
        example_config = AppConfig.create_default()
        self.example_path.write_text(
            json.dumps(example_config.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
