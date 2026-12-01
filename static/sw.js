/* The service worker of Mia.
 *
 * It only remembers Mia's own files - the 3D models, the icon font,
 * three.js.  Everything else (the app itself, the websocket of the
 * live call) goes straight through to the network, so the worker can
 * never break the app.
 */

var CACHE = "mia-v1";

self.addEventListener("install", function (e) {
    self.skipWaiting();
});

self.addEventListener("activate", function (e) {
    e.waitUntil(
        caches.keys().then(function (keys) {
            return Promise.all(keys.map(function (k) {
                return k === CACHE ? null : caches.delete(k);
            }));
        })
    );
    self.clients.claim();
});

self.addEventListener("fetch", function (e) {
    var req = e.request;
    if (req.method !== "GET") { return; }
    var url;
    try { url = new URL(req.url); } catch (err) { return; }
    if (url.origin !== self.location.origin) { return; }
    // Only the files of Mia.  The app itself must never be cached -
    // Streamlit rebuilds it on every change.
    if (url.pathname.indexOf("/_mia/") !== 0
        && url.pathname.indexOf("/static/") !== 0) {
        return;
    }
    e.respondWith(
        caches.open(CACHE).then(function (cache) {
            return cache.match(req).then(function (hit) {
                // The old file is served right away, and the new one is
                // fetched in the background - otherwise Mia would use
                // the three.js of last week for ever.
                var fresh = fetch(req).then(function (res) {
                    if (res && res.status === 200 && res.type === "basic") {
                        cache.put(req, res.clone());
                    }
                    return res;
                }).catch(function () {
                    return hit;
                });
                return hit || fresh;
            });
        })
    );
});
