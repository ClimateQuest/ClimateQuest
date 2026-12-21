# BUGS

Audit of the internationalisation branch (languages from `settings.LANGUAGES`, django-modeltranslation, content
wizard, time zones, newsletter) and the code it touches.

## Bugs & Usability Issues

- [ ] static/pwa/register_sw.js:28 - the browser asks for notification permission on the very first page load, even
  for visitors who are not logged in (who cannot receive push messages at all). Expected: ask only for logged-in
  users, after a click on an "enable notifications" button that explains what they get.

## Efficiency

No issues found.

## Clean Code Violations

No issues found.

## Security Vulnerabilities

No issues found (wizard input is validated by Django forms, rich text goes through `clean_html`, translated fields
are escaped in notifications, the newsletter view checks `is_staff`).

## Decided (not a bug)

- Unchecking a language in the edit wizard removes that translation: the user explicitly chose the languages.
- The first page a new visitor sees uses the site time zone; `locale.js` sets the time-zone cookie for later pages
  (only with consent, category "timezone" of the cookie banner).
- The time-zone cookie is not re-checked against the consent on the server: it can only exist with consent, and
  `locale.js` deletes it on the next page after consent is withdrawn (one request may still use it).
- A time zone copied into the profile stays after consent is withdrawn; it is an account setting the user can change
  (documented in the privacy policy, section 4.3).

## Known, previously-investigated limitations

- iOS app versions released before the registration token cannot register new push tokens (403) until the app
  sends `registration_token` (README, "iOS-App: Push-Token registrieren"). Devices registered earlier keep working.
  Users who stay logged in only get a token at their next login.
- Sending a newsletter notifies every subscriber in the request (mail + push per user). Fine for the current
  number of users; a background queue is needed before the list grows into the thousands.

## Law

- home/templates/datenschutz.html sections 4.2-4.5 (cookie table, time zone, Google/Apple sign-in, push) were
  written from the code; the legal assessment (especially § 25 Abs. 2 Nr. 2 TDDDG for the service worker and
  `messages` cookie, the third-country statement for Mozilla, Art. 6 Abs. 1 lit. c for the consent record) needs
  review by a lawyer or data protection officer. <!-- needs legal sign-off -->
- personals/adapters.py `_build_username` - sign-in with Google/Apple makes the real name the public username
  (privacy by default, Art. 25 DSGVO). Documented in the policy (4.4); consider a random or chosen username instead.
  <!-- needs product decision -->
- The privacy policy mentions YouTube (sections 3 and "Übermittlung in Drittländer"), but nothing is embedded: the
  only YouTube reference is a plain link (pages/templates/aknachhaltigkeit.html) and `clean_html` strips iframes.
  <!-- remove the mention after legal review -->
- The consent stored in localStorage never expires; supervisory authorities expect asking again after a reasonable
  time (often 6-12 months). <!-- needs product decision -->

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
- [x] static/js/locale.js - `cq_time_zone` was set without consent (§ 25 TDDDG) for a year - fixed: own banner
  category "timezone", set for 180 days only with consent, deleted when consent is missing or withdrawn; a stored
  choice from before the category existed asks again; documented in the privacy policy (4.2, 4.3).
- [x] core/middleware/time_zone_middleware.py - the URL-encoded cookie (`Asia%2FTokyo`) was never decoded, so the
  browser's time zone was never used - fixed: `unquote`; regression test.
- [x] templates/base.html - the review prompt counted level-ups in localStorage (`rating-count`, needs consent) -
  fixed: the server decides (`utils.action_feedback.request_review`, level 2), nothing stored in the browser.
- [x] templates/base.html, static/js/christmas.js - untranslated German texts in the review prompt and the Christmas
  switch - fixed: gettext.
- [x] home/templates/datenschutz.html - cookies, localStorage, the service worker cache, Google/Apple sign-in and push
  notifications were not documented; wrong name of the TDDDG - fixed: sections 4.2-4.5, tests keep the storage table
  and the code in sync (tests/test_privacy.py).

- [x] personals/views.py `register_ios_device` - High: anybody could register an APNs token for any `user_id` and
  receive that user's push messages - fixed: the page hands the app a signed registration token at login (30 days,
  void after a password change or deactivation); the endpoint requires it and ignores the session cookie, so the
  missing CSRF check cannot be abused; rejected attempts are logged. Requires the iOS app update.
