# BUGS

Audit of the internationalisation branch (languages from `settings.LANGUAGES`, django-modeltranslation, content
wizard, time zones, newsletter) and the code it touches.

## Bugs & Usability Issues

No issues found.

## Efficiency

No issues found.

## Clean Code Violations

No issues found.

## Security Vulnerabilities

No issues found (wizard input is validated by Django forms, rich text goes through `clean_html`, translated fields
are escaped in notifications, the newsletter view checks `is_staff`).

## Decided (not a bug)

- Unchecking a language in the edit wizard removes that translation: the user explicitly chose the languages.
- The first page a new visitor sees uses the site time zone; `locale.js` sets the time-zone cookie for later pages.

## Known, previously-investigated limitations

- Sending a newsletter notifies every subscriber in the request (mail + push per user). Fine for the current
  number of users; a background queue is needed before the list grows into the thousands.

## Law

- The new functional cookie `cq_time_zone` (browser time zone, one year) should be listed in the privacy policy /
  cookie notice. <!-- needs legal sign-off -->

## Fixed
- [x] aktionen/templates/add.html, users/templates/action_detail.html - action picker broke on translated texts with
  quotes - fixed: data passed with `json_script`, buttons built with DOM APIs (`aktionen.services.action_catalog`).
- [x] aktionen/templates/add.html, users/templates/action_detail.html - unescaped action texts in JS template
  literals - fixed: same change, regression test with quotes, backticks and `</script>`.
- [x] users/templates/action_detail.html - note of the edited action was always empty - fixed: reads
  `current_action.aktion.anmerkung`.
- [x] aktionen/views.py - weekly tracking used the server's day - fixed: the user's local date; test with Tokyo.
- [x] utils/functions.py - newsletter mails depended on the notification-mail setting - fixed: newsletter mails
  follow the newsletter setting; test.
- [x] core/content_wizard.py - errors were computed twice per render - fixed: `cached_property`.
- [x] core/middleware/time_zone_middleware.py - profile query on every request - fixed: time zone remembered in the
  session and refreshed when changed in the settings; test.
- [x] core/content_wizard.py - rich text holding only `&nbsp;` counted as filled in - fixed: HTML entities are
  unescaped before the emptiness check; tests in tests/test_content_wizard.py.
- [x] tests/test_carbon.py - middleware tests failed on PostgreSQL (database access without db fixture) - fixed: the
  fixture makes the database meter inert; pre-existing, also failing on the base commit.
- [x] tests/test_translations.py - plural entries were checked against the empty `msgstr` - fixed: every plural form
  is checked for placeholders and apostrophes.
- [x] personals/templates/personal_settings.html, core/all_messages.py - typos "Einstellungen Einstellungen" and
  "Abonent:innen" in source texts - fixed.
