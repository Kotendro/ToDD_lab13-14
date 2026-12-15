import random
from datetime import datetime, time, timedelta, timezone as dt_timezone

from django.core.management.base import BaseCommand
from django.utils import timezone
from faker import Faker

from main.db import get_db
from main.db.repository import receipt_snapshot
from main.documents import TRANSPORT_CHOICES
from main.forms.parcel import receipt_parcel_size

STORES = [
    ("Дом мебели", "Тюмень", "ул. Республики, д. 142", "625000"),
    ("МебельГрад", "Екатеринбург", "ул. Малышева, д. 5", "620014"),
    ("Уютный дом", "Челябинск", "пр. Ленина, д. 21", "454091"),
    ("Мебель Сибири", "Омск", "ул. Ленина, д. 10", "644024"),
    ("Комфорт Плюс", "Курган", "ул. Гоголя, д. 55", "640000"),
    ("Столы и стулья", "Пермь", "ул. Ленина, д. 64", "614000"),
]

FURNITURE = [
    ("Шкаф-купе «Комфорт»", 34990, 95.0, 200, 60, 230),
    ("Шкаф распашной «Классика»", 21990, 68.0, 120, 55, 210),
    ("Диван угловой «Модерн»", 45990, 82.0, 250, 160, 90),
    ("Диван прямой «Лофт»", 29990, 61.0, 210, 95, 85),
    ("Кресло «Релакс»", 12490, 18.5, 85, 90, 100),
    ("Кровать двуспальная «Сон»", 27990, 72.0, 210, 170, 110),
    ("Кровать односпальная «Юниор»", 14990, 38.0, 200, 95, 90),
    ("Матрас ортопедический 160×200", 18990, 25.0, 200, 160, 25),
    ("Стол обеденный раздвижной", 15990, 32.0, 140, 85, 76),
    ("Стол письменный «Студент»", 8990, 21.0, 120, 60, 75),
    ("Стул «Венский»", 3490, 5.5, 45, 50, 90),
    ("Стул офисный «Эргономик»", 9990, 14.0, 65, 65, 120),
    ("Комод «Скандинавия»", 13490, 36.0, 100, 45, 90),
    ("Тумба прикроватная", 4490, 9.0, 45, 40, 55),
    ("Тумба под ТВ «Медиа»", 11990, 28.0, 160, 40, 50),
    ("Стеллаж «Книжный»", 7990, 24.0, 80, 35, 190),
    ("Полка навесная", 1990, 3.5, 80, 20, 20),
    ("Прихожая «Компакт»", 16990, 45.0, 120, 40, 200),
    ("Кухонный гарнитур «Прованс» 2 м", 64990, 140.0, 200, 60, 220),
    ("Журнальный столик «Круг»", 5990, 11.0, 80, 80, 45),
    ("Зеркало напольное", 6490, 12.0, 60, 5, 170),
    ("Пуф «Мягкий»", 2990, 4.0, 45, 45, 45),
]


