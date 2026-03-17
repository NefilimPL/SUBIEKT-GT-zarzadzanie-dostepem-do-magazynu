from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

APP_NAME = "Subiekt GT - Zarzadzanie dostepem do magazynow"
BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"
CONFIG_PATH = CONFIG_DIR / "app_config.json"
EXAMPLE_CONFIG_PATH = CONFIG_DIR / "app_config.example.json"
LOG_DIR = BASE_DIR / "logs"
EXAMPLE_SERVER = r".\SQLEXPRESS"
EXAMPLE_DATABASE = "DEMO_DB"
EXAMPLE_PROFILE_NAME = "Przykladowy profil SQL"
EXAMPLE_PROFILE_NAME_DISPLAY = "Przykładowy profil SQL"
SERVER_PLACEHOLDER_TEXT = r"np. localhost lub .\SQLEXPRESS"

AUTH_MODE_WINDOWS = "windows"
AUTH_MODE_SQL_SERVER = "sql_server"
AUTHENTICATION_OPTIONS = OrderedDict(
    [
        (AUTH_MODE_WINDOWS, "Windows Authentication"),
        (AUTH_MODE_SQL_SERVER, "SQL Server Authentication"),
    ]
)

DEFAULT_TEST_VALUES = {
    "warehouse_symbol": "MAG_TEST",
    "user_id": 1001,
}

QUERY_DEFINITIONS = OrderedDict(
    [
        (
            "list_databases",
            {
                "label": "Lista baz danych",
                "description": "Zapytanie do pobierania dostepnych baz danych z serwera SQL.",
            },
        ),
        (
            "list_warehouses",
            {
                "label": "Lista magazynow",
                "description": "Zapytanie do pobierania wszystkich magazynow widocznych w GUI.",
            },
        ),
        (
            "list_all_users",
            {
                "label": "Lista wszystkich uzytkownikow",
                "description": "Zapytanie do pobierania wszystkich aktywnych uzytkownikow w bazie.",
            },
        ),
        (
            "list_users_with_access",
            {
                "label": "Uzytkownicy z dostepem",
                "description": "Zapytanie do pobierania uzytkownikow, ktorzy maja dostep do wybranego magazynu.",
            },
        ),
        (
            "list_users_without_access",
            {
                "label": "Uzytkownicy bez dostepu",
                "description": "Zapytanie do pobierania uzytkownikow, ktorzy nie maja dostepu do wybranego magazynu.",
            },
        ),
        (
            "grant_access",
            {
                "label": "Nadaj dostep",
                "description": "Zapytanie wykonywane po przeniesieniu uzytkownika do listy z dostepem.",
            },
        ),
        (
            "revoke_access",
            {
                "label": "Odbierz dostep",
                "description": "Zapytanie wykonywane po przeniesieniu uzytkownika do listy bez dostepu.",
            },
        ),
    ]
)

PLACEHOLDER_HELP = (
    "Dostepne placeholdery: {{warehouse_symbol}}, {{user_id}}. "
    "Wstawiane sa jako parametry SQL, bez recznego konkatenowania wartosci."
)


def _sql_nvarchar_literal(value: str) -> str:
    return "N'" + value.replace("'", "''") + "'"


def _user_full_name_expression(prefix: str = "") -> tuple[str, str, str, str]:
    identifier = f"{prefix}uz_Identyfikator"
    first_name = f"{prefix}uz_Imie"
    last_name = f"{prefix}uz_Nazwisko"
    fallback = f"{identifier} AS user_full_name"
    both_names = (
        "LTRIM(RTRIM(CONCAT("
        f"COALESCE(NULLIF({first_name}, ''), ''), "
        "CASE "
        f"WHEN NULLIF({first_name}, '') IS NOT NULL "
        f"AND NULLIF({last_name}, '') IS NOT NULL THEN ' ' "
        "ELSE '' END, "
        f"COALESCE(NULLIF({last_name}, ''), '')"
        "))) AS user_full_name"
    )
    first_only = f"COALESCE(NULLIF({first_name}, ''), {identifier}) AS user_full_name"
    last_only = f"COALESCE(NULLIF({last_name}, ''), {identifier}) AS user_full_name"
    return fallback, both_names, first_only, last_only


def _user_full_name_preamble(prefix: str = "") -> str:
    fallback, both_names, first_only, last_only = _user_full_name_expression(prefix)
    return f"""
DECLARE @UserTableId INT = COALESCE(OBJECT_ID(N'dbo.pd_Uzytkownik'), OBJECT_ID(N'pd_Uzytkownik'));
DECLARE @HasFirstName BIT = CASE
    WHEN EXISTS (
        SELECT 1
        FROM sys.columns
        WHERE object_id = @UserTableId
          AND name = 'uz_Imie'
    ) THEN 1 ELSE 0 END;
DECLARE @HasLastName BIT = CASE
    WHEN EXISTS (
        SELECT 1
        FROM sys.columns
        WHERE object_id = @UserTableId
          AND name = 'uz_Nazwisko'
    ) THEN 1 ELSE 0 END;
DECLARE @UserFullNameSelect NVARCHAR(MAX) = {_sql_nvarchar_literal(fallback)};
IF @HasFirstName = 1 AND @HasLastName = 1
BEGIN
    SET @UserFullNameSelect = {_sql_nvarchar_literal(both_names)};
END
ELSE IF @HasFirstName = 1
BEGIN
    SET @UserFullNameSelect = {_sql_nvarchar_literal(first_only)};
END
ELSE IF @HasLastName = 1
BEGIN
    SET @UserFullNameSelect = {_sql_nvarchar_literal(last_only)};
END;
""".strip()


