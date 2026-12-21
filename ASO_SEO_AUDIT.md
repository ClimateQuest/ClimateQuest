# ClimateQuest – ASO / SEO / AI-visibility audit (21.12.2026)

**Scope note:** This cloud session's network blocks climate-quest.de, apps.apple.com and play.google.com,
so the live store listings and the live website could not be read. Section A was **verified in the code**
(Django test client against this repository). Sections C/D are checklists to compare against your current
listings. Production may differ if a reverse proxy (nginx etc.) serves some files before Django.
Check those items with `curl -I https://climate-quest.de/robots.txt` and the similar commands below.

Priority: 🔴 blocks discovery or app linking · 🟠 large effect · 🟢 worthwhile

---

## A. Website: technical SEO (in code, verified)

1. 🔴 **`/sitemap.xml` crashes with HTTP 500.** `newsletter/sitemaps.py:10` returns `"newletter_overview"`
   (typo). The URL name is `newsletter_overview`. Google/Bing therefore get no sitemap at all.
   Add a test that fetches `/en/sitemap.xml` and expects 200.
2. 🔴 **Crawler and app-verification files are redirected.** `LanguageFallbackMiddleware` sends a 302 for every
   path without `/de/` or `/en/`:
   - `/robots.txt` → `/en/robots.txt`
   - `/sitemap.xml` → `/en/sitemap.xml`
   - `/.well-known/assetlinks.json` → `/en/.well-known/assetlinks.json`. **Android TWA verification and Play app links
     do not accept redirects.** The Android app then shows the browser URL bar, and links do not open the app.
   - `/apple-app-site-association` → redirect. **Apple does not follow redirects for AASA**, so universal links fail.
   Fix: add `/robots.txt`, `/sitemap.xml`, `/.well-known/`, `/apple-app-site-association`, `/llms.txt`, `/favicon.ico`,
   `/sw.js` to `EXCLUDED_PATH_PREFIXES` in `core/middleware/language_middleware.py`.
3. 🔴 **The AASA file has no usable content** (`templates/aasa.json`). It uses the old `"appID"` key without `"paths"`,
   so it matches no URL. Use the current format:
   `{"applinks":{"details":[{"appIDs":["B7BTC4NDP8.de.climate-quest"],"components":[{"/":"/*"}]}]}}`. Also serve it at
   `/.well-known/apple-app-site-association` (that is the path Apple checks first). Check that the bundle ID is correct.
4. 🔴 **robots.txt rules match nothing.** Every real URL starts with `/de/` or `/en/`, but the `Disallow:` lines have no
   prefix (e.g. `/personals/settings/`). Use `Disallow: /*/personals/settings/` and the same for the other lines.
5. 🟠 **The sitemap lists pages that should not be indexed and leaves out good ones.**
   - Remove: login, register, reset_password, personal settings, add/create/join/edit forms
     (`add_aktionen`, `add_artikel`, `add_event`, `add_forum_post`, `create_family`, `join_family`, `create_community`,
     `join_community`). Also remove **the Klimapunkte, Level and History pages of every active user**
     (`users/sitemaps.py`). That is thin, duplicate content and puts user profiles in search engines (privacy).
     Add `<meta name="robots" content="noindex">` to these pages.
   - `ArtikelDetailSitemap` uses `Artikel.objects.all()`, so **blocked articles** are listed too. Filter with `blocked=False`.
   - Add: `/pages/facts/`, `/companies-schools`, newsletter detail pages, and the landing pages in G.
   - In production, check that the Sites framework domain is `climate-quest.de` (the test DB shows `example.com`).
6. 🟠 **Each page has two `<meta name="description">` tags.** `base.html` always outputs the generic one, and `{% block meta %}`
   adds a second. Put the default inside the block, or add a `{% block description %}`.
7. 🟠 **No `<link rel="canonical">` and no `hreflang` tags in `<head>`.** Only the sitemap has alternates. Add
   `canonical` and `alternate hreflang="de|en|x-default"` to `base.html`. Without them, `/de/x` and `/en/x` compete with each other.
8. 🟠 **Titles have weak keywords.**
   - Home page: `Startseite - ClimateQuest`. Better: `ClimateQuest – Klimaschutz-App: CO₂ sparen & Klimapunkte sammeln`
     (EN: `ClimateQuest – Climate Action App: Cut CO₂, Earn Points`).
   - Base default is `MyPage`.
   - The brand appears twice in `hall_of_fame_detail.html`, `track.html` and `templates/socialaccount/*.html`
     (`… - ClimateQuest - ClimateQuest`).
   - `companies_and_schools.html` is titled only `Schulen`. Better: `Klimaschutz-Projekt für Schulen & Unternehmen`.
