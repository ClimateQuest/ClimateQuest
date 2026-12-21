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

    // Tell the server the browser's time zone, so times can be shown in it (see UserTimeZoneMiddleware).
    function rememberBrowserTimeZone() {
        const browserTimeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
        const cookie = 'cq_time_zone=' + encodeURIComponent(browserTimeZone);
        if (browserTimeZone && !document.cookie.split('; ').includes(cookie)) {
            document.cookie = cookie + '; path=/; max-age=31536000; SameSite=Lax' + (location.protocol === 'https:' ? '; Secure' : '');
        }
    }

    rememberBrowserTimeZone();

    window.cqLocale = Object.freeze({
        language,
        timeZone,
        isRtl: document.documentElement.dir === 'rtl',
        formatNumber,
        parseNumber,
        formatDateTime,
        formatDate,
    });
})();
