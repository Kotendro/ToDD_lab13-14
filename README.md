# Интернет-магазин мебели и курьерская доставка (БД 13-14)

Django + MongoDB. Два типа документов из списка тем (пункт 5 задания):

- **№16 «Интернет-магазин мебели. Товарный чек»** - коллекция `receipts`;
- **№5 «Курьерская доставка. Информация о посылке»** - коллекция `parcels`.

Документы связаны: посылка доставляет покупку по чеку (один чек - одна посылка).
Главная страница - карточки «чек + посылка», которые собираются запросом
`aggregate` с `$lookup`.

## Запуск

```bash
docker compose up -d
pip install -r requirements.txt
npm install
npm run build
python manage.py seed --clear
python manage.py runserver
```

- `seed` создаёт 200 чеков и посылки примерно по 85% из них (`--receipts N`, `--delivery-share 0.85`, `--clear` - очистить коллекции).
- `npm run dev` - пересборка CSS на лету при правке шаблонов.
- Подключение к MongoDB: переменные `MONGO_URI` и `MONGO_DB`
  (по умолчанию `mongodb://courier:courier@127.0.0.1:27017/?authSource=admin`, база `courier_delivery`).
- Посмотреть документы прямо в базе:
  `docker exec -it courier_mongo mongosh -u courier -p courier`, затем `use courier_delivery`, `db.parcels.findOne()`.

## Документы

**Товарный чек** (`receipts`)
```
{
  receipt_number: "RC-123456",
  purchased_at: ISODate,
  store:    { name, address: { city, street, postal_code } },
  customer: { last_name, first_name, middle_name, phone,
              address: { city, street, postal_code } },
  items: [ { name, article, quantity, price, weight_kg,
             length_cm, width_cm, height_cm }, ... ],
  total: 54990.0
}
```

**Посылка** (`parcels`) - самодостаточный документ, всё о посылке внутри него:
```
{
  tracking_number: "CD-12345678",
  receipt:   { id: ObjectId чека, number: "RC-123456" },
  sender:    { last_name, first_name, middle_name,
               address:  { city, street, postal_code },
               passport: { series, number, issued_by, issued_at } },
  recipient: { ...как sender... },
  weight_kg: 84.5,
  dimensions: { length_cm, width_cm, height_cm },
  courier: { last_name, first_name, middle_name, phone,
             transport: "foot" | "bike" | "car" | "van" },
  status: "accepted" | "in_transit" | "delivered" | "returned",
  sent_at: ISODate, received_at: ISODate | null
}
```

- По одному чеку одна посылка - уникальный частичный индекс на `receipt.id`.
- Номер чека хранится в посылке копией и обновляется при изменении чека.
- Чек, по которому оформлена посылка, удалить нельзя.
- В форме посылки чек выбирается через список чеков; по нему заполняются
  получатель, адрес отправителя (магазин), масса и габариты.
- Черновики форм на время выбора хранятся в `form_drafts` с TTL-индексом (удаляются через час).

## Структура

- `main/db/` - подключение к MongoDB, индексы, репозитории коллекций (find / insert / update / delete / aggregate).
- `main/documents/` - описание полей документов для таблиц, фильтров и отчётов.
- `main/forms/` - формы документов, форма фильтров (строит запрос MongoDB), валидаторы.
- `main/views/` - CRUD-вьюхи (общие в `common/`), главная с карточками (`index.py`), отчёты.
- `main/reports/` - два отчёта «список документов по параметрам» (чеки и посылки) и их PDF.
- `main/management/commands/seed.py` - генерация тестовых данных.
