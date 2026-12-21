"""Data migration: derive ``period_days`` from the German unit the period logic used to compare by name.

Reversible: going back only drops the column again (the old code reads the unit name instead).
"""

from django.db import migrations

# The unit names (German, lower case) the old code treated as time spans, frozen at the time of writing.
DAYS_PER_GERMAN_UNIT = {"tag": 1, "woche": 7, "monat": 30}


def fill_period_days(apps, schema_editor):
    AktionenListe = apps.get_model("aktionen", "AktionenListe")
    for action in AktionenListe.objects.all():
        unit = (action.mengeBeschreibungSingular_de or action.mengeBeschreibungSingular or "").strip().lower()
        if unit in DAYS_PER_GERMAN_UNIT:
            action.period_days = DAYS_PER_GERMAN_UNIT[unit]
            action.save(update_fields=["period_days"])


class Migration(migrations.Migration):
    dependencies = [
        ("aktionen", "0020_aktionenliste_period_days"),
    ]

    operations = [
        migrations.RunPython(fill_period_days, migrations.RunPython.noop),
    ]
