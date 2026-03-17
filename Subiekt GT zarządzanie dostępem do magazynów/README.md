# Subiekt GT - katalog aplikacji

Pełna dokumentacja projektu znajduje się w głównym pliku:

- [`../README.md`](../README.md)

## Co jest w tym katalogu

- `main.py` - punkt startowy aplikacji,
- `app/` - logika GUI, konfiguracji, połączeń SQL, logowania i obsługi wyjątków,
- `config/` - przykładowa i aktywna konfiguracja,
- `tests/` - testy jednostkowe,
- `requirements.txt` - zależności Python.

## Szybkie uruchomienie

### Linux / macOS

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

### Windows

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Ważne

- pakiety Python mogą zostać doinstalowane automatycznie przy starcie,
- sterownik ODBC dla SQL Server trzeba zainstalować osobno w systemie,
- aktywna konfiguracja tworzona jest jako `config/app_config.json`.
