# ClimateQuest – ASO / SEO / AI visibility: what you have to do yourself

Updated 21.12.2026. All code findings from the audit are fixed on branch `claude/amazing-wright-8nnhv4`.
This list holds only what can't be done in this repository: store consoles, native app projects, external
services, writing content, and decisions.

The store listings themselves could not be read (this session's network blocks the stores), so sections C and D
are checklists. Compare each item with your current listing.

Priority: 🔴 do first · 🟠 large effect · 🟢 worthwhile

---

## A. Right after deploying

1. 🔴 **Check the fixed-address files.** Each must answer `200` with no `Location` header:
   `https://climate-quest.de/robots.txt`, `/sitemap.xml`, `/llms.txt`, `/.well-known/assetlinks.json`,
   `/.well-known/apple-app-site-association`. If one still redirects, a reverse proxy (nginx etc.) in front of
   Django is changing it.
2. 🔴 **Check the Sites framework domain:** Django admin → Sites must say `climate-quest.de`, otherwise the sitemap
   lists wrong addresses.
3. 🔴 **iOS universal links:** in Xcode, check that the bundle ID matches `B7BTC4NDP8.de.climate-quest` (in
   `templates/aasa.json`) and that *Associated Domains* contains `applinks:climate-quest.de`. Apple loads the file
   through its CDN, so changes can take a day or more to arrive.
4. 🔴 **Android app links:** after deploying, check in the Play Console (Deep links) that `climate-quest.de` is verified.
   Then check that the app no longer shows the browser address bar.
5. 🟠 **Web push:** subscriptions were never saved before the fix. Check that new ones now appear in Django admin
   (Webpush → Push informations).

## B. Search engines and AI assistants

6. 🔴 **Google Search Console** and **Bing Webmaster Tools** (Bing also feeds ChatGPT search and Copilot): verify
   the domain, submit `https://climate-quest.de/sitemap.xml`, check the indexing report after 1–2 weeks. Ask Google to
   re-crawl the home page with "URL inspection".
7. 🟠 **Write a public FAQ page** with short, factual answers: "Was ist ClimateQuest?", "Ist die App kostenlos?",
   "Wie werden Klimapunkte berechnet?", "Gibt es ClimateQuest für Schulen?", "Was passiert mit meinen Daten?".
   AI assistants quote answers like these. Once the text exists, the page and its `FAQPage` structured data are
   quick to build.
8. 🟠 **Get mentioned elsewhere.** This counts most for AI answers and also brings backlinks: lists like "beste
   Nachhaltigkeits-Apps" (Utopia, Smarticular, t3n, Chip, NachhaltigLeben), Reddit (r/nachhaltigkeit,
   r/Klimawandel), Product Hunt, AlternativeTo, education portals and school networks, local press, climate managers
   of municipalities. Consider a Wikidata entry.
9. 🟢 **Social media profiles:** once they exist, send me the links. They belong in the `sameAs` list of the structured
   data (`templates/seo/app_structured_data.html`).
10. 🟢 **Review `llms.txt`** (`templates/llms.txt`): it only contains facts from the site's own texts. Add anything that
    is missing or more precise (founding year, team, sources of the CO₂ values).
11. 🟢 **Name sources** on facts pages and in articles (e.g. Umweltbundesamt, IPCC). This builds trust with search
    engines and AI assistants.

## C. App Store (App Store Connect)

12. 🟠 **App name (30 characters) with a keyword**, e.g. `ClimateQuest: Klimaschutz-App`.
13. 🟠 **Subtitle (30 characters):** a benefit with keywords that are not in the name, e.g. `CO₂ sparen & nachhaltig leben`.
14. 🟠 **Keyword field (100 characters):** commas, no spaces, no words from the name or subtitle, singular forms, no "app".
    Example: `nachhaltigkeit,umwelt,klima,co2-rechner,fußabdruck,challenge,gewohnheit,grün,vegan,bäume,streak,schule`
15. 🟠 **Add an English (UK) localization.** The German storefront also searches English (UK) metadata, so you get a
    second keyword field (`climate,sustainability,carbon,footprint,eco,green,habit,…`). Austria and Switzerland use
    the same German listing.