class Command(BaseCommand):
    help = "Генерация тестовых документов: товарные чеки мебельных магазинов и посылки"

    def add_arguments(self, parser):
        parser.add_argument(
            "--receipts",
            type=int,
            default=200,
            help="Сколько чеков создать (по умолчанию 200)",
        )
        parser.add_argument(
            "--delivery-share",
            type=float,
            default=0.85,
            help="Доля чеков, по которым оформлена посылка (по умолчанию 0.85)",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Очистить коллекции перед заполнением (и убрать остатки старой коллекции курьеров)",
        )

    def handle(self, *args, **options):
        self.fake = Faker("ru_RU")
        db = get_db()

        if options["clear"]:
            self.stdout.write("Очистка коллекций...")
            db.parcels.delete_many({})
            db.receipts.delete_many({})
            db.form_drafts.delete_many({})
            db.couriers.drop()
            if "courier.id_1" in db.parcels.index_information():
                db.parcels.drop_index("courier.id_1")

        self.stdout.write("Генерация чеков...")
        used_receipts = set(db.receipts.distinct("receipt_number"))
        receipts = [self.make_receipt(used_receipts) for _ in range(options["receipts"])]
        if receipts:
            db.receipts.insert_many(receipts)

        self.stdout.write("Генерация посылок...")
        couriers = [self.make_courier() for _ in range(25)]
        used_tracking = set(db.parcels.distinct("tracking_number"))
        parcels = []
        for receipt in receipts:
            if random.random() < options["delivery_share"]:
                parcel = self.make_parcel(receipt, couriers, used_tracking)
                if parcel is not None:
                    parcels.append(parcel)
        if parcels:
            db.parcels.insert_many(parcels)

        self.stdout.write(
            self.style.SUCCESS(
                f"Готово! Создано: {len(receipts)} чеков, {len(parcels)} посылок. "
                f"Всего в базе: {db.receipts.count_documents({})} чеков, "
                f"{db.parcels.count_documents({})} посылок."
            )
        )

    def unique(self, used, generate):
        """Сгенерировать значение, которого ещё нет в used, и запомнить его."""
        while True:
            value = generate()
            if value not in used:
                used.add(value)
                return value

    def make_name(self):
        if random.choice([True, False]):
            return {
                "last_name": self.fake.last_name_male(),
                "first_name": self.fake.first_name_male(),
                "middle_name": self.fake.middle_name_male() if random.random() > 0.1 else None,
            }
        return {
            "last_name": self.fake.last_name_female(),
            "first_name": self.fake.first_name_female(),
            "middle_name": self.fake.middle_name_female() if random.random() > 0.1 else None,
        }

    def make_phone(self):
        return f"+79{random.randint(100000000, 999999999)}"

    def make_address(self, city=None):
        return {
            "city": city or random.choice(STORES)[1],
            "street": self.fake.street_address(),
            "postal_code": self.fake.postcode(),
        }

    def make_passport(self, not_after):
        issued = not_after - timedelta(days=random.randint(365, 20 * 365))
        return {
            "series": f"{random.randint(0, 9999):04d}",
            "number": f"{random.randint(0, 999999):06d}",
            "issued_by": f"ОВД г. {self.fake.city_name()}",
            "issued_at": datetime.combine(issued.date(), time.min, tzinfo=dt_timezone.utc),
        }

    def make_receipt(self, used_numbers):
        """Чек: магазин, покупатель и 1-4 разных товара из каталога."""
        store_name, store_city, store_street, store_postal = random.choice(STORES)
        purchased_at = timezone.now() - timedelta(
            days=random.randint(1, 120),
            minutes=random.randint(0, 24 * 60),
        )
        items = []
        for name, price, weight, length, width, height in random.sample(
            FURNITURE, random.choices([1, 2, 3, 4], weights=[5, 3, 2, 1])[0]
        ):
            items.append(
                {
                    "name": name,
                    "article": f"MB-{random.randint(10000, 99999)}",
                    "quantity": random.choices([1, 2, 4], weights=[8, 2, 1])[0]
                    if price < 10000
                    else 1,
                    "price": float(price),
                    "weight_kg": weight,
                    "length_cm": length,
                    "width_cm": width,
                    "height_cm": height,
                }
            )

        customer_city = store_city if random.random() < 0.6 else random.choice(STORES)[1]
        return {
            "receipt_number": self.unique(
                used_numbers, lambda: f"RC-{random.randint(0, 999999):06d}"
            ),
            "purchased_at": purchased_at,
            "store": {
                "name": store_name,
                "address": {"city": store_city, "street": store_street, "postal_code": store_postal},
            },
            "customer": {
                **self.make_name(),
                "phone": self.make_phone(),
                "address": self.make_address(customer_city),
            },
            "items": items,
            "total": round(sum(item["price"] * item["quantity"] for item in items), 2),
        }

    def make_courier(self):
        return {
            **self.make_name(),
            "phone": self.make_phone(),
            "transport": random.choices(
                [value for value, _ in TRANSPORT_CHOICES],
                weights=[1, 1, 3, 6],
            )[0],
        }

    def make_parcel(self, receipt, couriers, used_tracking):
        """
        Посылка по чеку: отправитель - сотрудник магазина, получатель - покупатель
        (с паспортными данными), масса и габариты - по товарам чека.

        Даты реалистичные: отправка через 1-5 дней после покупки, доставка
        через 6 часов - 7 дней после отправки. Если отправка ещё не наступила,
        посылки нет (чек "ожидает отправки"); если доставка ещё не наступила,
        посылка "принята" или "в пути" без даты получения.
        """
        now = timezone.now()
        sent_at = receipt["purchased_at"] + timedelta(
            days=random.randint(1, 5), hours=random.randint(1, 12)
        )
        if sent_at > now:
            return None

        received_at = sent_at + timedelta(hours=random.randint(6, 24 * 7))
        if received_at > now:
            status = "accepted" if now - sent_at < timedelta(hours=12) else "in_transit"
            received_at = None
        else:
            status = random.choices(["delivered", "returned"], weights=[9, 1])[0]

        customer = receipt["customer"]
        store_address = receipt["store"]["address"]
        size = receipt_parcel_size(receipt)

        return {
            "tracking_number": self.unique(
                used_tracking, lambda: f"CD-{random.randint(0, 99999999):08d}"
            ),
            "receipt": receipt_snapshot(receipt),
            "sender": {
                **self.make_name(),
                "address": dict(store_address),
                "passport": self.make_passport(sent_at),
            },
            "recipient": {
                "last_name": customer["last_name"],
                "first_name": customer["first_name"],
                "middle_name": customer["middle_name"],
                "address": dict(customer["address"]),
                "passport": self.make_passport(sent_at),
            },
            "weight_kg": size["weight_kg"],
            "dimensions": {
                "length_cm": size["length_cm"],
                "width_cm": size["width_cm"],
                "height_cm": size["height_cm"],
            },
            "courier": dict(random.choice(couriers)),
            "status": status,
            "sent_at": sent_at,
            "received_at": received_at,
        }
