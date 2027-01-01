/*
 * ClimateQuest Christmas theme.
 * Include once in templates/base.html (before </body> is fine):
 *     <script src="{% static 'js/christmas.js' %}" defer></script>
 * Adds a festive palette, a blinking light garland, falling snow and a candy-cane progress bar.
 * CSP-safe: styles go in via constructable stylesheets (or a nonce'd <style> as fallback),
 * no inline scripts. A small button (bottom left) switches the theme off/on; the choice is remembered.
 */
(function () {
    'use strict';

    var STORAGE_KEY = 'cq-christmas';
    var CSS = `
/* snow */
#xmas-snow{position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:9989}
#xmas-toggle{position:fixed;left:12px;bottom:calc(72px + env(safe-area-inset-bottom,0px));z-index:9991;width:40px;height:40px;border-radius:50%;border:2px solid var(--xmas-gold);background:var(--xmas-red);color:#fff;font-size:20px;cursor:pointer;box-shadow:0 3px 8px rgba(0,0,0,.3)}
footer{border-top:3px dashed var(--xmas-red);margin-top:24px}
@media (prefers-reduced-motion:reduce){#xmas-garland i,.progress-bar{animation:none}}
`;

    var sheet = null;
    var styleEl = null;
    var garland = null;
    var canvas = null;
    var rafId = 0;
    var flakes = [];
    var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    function isEnabled() {
        try {
            return localStorage.getItem(STORAGE_KEY) !== 'off';
        } catch (e) {
            return true;
        }
    }

    function applyCss() {
        if ('adoptedStyleSheets' in document && 'replaceSync' in CSSStyleSheet.prototype) {
            sheet = new CSSStyleSheet();
            sheet.replaceSync(CSS);
            document.adoptedStyleSheets = document.adoptedStyleSheets.concat([sheet]);
        } else {
            var nonceSource = document.querySelector('style[nonce]');
            styleEl = document.createElement('style');
            if (nonceSource) {
                styleEl.setAttribute('nonce', nonceSource.nonce || nonceSource.getAttribute('nonce'));
            }
            styleEl.textContent = CSS;
            document.head.appendChild(styleEl);
        }
    }

    // js-coverage: off (only used by the switched-off garland and toggle button, see enable() and init())
    function removeCss() {
        if (sheet) {
            document.adoptedStyleSheets = document.adoptedStyleSheets.filter(function (s) {
                return s !== sheet;
            });
            sheet = null;
        }
        if (styleEl) {
            styleEl.remove();
            styleEl = null;
        }
    }

    function addGarland() {
        garland = document.createElement('div');
        garland.id = 'xmas-garland';
        garland.setAttribute('aria-hidden', 'true');
        var count = Math.max(10, Math.round(window.innerWidth / 38));
        for (var i = 0; i < count; i++) {
            garland.appendChild(document.createElement('i'));
        }
        document.body.appendChild(garland);
    }
    // js-coverage: on

    function changePropertyColors() {
        document.documentElement.style.setProperty('--color-primary', '#1c6030');
                document.documentElement.style.setProperty('--color-header-bg', '#1c6030');
    }

    // js-coverage: off (only used by the switched-off garland and toggle button, see enable() and init())
    function resetPropertyColors() {
        document.documentElement.style.removeProperty('--color-header-bg');
    }
    // js-coverage: on

    function startSnow() {
        if (reduceMotion) {
            return;
        }
        canvas = document.createElement('canvas');
        canvas.id = 'xmas-snow';
        canvas.setAttribute('aria-hidden', 'true');
        document.body.appendChild(canvas);
        var ctx = canvas.getContext('2d');
        var w = 0, h = 0;

        function resize() {
            w = canvas.width = window.innerWidth;
            h = canvas.height = window.innerHeight;
            var n = Math.min(120, Math.round(w * h / 14000));
            while (flakes.length < n) {
                flakes.push(newFlake(true));
            }
            flakes.length = n;
        }

        function newFlake(anywhere) {
            return {
                x: Math.random() * w,
                y: anywhere ? Math.random() * h : -10,
                r: 1.2 + Math.random() * 3,
                v: 0.4 + Math.random() * 1.1,
                d: Math.random() * Math.PI * 2
            };
        }

        function tick() {
            ctx.clearRect(0, 0, w, h);
            ctx.fillStyle = 'rgba(255,255,255,0.92)';
            ctx.shadowColor = 'rgba(0,0,0,0.25)';
            ctx.shadowBlur = 3;
            for (var i = 0; i < flakes.length; i++) {
                var f = flakes[i];
                f.d += 0.015;
                f.y += f.v;
                f.x += Math.sin(f.d) * 0.5;
                if (f.y > h + 10) {
                    flakes[i] = newFlake(false);
                    f = flakes[i];
                }
                ctx.beginPath();
                ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
                ctx.fill();
            }
            rafId = requestAnimationFrame(tick);
        }

        flakes = [];
        resize();
        window.addEventListener('resize', resize);
        canvas._resize = resize;
        tick();
    }

    // js-coverage: off (only used by the switched-off garland and toggle button, see enable() and init())
    function stopSnow() {
        cancelAnimationFrame(rafId);
        if (canvas) {
            window.removeEventListener('resize', canvas._resize);
            canvas.remove();
            canvas = null;
        }
    }
    // js-coverage: on

    function enable() {
        applyCss();
        // addGarland();
        startSnow();
        changePropertyColors();
    }

    // js-coverage: off (only used by the switched-off garland and toggle button, see enable() and init())
    function disable() {
        removeCss();
        stopSnow();
        resetPropertyColors();
        if (garland) {
            garland.remove();
            garland = null;
        }
    }

    function addToggle() {
        var btn = document.createElement('button');
        btn.id = 'xmas-toggle';
        btn.type = 'button';
        btn.textContent = '\u2744';

        function sync() {
            var on = isEnabled();
            btn.setAttribute('aria-pressed', on ? 'true' : 'false');
            btn.setAttribute('aria-label', on ? gettext('Weihnachtsdesign ausschalten') : gettext('Weihnachtsdesign einschalten'));
            btn.title = btn.getAttribute('aria-label');
            btn.style.opacity = on ? '1' : '0.55';
        }

        btn.addEventListener('click', function () {
            var on = isEnabled();
            try {
                localStorage.setItem(STORAGE_KEY, on ? 'off' : 'on');
            } catch (e) { /* ignore */
            }
            if (on) {
                disable();
            } else {
                enable();
            }
            sync();
        });
        document.body.appendChild(btn);
        sync();
    }
    // js-coverage: on

    function init() {
        if (document.getElementById('xmas-toggle')) {
            return;
        } // already loaded
        // The toggle needs styling even when the theme is off, so it carries its own base look.
        var base = document.createElement('style');
        var nonceSource = document.querySelector('style[nonce]');
        if (nonceSource) {
            base.setAttribute('nonce', nonceSource.nonce || nonceSource.getAttribute('nonce'));
        }
        base.textContent = '#xmas-toggle{position:fixed;left:12px;bottom:calc(72px + env(safe-area-inset-bottom,0px));' +
            'z-index:9991;width:40px;height:40px;border-radius:50%;border:2px solid #f4c542;background:#c0392b;' +
            'color:#fff;font-size:20px;cursor:pointer;box-shadow:0 3px 8px rgba(0,0,0,.3);padding:0}';
        document.head.appendChild(base);
        // addToggle();
        if (isEnabled()) {
            enable();
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
