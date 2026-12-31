# ClimateQuest - Allgemeines

Dieses Projekt ist eine Django Webanwendung, die Nutzerinnen und Nutzer dazu motiviert, mehr für den Klimaschutz zu tun,
und zusätzlich Wissen zu dieser Thematik verbreitet. Die App ist
unter [https://climate-quest.de](https://climate-quest.de) verfügbar. Weitere Informationen zu der Funktionsweise der
App findest du [hier](https://climate-quest.de/artikel/artikel_detail/5).

---
---

# Lokale Installation

Wenn du das Projekt lokal ausführen odeer bearbeiten möchtest, folge dieser Anleitung. Sie erklärt Schritt für
Schritt, ...

- wie du das Projekt lokal einrichtest
- wie du eine virtuelle Umgebung erstellst
- wie du alle Abhängigkeiten installierst
- wie du die Datenbank vorbereitest
- wie du den lokalen Server startest

> [!CAUTION]
> Beachte allerdings, dass dieses Projekt nicht für externe Mitarbeit gedacht ist. Daher bitte keine Pull Requests,
Issues oder Feature‑Vorschläge einreichen. Feedback und Verbesserungsvorschläge können allerdings gerne
unter [diesem Formular](https://docs.google.com/forms/d/e/1FAIpQLSdRLG2HmXiJ0cT74Tfd1EmOPguJHS7xLNngVFjQY5BVKcD8mA/viewform)
gegeben werden.

---

## Voraussetzungen

Um das Projekt auszuführen, benötigst du:

| Komponente            | Erklärung                                     |
|-----------------------|-----------------------------------------------|
| **Python 3.10+**      | Django benötigt eine moderne Python-Version   |
| **pip**               | Installiert die Python-Abhängigkeiten         |
| **virtualenv / venv** | Sorgt für eine isolierte Entwicklungsumgebung |
| **SQLite**            | Standard-Datenbank, keine Installation nötig  |

---

## Projekt herunterladen

Klonen des Repositories:

```bash
git clone https://github.com/Hipposmile/ClimateQuest.git
cd ClimateQuest
```

**Warum?**  
Damit hast du eine lokale Kopie des Projekts, mit der du arbeiten kannst.

---

## Virtuelle Umgebung erstellen

Eine virtuelle Umgebung verhindert Versionskonflikte mit anderen Projekten.

Erstellen:

```bash
python3 -m venv venv
```

Aktivieren:

**macOS / Linux**

```bash
source venv/bin/activate
```

**Windows**

```bash
venv\Scripts\activate
```

---

## Abhängigkeiten installieren

Alle benötigten Pakete stehen in `requirements.txt`.

```bash
pip install -r requirements.txt
```

**Warum?**  
Damit Django und alle weiteren Bibliotheken verfügbar sind.

---

## Datenbank vorbereiten

Django verwendet Migrationen, um die Datenbankstruktur zu erstellen.

```bash
python manage.py migrate
```

Optional: Admin‑Benutzer erstellen

```bash
python manage.py createsuperuser
```

**Warum?**  
Damit die Tabellen existieren und du dich im Django‑Admin anmelden kannst.

---

## Server starten

```bash
python manage.py runserver
```

Die Anwendung ist nun erreichbar unter:

```
http://127.0.0.1:8000/
```

**Warum?**  
Dies startet den integrierten Django‑Entwicklungsserver, ideal für lokale Entwicklung.

---

## Tests, Linter und Übersetzungen

Entwicklungs-Abhängigkeiten installieren (enthält pytest, coverage, Playwright, ruff, polib) und einmalig den
Browser für die JavaScript-Tests laden:

```bash
pip install -r requirements-dev.txt
```

```bash
python -m playwright install --with-deps chromium
```

Alle Tests inklusive 100 % Coverage auf SQLite **und** PostgreSQL ausführen:

```bash
make test
```

Schneller Gesamtcheck mit einem Befehl (fehlende Migrationen, alle Tests, 100 % Coverage), standardmäßig auf SQLite,
mit `TEST_DB=postgres` auf PostgreSQL:

```bash
bash scripts/test_coverage.sh
```

Für PostgreSQL werden `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD` (und optional `PGDATABASE`) gelesen; der Benutzer
braucht das Recht, die Test-Datenbank anzulegen. Nur eine Datenbank testen: `make test-sqlite` bzw. `make test-postgres`. Zuvor ausführen: `export PGHOST=localhost PGUSER=tester PGPASSWORD=testpw123 PGDATABASE=postgres`!

**JavaScript:** Die Tests in `tests/js` bedienen die echten Seiten in einem Chromium-Browser. Beide Befehle oben
verlangen auch für das JavaScript 100 % Coverage (Dateien in `static/js` außer der Fremdbibliothek `qrcode.min.js`,
der Service Worker und alle `<script>`-Blöcke der Templates). Nur diese Tests ausführen:

```bash
python -m tests.js.coverage erase
```

```bash
pytest tests/js
```

```bash
python -m tests.js.coverage
```

Gemessen werden ausgeführte Zeilen und Blöcke; ein `if` ohne `else` gilt als abgedeckt, sobald sein Rumpf lief.
Bewusst abgeschalteter Code steht zwischen `// js-coverage: off` und `// js-coverage: on`.

```bash
make lint      # ruff check + ruff format --check
make format    # Code automatisch formatieren
```

Übersetzungen (`gettext` muss installiert sein): nach Änderungen an Texten im Projektverzeichnis
`python manage.py makemessages -a` und `python manage.py makemessages -d djangojs -a` ausführen, die `.po`-Dateien
ergänzen (z. B. mit `/translate-django-i18n`) und danach `python manage.py compilemessages`.
Die Tests schlagen fehl, wenn Einträge leer, `fuzzy`, veraltet oder nicht kompiliert sind.

## Mehrsprachigkeit

Alle Sprachen kommen aus `LANGUAGES` in `ClimateQuest/base_settings.py`; Quelltexte sind Deutsch. Inhalte
(Artikel, Petitionen, Events, Newsletter, Forum, Kategorien, Aktionen, Level, Benachrichtigungen) werden mit
django-modeltranslation pro Sprache gespeichert (`feld_<sprache>`). Fehlt ein Text, wird er in dieser Reihenfolge
gesucht: aktive Sprache → `FALLBACK_LANGUAGE_CODE` (`en`) → alle weiteren Sprachen; die Seite zeigt dann einen
Hinweis. Rechts-nach-links-Sprachen (z. B. `ar`, `he`) bekommen automatisch `dir="rtl"`.

Eine neue Sprache hinzufügen:

1. Eintrag in `LANGUAGES` ergänzen, z. B. `("fr", "Français")`.
2. `python manage.py makemigrations` (legt die Spalten `*_fr` an) und `python manage.py migrate`.
3. `python manage.py makemessages -a`, `python manage.py makemessages -d djangojs -a`, Texte übersetzen
   (`/translate-django-i18n`), `python manage.py compilemessages`.

Sonst ist keine Code-Änderung nötig: Sprachwahl, Wizard-Schritte, URL-Präfixe, Fallback und Zahlen-/Datumsformate
richten sich nach `LANGUAGES`.

Zeitzonen: Zeiten werden in UTC gespeichert und in der Zeitzone der Person angezeigt (Profil-Einstellung, sonst vom
Browser erkannt und im Cookie `cq_time_zone` gemerkt, sonst `TIME_ZONE`). E-Mails nutzen Sprache und Zeitzone der
Empfänger:innen.

## iOS-App: Push-Token registrieren

Nach dem Login schickt die Seite der App die Nachricht `logged-in`
(`window.webkit.messageHandlers["logged-in"]`) mit `user_id` und einem signierten `registration_token`
(30 Tage gültig, ungültig nach Passwortänderung). Die App muss den Token speichern und bei der Registrierung
mitsenden:

```http
POST /personals/api/devices/ios/register/
Content-Type: application/json

{"apns_token": "...", "registration_token": "...", "bundle_id": "...", "app_version": "...", "user_id": 42}
```

`user_id` ist optional, muss aber zum Token passen. Ohne gültigen Token antwortet der Server mit `403`; dann den
Nutzer erneut anmelden lassen, um einen frischen Token zu bekommen. Die Session-Cookies werden hier bewusst nicht
ausgewertet.

## Deployment der Mehrsprachigkeits-Migrationen

Die Migrationen kopieren bestehende Texte in die Sprachspalten (`RunPython`, umkehrbar). Die alten Spalten bleiben
erhalten, es geht also nichts verloren. Trotzdem vorher sichern:

```bash
pg_dump --format=custom --file=climatequest-vor-i18n.dump climatequest
```

```bash
python manage.py migrate
python manage.py compilemessages
python manage.py collectstatic --noinput
```

Rollback: auf die Migrationen vor der Umstellung zurückgehen (die Rückwärts-Migrationen schreiben die Texte in die
alten Spalten zurück) und danach den alten Code ausrollen:

```bash
python manage.py migrate aktionen 0017 && python manage.py migrate artikel 0012 && python manage.py migrate events 0003 && python manage.py migrate forum 0004 && python manage.py migrate hall_of_fame 0005 && python manage.py migrate home 0007 && python manage.py migrate newsletter 0002 && python manage.py migrate personals 0017 && python manage.py migrate petitions 0027
```

Schlägt der Rollback fehl, die Sicherung zurückspielen:

```bash
pg_restore --clean --if-exists --dbname=climatequest climatequest-vor-i18n.dump
```

Einstellungen: `ClimateQuest.settings` (Entwicklung), `ClimateQuest.settingsprod` (Produktion, Geheimnisse aus
Umgebungsvariablen/`.env`), `ClimateQuest.settingstest` (Tests).

---

# Energie- und CO₂-Sparmaßnahmen

- **Emoji-Schrift:** `static/fonts/OpenMoji-subset.woff2` (≈ 29 KB) enthält nur die tatsächlich verwendeten Emojis. Die
  vollständige Schrift (2,6 MB) liegt unter `tools/fonts/`. Wird irgendwo ein **neues** Emoji
  (`<span class="emoji">&#x....;</span>`) verwendet, danach `tools/subset_emoji_font.sh` ausführen
  (`pip install fonttools brotli`).
- **Bilder:** `<picture>`-Elemente nutzen korrekte `sizes`-Werte, damit nur die Bildbreite geladen wird, die wirklich
  angezeigt wird. Die PNG/JPG-Fallbacks sind klein gehalten (nur für sehr alte Browser).
- **Komprimierung:** Dynamische Seiten werden per gzip ausgeliefert, statische Dateien vorab mit Brotli/gzip (`Brotli` in
  `requirements.txt`).
- **Bibliotheken nur bei Bedarf:** Quill (Editor) und der QR-Code-Generator werden erst geladen, wenn sie gebraucht werden.
- **Dunkles Farbschema:** Bei Geräten mit aktivierter Systemeinstellung „Dunkel“ (`prefers-color-scheme: dark`) wird
  automatisch ein dunkles Farbschema genutzt (spart Strom auf OLED-Displays). Die Farben stehen als CSS-Variablen in
  `static/css/style.css`; für Hintergründe bitte `--color-surface` statt `--color-white` verwenden.
- **Startseiten-Statistik** wird 10 Minuten zwischengespeichert, Lottie-Animationen starten erst per Klick/Tap.
- **Bilder im Karussell** sind auf 1280 px Breite begrenzt.
