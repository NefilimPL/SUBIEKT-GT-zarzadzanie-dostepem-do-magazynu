# Subiekt GT - zarządzanie dostępem do magazynów
<img width="1540" height="960" alt="python_3LHNKmypcO" src="https://github.com/user-attachments/assets/337ebe09-55c0-4ddc-bcfc-5e97ab99cbff" />

Desktopowa aplikacja w Pythonie do nadawania i odbierania dostępu użytkowników Subiekta GT do magazynów zapisanych w bazach Microsoft SQL Server.

Projekt działa bezpośrednio na SQL Server. Nie wymaga osobnego API ani warstwy pośredniej. Operator wybiera profil połączenia, bazę danych i magazyn, a następnie zarządza użytkownikami metodą drag-and-drop albo przyciskami akcji.

## Dlaczego ten projekt

W wielu wdrożeniach Subiekta GT dostęp do magazynów jest rozproszony, ręcznie sprawdzany i trudny do audytu. Ta aplikacja porządkuje ten proces:

- centralizuje profile połączeń do wielu serwerów i baz,
- pozwala szybko przełączać bazę danych bez ponownej konfiguracji,
- pokazuje użytkowników z dostępem i bez dostępu obok siebie,
- umożliwia testowanie połączenia i zapytań SQL przed użyciem produkcyjnym,
- zapisuje logi i błędy do plików TXT.

## Najważniejsze zastosowania

| Zastosowanie | Co daje w praktyce |
| --- | --- |
| Administracja uprawnieniami magazynowymi | Szybkie nadanie lub odebranie dostępu konkretnemu użytkownikowi |
| Obsługa wielu baz Subiekta GT | Jeden interfejs dla wielu środowisk, oddziałów lub instancji |
| Wdrożenia i utrzymanie | Test połączenia, test SQL i osobne profile dla różnych serwerów |
| Audyt operacyjny | Podgląd wszystkich użytkowników oraz rozdzielenie na listy z dostępem i bez dostępu |
| Dostosowanie do nietypowych baz | Edytowalne zapytania SQL dla każdej funkcji aplikacji |
<img width="1280" height="820" alt="python_47bDS2nuQX" src="https://github.com/user-attachments/assets/8533b62f-9385-42d3-b5ad-c37626ca7b1f" />
<img width="1280" height="820" alt="python_vX47YAZvDI" src="https://github.com/user-attachments/assets/72b3aefa-4552-455a-aa36-d73c3d1f55d0" />

## Jak to działa

```mermaid
flowchart LR
    A[Uruchomienie aplikacji] --> B[Sprawdzenie zależności Python]
    B --> C[Wczytanie config/app_config.json]
    C --> D[Wybór profilu SQL Server]
    D --> E[Pobranie listy baz z master]
    E --> F[Wybór bazy danych]
    F --> G[Pobranie magazynów i wszystkich użytkowników]
    G --> H[Wybór magazynu]
    H --> I[Lista użytkowników z dostępem]
    H --> J[Lista użytkowników bez dostępu]
    I --> K[Odbierz dostęp]
    J --> L[Nadaj dostęp]
    K --> M[Wykonanie SQL aktualizującego uprawnienia]
    L --> M
    M --> G
```

## Architektura w skrócie

```mermaid
flowchart TB
    U[Operator] --> GUI[GUI PySide6]
    GUI --> CFG[ConfigStore<br/>JSON]
    GUI --> DB[DatabaseClient<br/>pyodbc]
    GUI --> LOG[logs/*.txt]
    DB --> SQL[(Microsoft SQL Server)]
    SQL --> D1[sys.databases]
    SQL --> D2[sl_Magazyn]
    SQL --> D3[pd_Uzytkownik]
    SQL --> D4[sl_MagazynProfil]
```

## Co użytkownik widzi w aplikacji

