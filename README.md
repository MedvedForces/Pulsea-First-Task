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

## Примеры запросов в PowerShell

Для PowerShell используйте `Invoke-RestMethod` и `ConvertTo-Json`: так тело запроса корректно передаётся как JSON без ручного экранирования кавычек.

Получить список тарифов:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/plans" -Method Get
```

Создать клиента:

```powershell
$clientBody = @{ name = "Алексей"; phone = "+79991234567" } | ConvertTo-Json
$client = Invoke-RestMethod -Uri "http://127.0.0.1:8000/clients" `
  -Method Post -ContentType "application/json" -Body $clientBody
$clientId = $client.id
```

Купить тариф с ID `2` для созданного клиента:

```powershell
$membershipBody = @{ plan_id = 2 } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8000/clients/$clientId/memberships" `
  -Method Post -ContentType "application/json" -Body $membershipBody
```

Отметить посещение:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/clients/$clientId/visits" -Method Post
```

Получить клиента и историю посещений:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/clients/$clientId" -Method Get
Invoke-RestMethod -Uri "http://127.0.0.1:8000/clients/$clientId/visits" -Method Get
```

## Тесты

```powershell
python -m pytest
```
