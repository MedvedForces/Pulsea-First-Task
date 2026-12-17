# Pulsea Membership API

## Запуск локально

Требуется Python 3.10 или новее.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```



Уточнение по реализации:

1) Не активный абонемент будет заменен активным при покупке
2) Если у клиента тариф безлимит, при ответе в поле days у REST будет лежать null

Свагер документация: `http://127.0.0.1:8000/docs`.

## Примеры запросов через `curl.exe` в PowerShell

В URL вместо `1` укажите ID клиента, полученный при регистрации.

Получить список тарифов:

```powershell
curl.exe --% http://127.0.0.1:8000/plans
```

Создать клиента:

```powershell
curl.exe --% -X POST http://127.0.0.1:8000/clients -H "Content-Type: application/json" -d "{\"name\":\"Alexey\",\"phone\":\"+79991234567\"}"
```

Купить тариф с ID `2`:

```powershell
curl.exe --% -X POST http://127.0.0.1:8000/clients/1/memberships -H "Content-Type: application/json" -d "{\"plan_id\":2}"
```

Отметить посещение:

```powershell
curl.exe --% -X POST http://127.0.0.1:8000/clients/1/visits
```

Получить клиента и историю посещений:

```powershell
curl.exe --% http://127.0.0.1:8000/clients/1
curl.exe --% http://127.0.0.1:8000/clients/1/visits
```

Найти клиента по телефону (`+` в номере передаётся как `%2B`):

```powershell
curl.exe --% http://127.0.0.1:8000/clients?phone=%2B79991234567
```

## Тесты

```powershell
python -m pytest
```