| Obszar okna | Rola |
| --- | --- |
| Górny panel informacyjny | Liczba wszystkich użytkowników, z dostępem i bez dostępu |
| Pasek sterowania | Wybór profilu serwera, bazy danych i magazynu oraz akcje `Odśwież`, `Połącz z serwerem`, `Konfiguracja SQL` |
| Lewa lista | Użytkownicy bez dostępu do wybranego magazynu |
| Prawa lista | Użytkownicy z dostępem do wybranego magazynu |
| Dolna tabela | Wszyscy aktywni użytkownicy wykryci w aktualnej bazie |
| Pasek statusu | Informacja o ostatniej operacji lub błędzie |

## Sposoby połączenia z SQL Server

### 1. Szybkie połączenie z głównego okna

Przycisk `Połącz z serwerem` otwiera uproszczone okno, w którym można:

- wykryć dostępne połączenia lokalne,
- wpisać nazwę serwera ręcznie,
- wybrać sposób uwierzytelniania,
- przetestować połączenie,
- automatycznie utworzyć lub dopasować profil połączenia.

To najszybsza ścieżka do rozpoczęcia pracy, szczególnie gdy znasz serwer, ale nie chcesz od razu wypełniać całego formularza konfiguracyjnego.

### 2. Pełny profil połączenia w konfiguracji

Okno `Konfiguracja SQL` pozwala zapisać kompletny profil:

- nazwę profilu,
- nazwę serwera lub instancji,
- opcjonalny port,
- metodę uwierzytelniania,
- domyślną bazę danych,
- listę baz widocznych w głównym oknie,
- sterownik ODBC,
- timeout połączenia,
- dodatkowe parametry connection string,
- komplet zapytań SQL używanych przez aplikację.

### 3. Windows Authentication

Tryb zalecany w środowiskach domenowych lub tam, gdzie operator uruchamia aplikację na koncie mającym uprawnienia do SQL Server.

Charakterystyka:

- aplikacja używa `Trusted_Connection=yes`,
- konto Windows jest wykrywane i pokazywane w GUI,
- nie trzeba wpisywać loginu i hasła SQL.

### 4. SQL Server Authentication

Tryb przydatny wtedy, gdy dostęp realizowany jest przez dedykowany login SQL.

Charakterystyka:

- aplikacja zapisuje `UID` i `PWD` w connection string,
- login i hasło są przechowywane w `config/app_config.json`,
- warto ograniczyć dostęp do pliku konfiguracyjnego na poziomie systemu.

### 5. Automatyczne wykrywanie instancji

Na Windows aplikacja potrafi wykryć lokalne instancje SQL Server przez odczyt nazw instancji z rejestru systemowego i podpowiedzieć takie warianty jak:

- `localhost`
- `localhost\\SQLEXPRESS`
- `.\\SQLEXPRESS`
- `NAZWA-KOMPUTERA\\SQLEXPRESS`

Jeżeli nic nie zostanie znalezione, nazwę serwera można wpisać ręcznie.

### 6. Ręczne połączenie po nazwie serwera lub porcie

Obsługiwane są typowe warianty:

| Scenariusz | Pole `serwer` | Pole `port` |
| --- | --- | --- |
| Lokalna instancja SQL Express | `.\\SQLEXPRESS` | puste |
| Zdalny serwer z nazwą instancji | `sql-demo\\INSTANCJA` | puste |
| Zdalny serwer po TCP | `192.0.2.10` | `1433` |
| Serwer DNS po TCP | `sql-demo.local` | `1433` |

Jeżeli `port` jest ustawiony, aplikacja składa adres serwera w formacie `SERWER,PORT`.

### 7. Dodatkowe parametry połączenia

Profil pozwala dopisać własny fragment connection string, np.:

```ini
TrustServerCertificate=yes;
Encrypt=yes;TrustServerCertificate=yes;
ApplicationIntent=ReadWrite;
```

Domyślnie profil używa:

```ini
TrustServerCertificate=yes;
```

