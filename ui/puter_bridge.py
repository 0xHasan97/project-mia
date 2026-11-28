"""The bridge between Python and the Puter SDK.

The Puter SDK only exists in the browser.  The small client below is
part of every page of Mia: it asks Mia for work, does it with the SDK
and sends the answer back.  That way any page can use Puter - the chat
can read an answer aloud through the voice of Puter, for example.

The work itself lives in ``assets/puter_ops.js`` - the page with the
tools (see :mod:`ui.puter_mode`) uses the same file, so the two never
drift apart.
"""

from __future__ import annotations

BRIDGE_JS = """
<script>
(function () {
  if (window.__miaPuterBridgeOn) return;
  window.__miaPuterBridgeOn = true;

  var POLL = "/_puter/poll";
  var RESULT = "/_puter/result";
  // The address has to be absolute: a module that is loaded from a
  // blob resolves a path against the blob, where nothing is.
  var OPS = (function () {
    try {
      return new URL("/_mia/assets/puter_ops.js", location.href).href;
    } catch (e) {
      return "/_mia/assets/puter_ops.js";
    }
  })();
  var ops = null;
  var stopped = false;

  function opsModule() {
    if (!ops) ops = import(OPS);
    return ops;
  }

  function post(id, ok, data) {
    try {
      return fetch(RESULT, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: id, ok: ok, data: data })
      });
    } catch (e) {
      return Promise.resolve();
    }
  }

  async function doJob(job) {
    try {
      const m = await opsModule();
      const data = await m.call(job.op, job.args || {});
      await post(job.id, true, data);
    } catch (e) {
      await post(job.id, false, m_error(e));
    }
  }

  function m_error(e) {
    try {
      const m = opsModule();
      return String((e && e.message) || e);
    } catch (_) {
      return String((e && e.message) || e);
    }
  }

  async function tick() {
    if (stopped) return;
    try {
      // A tab in the background does not work - it would only keep
      // the laptop awake.
      if (document.visibilityState !== "hidden") {
        const r = await fetch(POLL, { cache: "no-store" });
        if (r.status === 200) {
          const job = await r.json();
          if (job && job.id) {
            await doJob(job);
          }
        }
      }
    } catch (e) {
      /* the server is not there - try again later */
    }
    if (!stopped) setTimeout(tick, 1500);
  }

  // The page with the tools has its own client - two clients would
  // take the work from each other.
  window.__miaPuterBridge = {
    stop: function () { stopped = true; },
    call: function (op, args) { return opsModule().then(m => m.call(op, args)); },
    ready: function () { return opsModule().then(m => m.isReady()); }
  };

  setTimeout(tick, 2500);
})();
</script>
"""


def inject(html) -> None:
    """Put the bridge on the page."""
    if html is None:
        return
    try:
        html(BRIDGE_JS, unsafe_allow_javascript=True)
    except Exception:
        pass