def _build_list_all_users_sql() -> str:
    return f"""
{_user_full_name_preamble()}

DECLARE @Sql NVARCHAR(MAX) = N'
SELECT
    uz_Id AS user_id,
    uz_Identyfikator AS user_identifier,
    ' + @UserFullNameSelect + N'
FROM pd_Uzytkownik
WHERE uz_Status = 1
ORDER BY 3, 2;';

EXEC sp_executesql @Sql;
""".strip()


def _build_list_users_by_access_sql(*, has_access: bool) -> str:
    exists_clause = "EXISTS" if has_access else "NOT EXISTS"
    return f"""
DECLARE @MagId INT = (
    SELECT TOP (1) mag_Id
    FROM sl_Magazyn
    WHERE mag_Symbol = {{{{warehouse_symbol}}}}
);

{_user_full_name_preamble("u.")}

DECLARE @Sql NVARCHAR(MAX) = N'
SELECT
    u.uz_Id AS user_id,
    u.uz_Identyfikator AS user_identifier,
    ' + @UserFullNameSelect + N'
FROM pd_Uzytkownik u
WHERE u.uz_Status = 1
  AND {exists_clause} (
      SELECT 1
      FROM sl_MagazynProfil p
      WHERE p.pf_IdObiektu = @MagId
        AND p.pf_idUzytkownika = u.uz_Id
  )
ORDER BY 3, 2;';

EXEC sp_executesql @Sql, N'@MagId INT', @MagId = @MagId;
""".strip()


LEGACY_DEFAULT_SQL = {
    "list_all_users": """
SELECT
    uz_Id AS user_id,
    uz_Identyfikator AS user_identifier
FROM pd_Uzytkownik
WHERE uz_Status = 1
ORDER BY uz_Identyfikator;
""".strip(),
    "list_users_with_access": """
DECLARE @MagId INT = (
    SELECT TOP (1) mag_Id
    FROM sl_Magazyn
    WHERE mag_Symbol = {{warehouse_symbol}}
);

SELECT
    u.uz_Id AS user_id,
    u.uz_Identyfikator AS user_identifier
FROM pd_Uzytkownik u
WHERE u.uz_Status = 1
  AND NOT EXISTS (
      SELECT 1
      FROM sl_MagazynProfil p
      WHERE p.pf_IdObiektu = @MagId
        AND p.pf_idUzytkownika = u.uz_Id
  )
ORDER BY u.uz_Identyfikator;
""".strip(),
    "list_users_without_access": """
DECLARE @MagId INT = (
    SELECT TOP (1) mag_Id
    FROM sl_Magazyn
    WHERE mag_Symbol = {{warehouse_symbol}}
);

SELECT
    u.uz_Id AS user_id,
    u.uz_Identyfikator AS user_identifier
FROM pd_Uzytkownik u
WHERE u.uz_Status = 1
  AND EXISTS (
      SELECT 1
      FROM sl_MagazynProfil p
      WHERE p.pf_IdObiektu = @MagId
        AND p.pf_idUzytkownika = u.uz_Id
  )
ORDER BY u.uz_Identyfikator;
""".strip(),
}


DEFAULT_SQL = {
    "list_databases": """
SELECT
    name AS database_name
FROM sys.databases
WHERE state_desc = 'ONLINE'
  AND database_id > 4
ORDER BY name;
""".strip(),
    "list_warehouses": """
SELECT
    mag_Id AS warehouse_id,
    mag_Symbol AS warehouse_symbol,
    mag_Nazwa AS warehouse_name
FROM sl_Magazyn
ORDER BY mag_Symbol;
""".strip(),
    "list_all_users": _build_list_all_users_sql(),
    "list_users_with_access": _build_list_users_by_access_sql(has_access=False),
    "list_users_without_access": _build_list_users_by_access_sql(has_access=True),
    "grant_access": """
DELETE p
FROM sl_MagazynProfil p
JOIN sl_Magazyn m ON m.mag_Id = p.pf_IdObiektu
WHERE p.pf_idUzytkownika = {{user_id}}
  AND m.mag_Symbol = {{warehouse_symbol}};
""".strip(),
    "revoke_access": """
DECLARE @MagId INT = (
    SELECT TOP (1) mag_Id
    FROM sl_Magazyn
    WHERE mag_Symbol = {{warehouse_symbol}}
);

IF @MagId IS NOT NULL
AND NOT EXISTS (
    SELECT 1
    FROM sl_MagazynProfil
    WHERE pf_IdObiektu = @MagId
      AND pf_idUzytkownika = {{user_id}}
)
BEGIN
    INSERT INTO sl_MagazynProfil (pf_IdObiektu, pf_idUzytkownika)
    VALUES (@MagId, {{user_id}});
END;
""".strip(),
}