## Przepływ pracy operatora

1. Uruchom aplikację.
2. Wybierz istniejący profil albo użyj `Połącz z serwerem`.
3. Pobierz lub wybierz bazę danych.
4. Wybierz magazyn z listy.
5. Przeciągnij użytkownika między listami albo użyj przycisków `Nadaj dostęp` / `Odbierz dostęp`.
6. Aplikacja wykona odpowiednie zapytanie SQL i natychmiast odświeży obie listy.
7. Wynik operacji pojawi się na pasku statusu, a szczegóły błędów trafią do logów.

## Konfiguracja profili i baz

Każdy profil jest niezależny. Oznacza to osobne:

- dane połączeniowe,
- ustawienia uwierzytelniania,
- domyślną bazę danych,
- filtrowanie baz widocznych w głównym oknie,
- zestaw zapytań SQL,
- ostatnio wybrany symbol magazynu.

Pliki konfiguracyjne:

- `Subiekt GT zarządzanie dostępem do magazynów/config/app_config.json` - aktywna konfiguracja tworzona przy pierwszym uruchomieniu,
- `Subiekt GT zarządzanie dostępem do magazynów/config/app_config.example.json` - plik referencyjny z przykładowym profilem.

Jeżeli zaznaczysz tylko wybrane bazy jako widoczne, główne okno pokaże wyłącznie ten podzbiór. Jeśli nie zaznaczysz żadnej, pokaże wszystkie wykryte bazy.

## Mapa zapytań SQL

Każda funkcja aplikacji ma osobny szablon SQL konfigurowany per profil.

| Klucz | Rola | Kiedy jest używany | Placeholdery |
| --- | --- | --- | --- |
| `list_databases` | pobranie listy baz na serwerze | po odświeżeniu profilu i w konfiguracji | brak |
| `list_warehouses` | pobranie magazynów z aktywnej bazy | po wyborze bazy | brak |
| `list_all_users` | pobranie wszystkich aktywnych użytkowników | po wyborze bazy | brak |
| `list_users_with_access` | pobranie użytkowników z dostępem do magazynu | po wyborze magazynu i po zmianie uprawnień | `{{warehouse_symbol}}` |
| `list_users_without_access` | pobranie użytkowników bez dostępu do magazynu | po wyborze magazynu i po zmianie uprawnień | `{{warehouse_symbol}}` |
| `grant_access` | aktualizacja dostępu przy przeniesieniu na listę z dostępem | akcja operatora | `{{warehouse_symbol}}`, `{{user_id}}` |
| `revoke_access` | aktualizacja dostępu przy przeniesieniu na listę bez dostępu | akcja operatora | `{{warehouse_symbol}}`, `{{user_id}}` |

Placeholdery są zamieniane na parametry `?` i przekazywane przez `pyodbc`, więc aplikacja nie skleja wartości ręcznie w treści SQL.

## Ważna uwaga o domyślnej logice SQL

Domyślne szablony są zgodne z aktualną logiką projektu, ale wymagają świadomej weryfikacji przed użyciem produkcyjnym.

W obecnej domyślnej konfiguracji:

- `list_users_with_access` używa warunku `NOT EXISTS` na `sl_MagazynProfil`,
- `list_users_without_access` używa `EXISTS`,
- `grant_access` wykonuje `DELETE`,
- `revoke_access` wykonuje `INSERT`.

To może być poprawne, jeśli w Twoim wdrożeniu tabela `sl_MagazynProfil` działa jak lista wyjątków lub blokad, a nie klasyczna lista przydzielonych uprawnień.

Przed wdrożeniem:

1. sprawdź na kopii bazy, co naprawdę oznacza rekord w `sl_MagazynProfil`,
2. zweryfikuj czy tabela wymaga dodatkowych kolumn przy `INSERT`,
3. w razie potrzeby zmień cztery zapytania odpowiedzialne za listy i zmianę dostępu.