9. 🟠 **Open Graph and Twitter tags are the same on every page** (`og:title` is always "ClimateQuest", the description is generic).
   Make them per page, at least for articles, events, forum posts and facts, so that shared links look specific.
   `og:url` uses `build_absolute_uri` (keeps query strings). Use the canonical URL.
10. 🟠 **The JSON-LD in `base.html` is risky and incomplete.**
    - `aggregateRating 5.0 / 4` is hard-coded. Google requires ratings that are real and visible on the page, or it can issue a
      manual action. Remove it, or fill it from real store data.
    - `operatingSystem: "iOS, macOS, Web"` leaves out **Android**.
    - Add `installUrl`/`downloadUrl`, plus `sameAs` with both store URLs, a `screenshot` and `inLanguage`.
    - Add an `Organization` schema (name, logo, url, sameAs to social profiles).
    - Add `Article` schema on articles, `Event` schema on events (can appear in Google's event results), `DiscussionForumPosting`
      on forum posts, and `FAQPage` on a FAQ page.
    - Output this block only on the relevant pages, not on all pages including logged-in ones.
11. 🟠 **The home page has no store links.** Only `/pages/mobile-apps/` links to the App Store and Play Store. Add official
    store badges to the logged-out home page (hero) and the footer. This also gives search engines and AI tools the link
    between website and apps.
12. 🟢 **Two `<h1>` elements per page.** The share dialog in `base.html:894` is an `<h1>`; make it `<h2>`/`<p>`. The home page `<h1>` is a temperature
    statistic. Make the main `<h1>` say what ClimateQuest is ("Die App, die Klimaschutz zum Spiel macht").
13. 🟢 **English article meta description is broken** (`artikel_detail.html:5`): German "bei" in the English text and a misplaced quote.
    Use the article's own summary or first 155 characters as the description.
14. 🟢 `user-scalable=no` in the viewport meta: Lighthouse/accessibility penalty. Remove it.
15. 🟢 `christmas.js` loads on every page all year. Load it only in December (helps Core Web Vitals slightly).
16. 🟢 The `/` → `/en/`|`/de/` redirect is a 302 based on `Accept-Language`. Add `Vary: Accept-Language, Cookie`.
    Googlebot crawls without the header and lands on **/en/** first, so make sure German pages can be reached through hreflang and the sitemap (see 7, 1).
17. 🟢 Typo on the mobile apps page: "Lade dir die mobilen App …" → "die mobile App".

## B. Web app manifest / PWA (in code)

18. 🟢 Add `"related_applications"` (play + itunes) to `static/pwa/manifest.json`, so Chrome can offer the Play app instead of
    the PWA install.
19. 🟢 Icons have no `type` and no `"purpose": "maskable"` icon. `categories` could be `["lifestyle","education"]`. Translate
    `description` and `shortcuts` (or serve a manifest per language).

## C. App Store (iOS): configuration in App Store Connect (please compare with your listing)

20. 🟠 **App name (30 chars) with a keyword:** e.g. `ClimateQuest: Klimaschutz-App`.
21. 🟠 **Subtitle (30 chars):** a benefit with keywords that are not in the name, e.g. `CO₂ sparen & nachhaltig leben`.
22. 🟠 **Keyword field (100 chars):** commas, no spaces, no words that are already in the name or subtitle, singular forms, no "app".
    Example: `nachhaltigkeit,umwelt,klima,co2-rechner,fußabdruck,challenge,gewohnheit,grün,vegan,bäume,streak,schule`
23. 🟠 **Use the English (UK) localization.** The German storefront also indexes English (UK) metadata, which gives you a second
    100-character keyword field (`climate,sustainability,carbon,footprint,eco,green,habit,…`). Austria and Switzerland use the same German listing.
24. 🟠 **Screenshots:** the first 3 decide the download. Use short benefit captions ("Sammle Klimapunkte für jede Aktion",
    "Tritt gegen Freunde & Familie an", "Pflanze echte Bäume"). Caption text in screenshots is now also used for ranking.
    Add an app preview video (15–30 s).
25. 🟠 **Ratings:** call `SKStoreReviewController.requestReview` after a positive moment (level-up, streak milestone) through the
    native shell. Do not use it at first launch. Reply to every review.
26. 🟢 **In-App Events** in App Store Connect for real dates (Earth Hour, Earth Day, Klimastreik, your own challenges). They show
    up in search and on the product page.
27. 🟢 **Custom Product Pages**, e.g. one for schools and one for companies, linked from `/companies-schools` and campaigns.
    Test icons and screenshots with **Product Page Optimization**.
28. 🟢 Category: Lifestyle as primary. Consider **Education** as secondary (less competition, fits schools).
29. 🟢 Release regularly with a meaningful "What's new" text. Recent updates help ranking.

## D. Google Play: Play Console configuration (please compare with your listing)

30. 🟠 **Title (30 chars)** with a keyword, as in 20. **Short description (80 chars)** with the main keywords, e.g.
    `Klimaschutz als Spiel: CO₂ sparen, Klimapunkte sammeln, Bäume pflanzen`.
31. 🟠 **Long description (4000 chars):** Google indexes it. Use the important terms (Klimaschutz, Nachhaltigkeit,
    CO₂-Fußabdruck, Umwelt, Challenge, Familie, Schule) naturally 3–5 times each. Use bullet lists, without keyword stuffing.
32. 🟠 **A real English translation** (en-US and en-GB), not the German text. If possible also fr, nl, es and more later (the web app
    already has an i18n setup).
33. 🟠 **Feature graphic (1024×500) and a promo video.** Screenshots as in 24. Also add tablet screenshots (better
    placement on tablets/Chromebooks).
34. 🟠 **In-app review**: Play In-App Review API through the TWA/native shell, with the same trigger moments as 25.
35. 🟢 **Custom store listings** for schools/companies or by country. **Store listing experiments** (A/B test icon,
    screenshots, short description).
36. 🟢 **Promotional content (LiveOps)** for events and challenges, the Play counterpart to 26.
37. 🟢 Choose **tags** (up to 5) in the Play Console: Sustainability, Habit tracker, etc.
38. 🟢 Check that the Play listing links to `https://climate-quest.de` and the data safety section is complete.
    A website verified in Search Console strengthens the app–website link.

## E. Visibility in AI assistants (ChatGPT, Claude, Perplexity, Gemini, Google AI Overviews)

39. 🟠 **Add `/llms.txt`** (outside the language redirect, see 2): what ClimateQuest is, features, target groups, free, store links,
    links to the most important articles and facts pages, in German and English.
40. 🟠 **A public "Über ClimateQuest" / FAQ page** with clear, quotable answers: "Was ist ClimateQuest?", "Ist die App kostenlos?",
    "Wie werden Klimapunkte berechnet?", "Gibt es ClimateQuest für Schulen?", "Datenschutz?". Use `FAQPage` schema. AI
    assistants quote short, factual answers like these.
41. 🟠 **Third-party mentions** count most for AI answers: get into lists of "beste Nachhaltigkeits-Apps 2027" (Utopia, Smarticular,
    t3n, Chip, NachhaltigLeben), Reddit (r/nachhaltigkeit, r/Klimawandel), Product Hunt, AlternativeTo, education portals and school
    networks, local press, climate-protection managers in municipalities. Consider a Wikidata entry.
42. 🟢 Allow AI crawlers explicitly in robots.txt (GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Google-Extended, Applebot-Extended).
    The current `Allow: /` covers them, but only once robots.txt answers without a redirect.
43. 🟢 Clearly visible text content (not only JS/Lottie) on the home page and the facts page, so that both AI crawlers without JavaScript and
    search engines can read it. Name the sources (e.g. Umweltbundesamt) on facts pages; this builds trust.

## F. Off-page and growth

44. 🟠 Register **Google Search Console and Bing Webmaster Tools**, submit the sitemap (after fixing 1), watch the coverage
    reports. Bing also feeds ChatGPT search and Copilot.
45. 🟠 **Referral loop:** an invite link with deep link (works only after fixing 2/3), a reward in Klimapunkte for both sides.
    The share function already exists.
46. 🟢 If ClimateQuest is non-profit: apply for **Google Ad Grants** (up to $10k/month in search ads), and Apple Search Ads Basic and
    Google App Campaigns with a small budget for keyword data.
47. 🟢 Backlinks: guest articles and cooperations (schools, universities, AK Nachhaltigkeit, environmental groups), press release for each major feature.
48. 🟢 Add a social media profile and link it through `sameAs` (see 10).

## G. Content for search traffic

49. 🟠 **Landing pages for search intent**, publicly indexed and in both languages, each linking to the app:
    "CO₂ im Alltag sparen – 50 Tipps", "Klimaschutz in der Schule – Projektideen", "Nachhaltigkeits-Challenge für Familien",
    "CO₂-Fußabdruck berechnen", "Klimaschutz im Unternehmen motivieren". The existing articles are the basis; give them
    speaking URLs (`/artikel/co2-sparen-tipps/` instead of `/artikel/artikel_detail/5`) with 301 redirects from the old ones.
50. 🟢 Seasonal content (Earth Hour, Black Friday / Buy Nothing Day, a climate-friendly Christmas) at the right time, combined with
    In-App Events (26/36).

---
### Suggested order
1 → 2 → 3 → 4 → 44 (submit) → 5–11 → 20–25 / 30–34 → 39–41 → everything else.
