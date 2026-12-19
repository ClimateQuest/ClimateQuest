"""Adds new entries to AktionenListe (idempotent, can be run repeatedly).

Run with:
    python manage.py shell < scripts/add_new_actions.py

Existing entries (matched by their German `name`) are updated, new ones are created.
1 Klimapunkt = 1 kg CO2e saved; `klimapunkte` is the saving per unit (see `mengeBeschreibung`).
Emission factors are conservative roundings of the sources linked in each entry (checked 2026-12).
"""

from aktionen.models import AktionenListe, Category

UBA_VERKEHR = "https://www.umweltbundesamt.de/themen/verkehr/emissionsdaten"
UBA_STROM = "https://www.umweltbundesamt.de/themen/co2-emissionen-pro-kilowattstunde-strom-2025-nur"


def link(url, text):
    return f'<a href="{url}">{text}</a>'


def sources(url, text):
    """Returns (source, source_en) in the same style as the existing entries."""
    return link(url, text), link(url, f"{text} (German)")


def sources_multi(*pairs):
    """Several sources, joined with ' / '."""
    return (
        " / ".join(link(u, t) for u, t in pairs),
        " / ".join(link(u, f"{t} (German)") for u, t in pairs),
    )


# Fallback English names, only used if a category does not exist yet.
CATEGORY_EN = {
    "Energie & Heizen": "Energy & Heating",
    "Ernährung": "Nutrition",
    "Konsum": "Consumption",
    "Mobilität": "Mobility",
    "Aktiv handeln": "Take action",
}

