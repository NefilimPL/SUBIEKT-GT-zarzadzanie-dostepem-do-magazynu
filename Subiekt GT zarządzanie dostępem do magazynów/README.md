# Subiekt GT - zarządzanie dostępem do magazynów

Desktopowa aplikacja w Pythonie do zarządzania dostępem użytkowników Subiekt GT do magazynów w bazach SQL Server.

## Zakres

- wybór profilu połączenia do jednej z wielu baz SQL Server,
- obsługa `Windows Authentication` oraz `SQL Server Authentication`,
- pobieranie listy baz danych z serwera SQL i wybór bazy z dropdownu w głównym oknie,
- wykrywanie magazynów z wybranej bazy,
- dwie listy użytkowników obok siebie:
  użytkownicy z dostępem i bez dostępu,
- zmiana dostępu przez drag-and-drop albo przyciski,
- dolna lista wszystkich użytkowników wykrytych w bazie,
- edytowalna konfiguracja SQL osobno dla każdego profilu i każdej funkcji,
- test połączenia i test aktualnego zapytania SQL,
- logi TXT i globalny catcher nieobsłużonych wyjątków.

## Wymagania

- Python 3.12+
- SQL Server ODBC Driver 17 lub 18
- pakiety z `requirements.txt`

Automatyczna instalacja dotyczy pakietow Python. Sterownik ODBC dla SQL Server
nadal musi byc zainstalowany w systemie operacyjnym.

## Instalacja

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Przy uruchomieniu aplikacja wykrywa brakujace pakiety z `requirements.txt` i pyta
o ich instalacje. Jezeli da sie pokazac proste okno GUI, potwierdzenie pojawi sie
w okienku. W przeciwnym razie aplikacja zapyta w konsoli.

Na Windows aktywacja środowiska zwykle wygląda tak:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Konfiguracja

- Pierwsze uruchomienie tworzy `config/app_config.json`.
- Przykładowy plik referencyjny jest zapisany w `config/app_config.example.json`.
- Każdy profil przechowuje własne dane połączeniowe oraz własne zapytania SQL.
- Profil zapisuje serwer, sposób uwierzytelniania i domyślną bazę, ale w głównym GUI bazę możesz przełączyć z listy rozwijalnej bez wchodzenia do ustawień.
- Dostępne placeholdery w zapytaniach:
  `{{warehouse_symbol}}`, `{{user_id}}`

Domyślna logika została ustawiona zgodnie z przekazanymi przykładami:

- lista baz danych pobierana jest z `sys.databases`,
- lista z dostępem korzysta z `NOT EXISTS` dla `sl_MagazynProfil`,
- nadanie dostępu wykonuje `DELETE` na `sl_MagazynProfil`,
- odebranie dostępu wykonuje `INSERT` do `sl_MagazynProfil`.

Jeżeli w Twojej bazie `sl_MagazynProfil` ma dodatkowe wymagane kolumny, zmień zapytanie `Odbierz dostęp` w konfiguracji GUI.

## Logi i wyjątki

- logi TXT zapisywane są w katalogu `logs/`,
- krytyczne wyjątki są przechwytywane globalnie i zapisywane do logu,
- błędy połączeń i błędy SQL pojawiają się też w oknach komunikatów GUI.

## Testy pomocnicze

```bash
python3 -m unittest discover -s tests
```
