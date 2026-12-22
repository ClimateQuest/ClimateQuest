// Texts come from Django's JavaScript catalog (djangojs), so every configured language works.
const cookieTexts = {
    cookieTitle: () => gettext('Wir verwenden Cookies,'),
    cookieBody: () => gettext('um die Funktionalität unserer Webseite zu gewährleisten, sie vor Spam und Missbrauch zu schützen und – wenn du zustimmst – Zeiten in deiner Zeitzone anzuzeigen.'),
    learnMore: () => gettext('Mehr erfahren'),
    ageConfirm: () => gettext('Durch das Akzeptieren der Cookies bestätigst du, dass du volljährig bist oder dass eine erziehungsberechtigte Person diese Einwilligung erteilt hat.'),
    acceptAll: () => gettext('Alle akzeptieren'),
    rejectAll: () => gettext('Alle ablehnen'),
    settings: () => gettext('Genauere Einstellungen'),
    cookieSelection: () => gettext('Cookie-Auswahl:'),
    saveSettings: () => gettext('Einstellungen speichern'),
    showExplanation: () => gettext('Erklärung anzeigen'),
    blockedText: () => (type) => interpolate(
        gettext("Dieses Element ist blockiert. Bitte '%(type)s'-Cookies erlauben, um es zu sehen. Evtl. musst du die Seite anschließend neu laden."),
        {type}, true),
    dialogLabel: () => gettext('Cookie-Einstellungen'),
    resetLabel: () => gettext('Cookie-Einstellungen anzeigen'),
};

const cookieCategoryTexts = {
    essential: {
        label: () => gettext('Essenzielle Cookies'),
        explanation: () => gettext('Unverzichtbar für den Betrieb der Website. Dazu gehört die Verwendung des localStorage.'),
    },
    recaptcha: {
        label: () => gettext('reCAPTCHA'),
        explanation: () => gettext('Wird zur Registrierung benötigt.'),
    },
    timezone: {
        label: () => gettext('Zeitzone'),
        explanation: () => gettext('Liest die Zeitzone deines Browsers aus und speichert sie für 180 Tage im Cookie „cq_time_zone“, damit wir dir Zeiten in deiner Ortszeit anzeigen. Ohne Einwilligung zeigen wir deutsche Zeit (Europe/Berlin).'),
    },
};

function t(key) {
    return cookieTexts[key]();
}

function tCategory(categoryKey, field) {
    return cookieCategoryTexts[categoryKey][field]();
}

const cookieCategories = {
    essential: {
        get label() {
            return tCategory('essential', 'label');
        },
        get explanation() {
            return tCategory('essential', 'explanation');
        },
        required: true
    },
    recaptcha: {
        get label() {
            return tCategory('recaptcha', 'label');
        },
        get explanation() {
            return tCategory('recaptcha', 'explanation');
        },
        required: false
    },
    timezone: {
        get label() {
            return tCategory('timezone', 'label');
        },
        get explanation() {
            return tCategory('timezone', 'explanation');
        },
        required: false
    }
};

function addCookieBanner() {
    const banner = document.createElement('div');
    banner.innerHTML = `
      <div id="cookie-overlay"></div>
      <div role="dialog" aria-label="${t('dialogLabel')}" aria-modal="true" id="cookie-banner">
        <p><strong>${t('cookieTitle')}</strong> ${t('cookieBody')} <a href="https://climate-quest.de/datenschutz/">${t('learnMore')}</a>.</p>
        <p>${t('ageConfirm')}</p>
        <div class="buttons">
          <button id="btn-accept">${t('acceptAll')}</button>
          <button id="btn-reject">${t('rejectAll')}</button>
          <button id="btn-settings">${t('settings')}</button>
        </div>
        <div id="settings-panel">
          <p><strong>${t('cookieSelection')}</strong></p>
          ${Object.entries(cookieCategories).map(([key, {label, explanation, required}]) => `
            <div class="cookie-category">
              <label>
                <input type="checkbox" id="${key}" ${required ? 'disabled checked' : ''}>
                ${label}
              </label>
              <button class="toggle-expl" data-target="${key}-expl">${t('showExplanation')}</button>
              <span class="explanation" id="${key}-expl">${explanation}</span>
            </div>
          `).join('')}
          <button id="btn-save">${t('saveSettings')}</button>
        </div>
      </div>`;
    document.body.appendChild(banner);

    document.getElementById('btn-accept').addEventListener('click', () => {
        const consent = {};
        for (const key in cookieCategories) {
            consent[key] = true;
        }
        setConsent(consent);
        window.location.reload();
    });

    document.getElementById('btn-reject').addEventListener('click', () => {
        const consent = {};
        for (const key in cookieCategories) {
            consent[key] = cookieCategories[key].required;
        }
        setConsent(consent);
        window.location.reload();
    });

    document.getElementById('btn-settings').addEventListener('click', () => {
        const panel = document.getElementById('settings-panel');
        panel.style.display = panel.style.display === 'block' ? 'none' : 'block';
    });

    document.querySelectorAll('.toggle-expl').forEach(btn => {
        btn.addEventListener('click', () => {
            const expl = document.getElementById(btn.dataset.target);
            expl.style.display = expl.style.display === 'block' ? 'none' : 'block';
        });
    });

    document.getElementById('btn-save').addEventListener('click', () => {
        const consent = {};
        for (const key in cookieCategories) {
            consent[key] = cookieCategories[key].required || document.getElementById(key).checked;
        }
        setConsent(consent);
        window.location.reload();
    });
}

