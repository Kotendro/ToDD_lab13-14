import random
from datetime import datetime, time, timedelta, timezone as dt_timezone

from django.core.management.base import BaseCommand
from django.utils import timezone
from faker import Faker

from main.db import get_db
from main.db.repository import courier_snapshot
from main.documents import STATUS_CHOICES, TRANSPORT_CHOICES


class Command(BaseCommand):
    help = "Генерация тестовых документов: курьеры и посылки"

    def add_arguments(self, parser):
        parser.add_argument(
            "--couriers",
            type=int,
            default=200,
            help="Сколько курьеров создать (по умолчанию 200)",
        )
        parser.add_argument(
            "--parcels",
            type=int,
            default=200,
            help="Сколько посылок создать (по умолчанию 200)",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Очистить коллекции перед заполнением",
        )

    def handle(self, *args, **options):
        self.fake = Faker("ru_RU")
        db = get_db()

        if options["clear"]:
            self.stdout.write("Очистка коллекций...")
            db.parcels.delete_many({})
            db.couriers.delete_many({})

        self.stdout.write("Генерация курьеров...")
        used_phones = set(db.couriers.distinct("phone"))
        couriers = [self.make_courier(used_phones) for _ in range(options["couriers"])]
        if couriers:
            db.couriers.insert_many(couriers)

        all_couriers = list(db.couriers.find())

        self.stdout.write("Генерация посылок...")
        used_numbers = set(db.parcels.distinct("tracking_number"))
        parcels = [
            self.make_parcel(all_couriers, used_numbers) for _ in range(options["parcels"])
        ]
        if parcels:
            db.parcels.insert_many(parcels)

        self.stdout.write(
            self.style.SUCCESS(
                f"Готово! Создано: {len(couriers)} курьеров, {len(parcels)} посылок. "
                f"Всего в базе: {db.couriers.count_documents({})} курьеров, "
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
        is_male = random.choice([True, False])
        if is_male:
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

    def make_date(self, start_days_ago, end_days_ago):
        day = timezone.localdate() - timedelta(days=random.randint(end_days_ago, start_days_ago))
        return datetime.combine(day, time.min, tzinfo=dt_timezone.utc)

    def make_courier(self, used_phones):
        return {
            **self.make_name(),
            "phone": self.unique(used_phones, lambda: f"+79{random.randint(100000000, 999999999)}"),
            "transport": random.choices(
                [value for value, _ in TRANSPORT_CHOICES],
                weights=[2, 3, 4, 2],
            )[0],
            "hired_at": self.make_date(5 * 365, 30),
            "is_active": random.random() > 0.15,
        }

    def make_person(self):
        """Отправитель или получатель: ФИО, адрес и паспорт."""
        return {
            **self.make_name(),
            "address": {
                "city": self.fake.city_name(),
                "street": self.fake.street_address(),
                "postal_code": self.fake.postcode(),
            },
            "passport": {
                "series": f"{random.randint(0, 9999):04d}",
                "number": f"{random.randint(0, 999999):06d}",
                "issued_by": f"ОВД г. {self.fake.city_name()}",
                "issued_at": self.make_date(20 * 365, 365),
            },
        }

    def make_parcel(self, couriers, used_numbers):
        """
        Посылка со случайным статусом. Даты согласованы со статусом:
        у доставленных и возвращённых есть дата получения (позже отправления),
        у принятых и находящихся в пути её нет.
        """
        sent_at = timezone.now() - timedelta(
            days=random.randint(0, 90),
            minutes=random.randint(0, 24 * 60),
        )
        status = random.choices(
            [value for value, _ in STATUS_CHOICES],
            weights=[1, 2, 6, 1],
        )[0]

        received_at = None
        if status in ("delivered", "returned"):
            received_at = min(
                sent_at + timedelta(hours=random.randint(4, 24 * 7)),
                timezone.now(),
            )

        courier = None
        if couriers and status != "accepted":
            courier_document = random.choice(couriers)
            courier = courier_snapshot(courier_document["_id"], courier_document)

        return {
            "tracking_number": self.unique(
                used_numbers, lambda: f"CD-{random.randint(0, 99999999):08d}"
            ),
            "sender": self.make_person(),
            "recipient": self.make_person(),
            "weight_kg": round(random.uniform(0.1, 30), 2),
            "dimensions": {
                "length_cm": random.randint(10, 120),
                "width_cm": random.randint(10, 80),
                "height_cm": random.randint(5, 80),
            },
            "courier": courier,
            "status": status,
            "sent_at": sent_at,
            "received_at": received_at,
        }
