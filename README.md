# Курьерская доставка (БД 13-14)

Django + MongoDB. Два типа документов: **посылки** (`parcels`) и **курьеры** (`couriers`).

## Запуск

```bash
docker compose up -d
pip install -r requirements.txt
npm install
npm run build
python manage.py seed --clear
python manage.py runserver
```

- `seed` создаёт 200 курьеров и 200 посылок (`--couriers N`, `--parcels N`, `--clear` - очистить коллекции).
- `npm run dev` - пересборка CSS на лету при правке шаблонов.
- Подключение к MongoDB: переменные `MONGO_URI` и `MONGO_DB`
  (по умолчанию `mongodb://courier:courier@127.0.0.1:27017/?authSource=admin`, база `courier_delivery`).
- Посмотреть документы прямо в базе:
  `docker exec -it courier_mongo mongosh -u courier -p courier`, затем `use courier_delivery`, `db.parcels.findOne()`.

## Документы

**Посылка**
```
{
  tracking_number: "CD-12345678",
  sender:    { last_name, first_name, middle_name,
               address:  { city, street, postal_code },
               passport: { series, number, issued_by, issued_at } },
  recipient: { ...как sender... },
  weight_kg: 2.5,
  dimensions: { length_cm, width_cm, height_cm },
  courier: { id: ObjectId, full_name, phone } | null,
  status: "accepted" | "in_transit" | "delivered" | "returned",
  sent_at: ISODate, received_at: ISODate | null
}
```
Данные курьера встроены в посылку копией (денормализация): при изменении курьера
копии обновляются во всех его посылках (`update_many`), курьера с посылками удалить нельзя.

**Курьер**
```
{ last_name, first_name, middle_name, phone, transport: "foot" | "bike" | "car" | "van",
  hired_at: ISODate, is_active: true }
```

## Структура

- `main/db/` - подключение к MongoDB, индексы, репозитории коллекций (find / insert / update / delete / aggregate).
- `main/documents/` - описание полей документов для таблиц, фильтров и отчётов.
- `main/forms/` - формы документов, форма фильтров (строит запрос MongoDB), валидаторы.
- `main/views/` - CRUD-вьюхи (общие в `common/`), главная, отчёт.
- `main/reports/` - отчёт "список документов по параметрам" и его PDF.
- `main/management/commands/seed.py` - генерация тестовых данных.