## Testowanie połączenia i SQL

Okno konfiguracji udostępnia dwa testy:

- `Test połączenia` weryfikuje, czy można zalogować się do SQL Server,
- `Test aktualnego SQL` uruchamia wybrane zapytanie z przykładowymi wartościami `warehouse_symbol` i `user_id`.

Dla testów SQL aplikacja wykonuje rollback po zakończeniu testu, dzięki czemu samo sprawdzanie zapytania nie powinno pozostawiać zmian w danych.

## Logowanie i obsługa błędów

Aplikacja zapisuje logi w katalogu:

```text
Subiekt GT zarządzanie dostępem do magazynów/logs/
```

Cechy diagnostyki:

- log dzienny w formacie `subiekt_access_YYYYMMDD.txt`,
- przechwytywanie wyjątków globalnych i wątkowych,
- komunikaty przyjazne dla użytkownika dla najczęstszych błędów SQL,
- informacje o błędach w GUI i pełniejsze szczegóły w pliku logu.

Typowe komunikaty są tłumaczone m.in. dla:

- błędnego loginu SQL,
- braku dostępu do bazy,
- nieosiągalnego serwera lub instancji,
- timeoutu połączenia,
- użycia przykładowego profilu zamiast rzeczywistego.

## Wymagania

- Python 3.12+
- Microsoft ODBC Driver 17 lub 18 for SQL Server
- pakiety z `requirements.txt`

Pakiety Python mogą zostać doinstalowane automatycznie przy starcie aplikacji. Sterownik ODBC dla SQL Server musi być zainstalowany osobno w systemie operacyjnym.

## Instalacja i uruchomienie

### Linux / macOS

```bash
cd "Subiekt GT zarządzanie dostępem do magazynów"
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

### Windows

```powershell
cd "Subiekt GT zarządzanie dostępem do magazynów"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Co dzieje się przy pierwszym uruchomieniu

1. aplikacja sprawdza brakujące biblioteki z `requirements.txt`,
2. w razie potrzeby proponuje automatyczną instalację,
3. tworzy przykładowy plik `config/app_config.example.json`,
4. tworzy właściwy `config/app_config.json`, jeśli jeszcze nie istnieje,
5. uruchamia główne okno z przykładowym profilem wymagającym uzupełnienia.

## Struktura repozytorium

```text
.
├── README.md
├── LICENSE
└── Subiekt GT zarządzanie dostępem do magazynów
    ├── README.md
    ├── main.py
    ├── requirements.txt
    ├── app
    │   ├── bootstrap.py
    │   ├── config.py
    │   ├── config_dialog.py
    │   ├── database.py
    │   ├── defaults.py
    │   ├── exceptions.py
    │   ├── logging_setup.py
    │   ├── main_window.py
    │   └── server_discovery.py
    ├── config
    │   └── app_config.example.json
    └── tests
        ├── test_bootstrap.py
        ├── test_config_store.py
        ├── test_database.py
        └── test_server_discovery.py
```

## Testy

```bash
cd "Subiekt GT zarządzanie dostępem do magazynów"
python -m unittest discover -s tests
```

## Dobre praktyki wdrożeniowe

- najpierw przetestuj aplikację na kopii bazy,
- zweryfikuj semantykę tabeli `sl_MagazynProfil` w swojej instalacji,
- ogranicz dostęp do pliku `config/app_config.json`, jeśli zapisujesz login i hasło SQL,
- trzymaj osobne profile dla środowisk testowych i produkcyjnych,
- po zmianach w zapytaniach używaj `Test aktualnego SQL` zanim dopuścisz operatorów do pracy.

## Szybki start

Jeżeli chcesz tylko uruchomić aplikację:

```bash
cd "Subiekt GT zarządzanie dostępem do magazynów"
python main.py
```

Pełna konfiguracja i opis działania znajdują się w tym README, a skrócony README techniczny pozostaje również w katalogu aplikacji.
