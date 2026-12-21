/*
 * Locale-aware formatting for scripts: always uses the active language (<html lang>) and the
 * user's time zone (<meta name="cq-time-zone">), never a hard-coded locale.
 */
(function () {
    const language = document.documentElement.lang || undefined;
    const timeZoneMeta = document.querySelector('meta[name="cq-time-zone"]');
    const timeZone = (timeZoneMeta && timeZoneMeta.content) || undefined;

    function formatNumber(value, options) {
        return new Intl.NumberFormat(language, options).format(value);
    }

    /*
     * Number typed by the user in the notation of the active language (decimal separator from Django's
     * format catalog). Returns NaN for anything else, e.g. the decimal separator of another language.
     */
    function parseNumber(text) {
        const decimalSeparator = get_format('DECIMAL_SEPARATOR');
        const normalized = String(text).trim();
        const pattern = new RegExp('^\\d+(' + decimalSeparator.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\d+)?$');
        return pattern.test(normalized) ? parseFloat(normalized.replace(decimalSeparator, '.')) : NaN;
    }

    function formatDateTime(value, options) {
        return new Intl.DateTimeFormat(language, {timeZone, ...options}).format(new Date(value));
    }

    // A calendar date without time ("2025-03-01") must not move to another day by a time-zone conversion.
    function formatDate(isoDate, options = {dateStyle: 'short'}) {
        return new Intl.DateTimeFormat(language, {...options, timeZone: 'UTC'}).format(new Date(isoDate));
    }

    const TIME_ZONE_COOKIE = 'cq_time_zone';
    const TIME_ZONE_COOKIE_MAX_AGE = 180 * 24 * 60 * 60;  // 180 days, as stated in the privacy policy

    // Reading and storing the browser's time zone needs consent (§ 25 TDDDG): category "timezone" of the cookie banner.
    function hasTimeZoneConsent() {
        try {
            const consent = JSON.parse(localStorage.getItem('cookieConsent'));
            return Boolean(consent && consent.timezone === true);
        } catch (e) {
            return false;
        }
    }

    function writeTimeZoneCookie(value, maxAge) {
        const secure = location.protocol === 'https:' ? '; Secure' : '';
        document.cookie = TIME_ZONE_COOKIE + '=' + value + '; path=/; max-age=' + maxAge + '; SameSite=Lax' + secure;
    }

    function storedTimeZoneCookie() {
        const prefix = TIME_ZONE_COOKIE + '=';
        const entry = document.cookie.split('; ').find(part => part.startsWith(prefix));
        return entry === undefined ? null : entry.slice(prefix.length);
    }

    // With consent the server learns the browser's time zone (see UserTimeZoneMiddleware); without it the cookie goes.
    function syncTimeZoneCookie() {
        const stored = storedTimeZoneCookie();
        if (!hasTimeZoneConsent()) {
            if (stored !== null) {
                writeTimeZoneCookie('', 0);
            }
            return;
        }
        const browserTimeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
        const value = browserTimeZone ? encodeURIComponent(browserTimeZone) : null;
        if (value && value !== stored) {
            writeTimeZoneCookie(value, TIME_ZONE_COOKIE_MAX_AGE);
        }
    }

    syncTimeZoneCookie();
    document.addEventListener('cq:consent-changed', syncTimeZoneCookie);

    // Only called on an explicit user action (button "use my browser's time zone" in the settings).
    function browserTimeZone() {
        return Intl.DateTimeFormat().resolvedOptions().timeZone || '';
    }

    window.cqLocale = Object.freeze({
        language,
        timeZone,
        browserTimeZone,
        isRtl: document.documentElement.dir === 'rtl',
        formatNumber,
        parseNumber,
        formatDateTime,
        formatDate,
    });
})();
