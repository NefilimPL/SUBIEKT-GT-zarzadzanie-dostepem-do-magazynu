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
