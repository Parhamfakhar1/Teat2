import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.users.models import City, Province


class Command(BaseCommand):
    help = "Load province and city reference data from the bundled JSON files."

    def add_arguments(self, parser):
        parser.add_argument(
            "--data-dir",
            help="Directory containing provinces.json and cities.json.",
            default=str(Path(settings.BASE_DIR) / "Scripts"),
        )

    def handle(self, *args, **options):
        data_dir = Path(options["data_dir"])
        provinces = self._read_rows(data_dir / "provinces.json")
        cities = self._read_rows(data_dir / "cities.json")

        province_by_source_id = {}
        with transaction.atomic():
            for row in provinces:
                source_id = self._required_value(row, "id", "province")
                name = self._required_value(row, "name", "province")
                province, _ = Province.objects.update_or_create(
                    province_id=source_id,
                    defaults={"name": name},
                )
                province_by_source_id[source_id] = province

            for row in cities:
                source_id = self._required_value(row, "id", "city")
                name = self._required_value(row, "name", "city")
                province_source_id = self._required_value(row, "province_id", "city")
                province = province_by_source_id.get(province_source_id)
                if province is None:
                    raise CommandError(
                        f"City {source_id} references unknown province {province_source_id}."
                    )
                City.objects.update_or_create(
                    city_id=source_id,
                    province=province,
                    defaults={"name": name},
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Loaded {len(provinces)} provinces and {len(cities)} cities."
            )
        )

    @staticmethod
    def _read_rows(path):
        try:
            rows = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CommandError(f"Could not read reference data from {path}.") from exc
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise CommandError(f"Reference data in {path} must be a JSON list of objects.")
        return rows

    @staticmethod
    def _required_value(row, field, item_type):
        value = row.get(field)
        if value is None or not str(value).strip():
            raise CommandError(f"A {item_type} row is missing its {field} value.")
        return str(value).strip()