// Consent is only valid for 6 months; after that the banner asks again.
const CONSENT_MAX_AGE_MS = 183 * 24 * 60 * 60 * 1000;

function setConsent(consent) {
    localStorage.setItem('cookieConsent', JSON.stringify(consent));
    if (!localStorage.getItem('cookieConsentSavedAt')) {
        localStorage.setItem('cookieConsentSavedAt', String(Date.now()));
    }
    ['cookie-banner', 'cookie-overlay'].forEach(id => document.getElementById(id)?.remove());
    document.body.classList.remove('blocked');
    handleCookieBlocks(consent);
    document.dispatchEvent(new CustomEvent('cq:consent-changed', {detail: consent}));
}

function handleCookieBlocks(consentState) {
    document.querySelectorAll('.cookie-blocked').forEach(el => {
        const type = el.dataset.requires;
        const content = el.dataset.content?.trim();

        if (consentState[type]) {
            if (content.startsWith("<script")) {
                const srcMatch = content.match(/<script\s+src=["']([^"']+)["']><\/script>/i);
                if (srcMatch) {
                    const script = document.createElement("script");
                    script.src = srcMatch[1];
                    script.async = true;
                    document.body.appendChild(script);
                    return;
                }

                const inlineMatch = content.match(/<script nonce="{{ request.csp_script_nonce }}">([\s\S]*?)<\/script>/i);
                if (inlineMatch) {
                    const script = document.createElement("script");
                    script.textContent = inlineMatch[1];
                    document.body.appendChild(script);
                    return;
                }

                console.warn("Unbekanntes Skriptformat:", content);
            } else if (content.startsWith("<link")) {
                const linkMatch = content.match(/<link\s+[^>]*href=["']([^"']+)["'][^>]*rel=["']stylesheet["'][^>]*>/i);
                if (linkMatch) {
                    const link = document.createElement("link");
                    link.href = linkMatch[1];
                    link.rel = "stylesheet";
                    document.head.appendChild(link);
                    return;
                } else {
                    console.error("Error matching link");
                }
            } else {
                el.innerHTML = content;
            }
        } else {
            const text = el.dataset.text || t('blockedText')(type);
            el.innerHTML = `<div class="cookie-forbidden-div${el.dataset.important === 'true' ? ' important' : ''}">${text}</div>`;
        }
    });
}

// A choice made before a category existed is incomplete: ask again instead of assuming anything.
function storedConsent() {
    try {
        const consent = JSON.parse(localStorage.getItem('cookieConsent'));
        const savedAt = Number(localStorage.getItem('cookieConsentSavedAt'));
        // Consent saved before the date was recorded starts its 6 months now.
        if (consent && !savedAt) {
            localStorage.setItem('cookieConsentSavedAt', String(Date.now()));
        } else if (savedAt && Date.now() - savedAt > CONSENT_MAX_AGE_MS) {
            localStorage.removeItem('cookieConsent');
            localStorage.removeItem('cookieConsentSavedAt');
            return null;
        }
        return consent && Object.keys(cookieCategories).every(key => key in consent) ? consent : null;
    } catch (e) {
        return null;
    }
}

window.addEventListener('load', () => {
    const consent = storedConsent();
    if (consent) {
        setConsent(consent);
    } else {
        addCookieBanner();
    }
});

// Lets the user change or withdraw consent at any time (cookie button, links with data-open-cookie-settings).
function openCookieSettings() {
    if (document.getElementById('cookie-banner')) {
        return;
    }
    localStorage.removeItem('cookieConsent');
    localStorage.removeItem('cookieConsentSavedAt');
    addCookieBanner();
}

document.addEventListener('click', (event) => {
    if (event.target.closest('[data-open-cookie-settings]')) {
        event.preventDefault();
        openCookieSettings();
    }
});

function addResetBtn() {
    const resetBtnDiv = document.createElement('div');
    resetBtnDiv.id = 'cookie-reset-div';
    resetBtnDiv.role = "complementary";
    resetBtnDiv.ariaLabel = t('resetLabel');
    resetBtnDiv.innerHTML = '<button id="cookie-reset" class="emoji">&#x1F36A;</button>';
    const resetBtn = resetBtnDiv.querySelector('#cookie-reset');
    resetBtn.addEventListener('click', openCookieSettings);
    document.body.appendChild(resetBtnDiv);
}

function getCookiePreferences() {
    return storedConsent() || {};
}

document.addEventListener('DOMContentLoaded', () => {
    addResetBtn();
});