16. 🟠 **Screenshots:** the first three decide most downloads. Give each a short benefit caption ("Sammle Klimapunkte
    für jede Aktion", "Tritt gegen Freunde & Familie an", "Pflanze Bäume"). Add an app preview video (15–30 s).
17. 🟠 **Ratings:** the website already asks the iOS app for a review (`request-review` message). Check in the iOS project
    that the handler calls `SKStoreReviewController.requestReview` / `AppStore.requestReview`, and reply to every review.
18. 🟢 **In-App Events** for real dates (Earth Hour, Earth Day, climate strikes, your own challenges). They appear in
    search and on the product page.
19. 🟢 **Custom Product Pages**, e.g. one for schools and one for companies, linked from `/companies-schools` and campaigns.
    Test icon and screenshots with **Product Page Optimization**.
20. 🟢 **Categories:** Lifestyle as primary; consider **Education** as secondary (less competition, fits schools).
21. 🟢 Release updates regularly with a real "What's new" text.
22. 🟢 **Check the mobile-apps page inside the iOS app.** `/pages/mobile-apps/` links to Google Play. If that page can
    be opened inside the iOS app, Apple may object (rule 2.3.10). The new store badges are already hidden inside the apps.

## D. Google Play (Play Console)

23. 🟠 **Title (30 characters)** with a keyword, as in 12. **Short description (80 characters)** with the main keywords,
    e.g. `Klimaschutz als Spiel: CO₂ sparen, Klimapunkte sammeln, Bäume pflanzen`.
24. 🟠 **Long description (4000 characters):** Google indexes it. Use the important terms (Klimaschutz,
    Nachhaltigkeit, CO₂-Fußabdruck, Umwelt, Challenge, Familie, Schule) naturally 3–5 times each, with bullet lists
    and no keyword stuffing.
25. 🟠 **A real English translation** (en-US and en-GB), not the German text.
26. 🟠 **Feature graphic (1024×500), promo video, screenshots** with captions as in 16, plus tablet screenshots.
27. 🟠 **In-app review on Android:** the website can only ask the iOS app. Add the Play In-App Review API to the Android
    app (TWA/native shell). Trigger it at the same moments as on iOS, and reply to reviews.
28. 🟢 **Custom store listings** (schools, companies, countries) and **store listing experiments** (A/B tests for icon,
    screenshots, short description).
29. 🟢 **Promotional content (LiveOps)** for events and challenges, the Play counterpart to 18.
30. 🟢 **Tags** (up to 5), e.g. Sustainability, Habit tracker.
31. 🟢 Link the listing to `https://climate-quest.de`, keep the data safety section complete, and verify the website in
    the Play Console.
32. 🟢 **Maskable icon:** design a 512×512 icon with the logo inside the central safe area (about 80 %). I can then add it
    to the web manifest as `"purpose": "maskable"`. The current icons would be cropped.

## E. Growth and content

33. 🟠 **Landing pages and articles for search queries** (public, German and English, each linking to the app):
    "CO₂ im Alltag sparen – Tipps", "Klimaschutz in der Schule – Projektideen", "Nachhaltigkeits-Challenge für
    Familien", "CO₂-Fußabdruck berechnen", "Klimaschutz im Unternehmen".
34. 🟢 **Seasonal content** (Earth Hour, Buy Nothing Day, a climate-friendly Christmas) at the right time, combined with
    In-App Events (18, 29).
35. 🟢 If ClimateQuest is non-profit: **Google Ad Grants** (up to $10k/month in search ads). Otherwise, small budgets for
    Apple Search Ads and Google App Campaigns also give you keyword data.
36. 🟢 **Cooperations and press:** schools, universities, environmental groups, a press release for each larger feature.

## F. Decisions for you

37. 🟠 **Newsletter recipients:** the newsletter still only goes to the account "Paul" (testing). When it's ready, switch
    `get_newsletter_recipients()` in `newsletter/views.py` to the subscriber query in its comment. The success message
    already says "an alle Abonnent:innen".
38. 🟢 **Pinch zoom:** `user-scalable=no` was removed for accessibility. The apps can now be zoomed with two fingers.
    If that isn't wanted in the native shells, switch it off there, not on the website.
39. 🟢 **Play app instead of web install:** the manifest now prefers the Play app (`prefer_related_applications`).
    Chrome on Android offers the Play app instead of installing the web app, which counts toward Play ranking.
    Tell me if you'd rather keep the web-app install.