NEW_ACTIONS = [
    {
        # Leitungswasser ~0,35 g/l vs. Mineralwasser ~203 g/l (Lebenszyklus inkl. Flasche, Transport) -> ~0,2 kg
        "name": "1 Liter Leitungswasser statt Flaschenwasser trinken",
        "name_en": "Drink 1 liter of tap water instead of bottled water",
        "klimapunkte": 0.2,
        "mengeBeschreibung": "Liter",
        "mengeBeschreibung_en": "liters",
        "mengeBeschreibungSingular": "Liter",
        "mengeBeschreibungSingular_en": "liter",
        "anmerkung": "Gilt für Mineralwasser in Flaschen. Beim Aufsprudeln von Leitungswasser entsteht kein nennenswerter Mehraufwand.",
        "anmerkung_en": "Applies to bottled mineral water. Carbonating tap water at home adds no significant extra emissions.",
        "sources": sources_multi(
            ("https://www.umweltbundesamt.de/umwelttipps-fuer-den-alltag/essen-trinken/trinkwasser-aus-der-leitung-nachhaltig-gesund", "Umweltbundesamt"),
            ("https://www.test.de/Natuerliches-Mineralwasser-im-Test-4258945-5194259/", "Stiftung Warentest"),
        ),
        "max": 500.0,
        "track_weekly": False,
        "track_kilometerly": False,
        "category": "Ernährung",
    },
    {
        # Wärmepumpentrockner ~2 kWh/Ladung (1,5-2,5) x 0,344 kg/kWh (Strommix 2025) = ~0,7 kg
        "name": "1 Ladung Wäsche an der Luft trocknen statt im Trockner",
        "name_en": "Air-dry 1 load of laundry instead of using a tumble dryer",
        "klimapunkte": 0.7,
        "mengeBeschreibung": "Ladungen",
        "mengeBeschreibung_en": "loads",
        "mengeBeschreibungSingular": "Ladung",
        "mengeBeschreibungSingular_en": "load",
        "anmerkung": "Berechnet mit einem sparsamen Wärmepumpentrockner (ca. 2 kWh pro Ladung). Bei älteren Geräten ist die Ersparnis höher.",
        "anmerkung_en": "Calculated with an efficient heat pump dryer (approx. 2 kWh per load). Older devices save even more.",
        "sources": sources_multi(
            ("https://www.oeko.de/uploads/oeko/forschung_beratung/themen/nachhaltiger_konsum/infoblatt_trockner.pdf", "Öko-Institut"),
            (UBA_STROM, "Umweltbundesamt"),
        ),
        "max": 150.0,
        "track_weekly": False,
        "track_kilometerly": False,
        "category": "Energie & Heizen",
    },
    {
        # ~100 kWh/Jahr vermeidbarer Standby (co2online: bis 360 kWh/Jahr im Einfamilienhaus) = ~1,9 kWh/Woche x 0,344 = ~0,6 kg
        "name": "1 Woche Steckdosenleisten ausschalten (kein Standby)",
        "name_en": "1 week of switching off power strips (no standby)",
        "klimapunkte": 0.6,
        "mengeBeschreibung": "Wochen",
        "mengeBeschreibung_en": "weeks",
        "mengeBeschreibungSingular": "Woche",
        "mengeBeschreibungSingular_en": "week",
        "anmerkung": "Konservativ gerechnet mit ca. 100 kWh vermeidbarem Standby-Verbrauch pro Jahr. Je nach Geräten kann die Ersparnis deutlich höher sein.",
        "anmerkung_en": "Conservatively calculated with approx. 100 kWh of avoidable standby consumption per year. Depending on your devices, the savings can be much higher.",
        "sources": sources_multi(
            ("https://www.co2online.de/energie-sparen/strom-sparen/strom-sparen-stromspartipps/stromverbrauch-im-haushalt/", "co2online"),
            (UBA_STROM, "Umweltbundesamt"),
        ),
        "max": 0.0,
        "track_weekly": True,
        "track_kilometerly": False,
        "category": "Energie & Heizen",
    },
    {
        # ~500 kWh/Jahr (Spanne 560-1000 je nach Ausrichtung) / 52 = ~9,6 kWh/Woche x 0,344 = ~3,3 kg
        "name": "1 Woche ein Balkonkraftwerk betreiben",
        "name_en": "Run a balcony solar system for 1 week",
        "klimapunkte": 3.3,
        "mengeBeschreibung": "Wochen",
        "mengeBeschreibung_en": "weeks",
        "mengeBeschreibungSingular": "Woche",
        "mengeBeschreibungSingular_en": "week",
        "anmerkung": "Berechnet mit ca. 500 kWh Jahresertrag. Der tatsächliche Ertrag hängt von Ausrichtung, Neigung und Verschattung ab.",
        "anmerkung_en": "Calculated with approx. 500 kWh annual yield. The actual yield depends on orientation, tilt and shading.",
        "sources": sources_multi(
            ("https://solar.htw-berlin.de/rechner/stecker-solar-simulator/", "HTW Berlin"),
            (UBA_STROM, "Umweltbundesamt"),
        ),
        "max": 0.0,
        "track_weekly": True,
        "track_kilometerly": False,
        "category": "Energie & Heizen",
    },
    {
        # Pkw 164 g/Pkm bei 1,4 Pers. = ~230 g pro Fahrzeug-km; ein gemeinsames Fahrzeug spart 1 Fahrzeug-km pro 2 Personen-km -> ~0,11 kg pro Person und km
        "name": "1 Kilometer in einer Fahrgemeinschaft statt allein im Auto fahren",
        "name_en": "Share a car ride for 1 kilometer instead of driving alone",
        "klimapunkte": 0.11,
        "mengeBeschreibung": "Kilometer",
        "mengeBeschreibung_en": "kilometers",
        "mengeBeschreibungSingular": "Kilometer",
        "mengeBeschreibungSingular_en": "kilometer",
        "anmerkung": "Gerechnet pro Person bei zwei Personen im Auto, die sonst getrennt gefahren wären. Mit mehr Personen steigt die Ersparnis.",
        "anmerkung_en": "Calculated per person for two people in one car who would otherwise have driven separately. The savings increase with more people.",
        "sources": sources(UBA_VERKEHR, "Umweltbundesamt"),
        "max": 3000.0,
        "track_weekly": False,
        "track_kilometerly": True,
        "category": "Mobilität",
    },
    {
        # Flugzeug Inland 290 g/Pkm inkl. Nicht-CO2-Effekte (UBA, TREMOD 6.71B, 2024)
        "name": "1 Kilometer Flugreise ersatzlos vermeiden",
        "name_en": "Avoid 1 kilometer of air travel entirely",
        "klimapunkte": 0.29,
        "mengeBeschreibung": "Kilometer",
        "mengeBeschreibung_en": "kilometers",
        "mengeBeschreibungSingular": "Kilometer",
        "mengeBeschreibungSingular_en": "kilometer",
        "anmerkung": "Zum Beispiel Urlaub in der Nähe oder eine Videokonferenz statt einer Flugreise. Wer stattdessen mit der Bahn fährt, nutzt die Aktion \"Zug statt Flug\".",
        "anmerkung_en": "For example a vacation closer to home or a video call instead of a flight. If you take the train instead, use the action \"train instead of flying\".",
        "sources": sources(UBA_VERKEHR, "Umweltbundesamt"),
        "max": 5000.0,
        "track_weekly": False,
        "track_kilometerly": False,
        "category": "Mobilität",
    },
    {
        # Fraunhofer UMSICHT (2025): ca. 34,7 kg (37 %) weniger Treibhausgase bei aufbereiteten Smartphones
        "name": "1 generalüberholtes Smartphone statt eines neuen kaufen",
        "name_en": "Buy 1 refurbished smartphone instead of a new one",
        "klimapunkte": 34.7,
        "mengeBeschreibung": "Smartphones",
        "mengeBeschreibung_en": "smartphones",
        "mengeBeschreibungSingular": "Smartphone",
        "mengeBeschreibungSingular_en": "smartphone",
        "anmerkung": "Die Studie wurde von einem Unternehmen der Kreislaufwirtschaft beauftragt. Je nach Modell und Methode liegen die Werte zwischen ca. 35 und 100 kg.",
        "anmerkung_en": "The study was commissioned by a circular economy company. Depending on model and method, values range between approx. 35 and 100 kg.",
        "sources": sources(
            "https://www.umsicht.fraunhofer.de/en/press-media/press-releases/2025/reuse-of-it-equipment.html",
            "Fraunhofer UMSICHT",
        ),
        "max": 3.0,
        "track_weekly": False,
        "track_kilometerly": False,
        "category": "Konsum",
    },
]

created, updated = 0, 0
for data in NEW_ACTIONS:
    data = dict(data)
    source, source_en = data.pop("sources")
    category_name = data.pop("category")
    category, _ = Category.objects.get_or_create(
        name=category_name, defaults={"name_en": CATEGORY_EN.get(category_name, category_name)}
    )
    name = data.pop("name")
    _, was_created = AktionenListe.objects.update_or_create(
        name=name,
        defaults={**data, "source": source, "source_en": source_en, "category": category},
    )
    created += was_created
    updated += not was_created
    print(("created: " if was_created else "updated: ") + name)

print(f"Done: {created} created, {updated} updated.")
