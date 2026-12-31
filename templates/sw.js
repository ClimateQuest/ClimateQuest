const CACHE = "pwabuilder-page";

// The offline page in every configured language; a failed navigation gets the one of its URL language prefix.
const offlineFallbackPages = {{% for language in language_choices %}
    "{{ language.code }}": "/{{ language.code }}{% url 'offline' %}",{% endfor %}
};
const defaultOfflineFallbackPage = offlineFallbackPages["{{ LANGUAGE_CODE }}"];

function offlineFallbackPageFor(url) {
    const languageCode = new URL(url).pathname.split("/")[1];
    return offlineFallbackPages[languageCode] || defaultOfflineFallbackPage;
}

self.addEventListener("message", (event) => {
    if (event.data && event.data.type === "SKIP_WAITING") {
        self.skipWaiting();
    }
});

self.addEventListener('install', async (event) => {
    event.waitUntil(caches.open(CACHE)
        .then((cache) => cache.addAll(Object.values(offlineFallbackPages))));
});

// Native navigation preload (no Workbox runtime needed: saves several script downloads and start-up work).
self.addEventListener('activate', (event) => {
    if (self.registration.navigationPreload) {
        event.waitUntil(self.registration.navigationPreload.enable());
    }
});

self.addEventListener('fetch', (event) => {
    if (event.request.mode === 'navigate') {
        event.respondWith((async () => {
            try {
                const preloadResp = await event.preloadResponse;

                if (preloadResp) {
                    return preloadResp;
                }

                const networkResp = await fetch(event.request);
                return networkResp;
            } catch (error) {

                const cache = await caches.open(CACHE);
                const cachedResp = await cache.match(offlineFallbackPageFor(event.request.url));
                return cachedResp;
            }
        })());
    }
});

self.addEventListener('push', function (event) {
    // A push service may wake the worker without a payload.
    const data = event.data ? JSON.parse(event.data.text()) : {};
    const head = data.head || 'New Notification';
    const body = data.body || 'New notification';
    const url = data.url || '/benachrichtigungen/'

    // Keep the service worker alive until the notification is created.
    event.waitUntil(self.registration.showNotification(head, {
        body: body, data: {url: url}
    }));
});

self.addEventListener('notificationclick', function (event) {
    event.notification.close();

    const data = event.notification.data || {};
    const urlToOpen = data.url || '/'; // Fallback: Startseite

    event.waitUntil(clients.matchAll({type: 'window', includeUncontrolled: true}).then(windowClients => {
        // Prüfen, ob die Seite schon offen ist
        for (const client of windowClients) {
            if (client.url.includes(urlToOpen) && 'focus' in client) {
                return client.focus();
            }
        }

        // Sonst neue Seite öffnen
        if (clients.openWindow) {
            return clients.openWindow(urlToOpen);
        }
    }));
});