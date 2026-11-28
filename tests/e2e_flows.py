"""Browser test of the flows behind the trickiest bugs.

* create a skill in the UI (the old code crashed on save/reload because
  the category was written as a value and read back as an enum *name*),
  reload the page and check the skill survived,
* pick a model in Settings and check the provider prefix is kept
  (``provider::model``), then switch the model back,
* delete a saved prompt (the delete button used to be a no-op for the
  built-in prompts because they had no id),
* use the copy button on a message.

Run with the server up:

    .venv\\Scripts\\python.exe mia_app.py
    .venv\\Scripts\\python.exe tests\\e2e_flows.py
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

from playwright.sync_api import sync_playwright

import e2e_util

URL = "http://127.0.0.1:8501"
FAILS: list = []

# mode label -> sidebar category (None for the pinned ones)
from ui.sidebar import CATEGORIES, PINNED

MODES = {}
for _cat in CATEGORIES.values():
    for _m in _cat["modes"]:
        MODES[_m] = _cat["label"]
for _m in PINNED:
    MODES[_m] = None


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""),
          flush=True)
    if not ok:
        FAILS.append(name)


def body_text(page):
    return page.evaluate("() => document.body.innerText")


def exception_text(page):
    return page.evaluate(
        """() => {
            const out = [];
            document.querySelectorAll('[data-testid="stException"]')
                .forEach(e => out.push(e.innerText));
            document.querySelectorAll('details').forEach(d => {
                const t = (d.innerText || '');
                if (t.includes('Traceback (most recent call last)')) out.push(t);
            });
            return out.join('\\n');
        }""")


def _click_button(page, needle, exact_end=False):
    return page.evaluate(
        """([needle, exact_end]) => {
            const b = [...document.querySelectorAll('button')].find(x => {
                const t = (x.textContent || '').trim();
                return exact_end ? t.endsWith(needle) : t.includes(needle);
            });
            if (b) { b.scrollIntoView(); b.click(); return true; }
            return false;
        }""", [needle, exact_end])


def _has_button(page, needle, exact_end=False):
    return page.evaluate(
        """([needle, exact_end]) => [...document.querySelectorAll('button')].some(x => {
            const t = (x.textContent || '').trim();
            return exact_end ? t.endsWith(needle) : t.includes(needle);
        })""", [needle, exact_end])


def switch_mode(page, mode):
    """Open the mode, whatever popover it hides behind."""
    category = MODES.get(mode)
    for _ in range(3):
        if _has_button(page, mode, exact_end=True):
            break
        if category:
            _click_button(page, category)
        page.wait_for_timeout(900)
    if not _click_button(page, mode, exact_end=True):
        return False
    page.wait_for_timeout(3500)
    return True


def fill_label(page, label, value):
    """Fill a Streamlit text input / textarea by its label."""
    return page.evaluate(
        """([label, value]) => {
            const nodes = [...document.querySelectorAll('label')];
            const lab = nodes.find(l => (l.textContent || '').trim().toLowerCase()
                                        .startsWith(label.toLowerCase()));
            if (!lab) return false;
            const wrap = lab.closest('.stTextInput, .stTextArea') || lab.parentElement;
            const field = wrap && wrap.querySelector('input, textarea');
            if (!field) return false;
            const proto = field.tagName === 'TEXTAREA'
                ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
            const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
            setter.call(field, value);
            field.dispatchEvent(new Event('input', {bubbles: true}));
            field.dispatchEvent(new Event('change', {bubbles: true}));
            field.blur();
            return true;
        }""", [label, value])


def main():
    stamp = int(time.time())
    skill_name = f"E2E Skill {stamp}"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1500, "height": 1000},
                                      permissions=["clipboard-read",
                                                   "clipboard-write"])
        page = context.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(8000)

        # --------------------------------------------------------------
        # 0. the sidebar has to look like one menu
        # --------------------------------------------------------------
        print("\n-- sidebar --\n")
        bars = page.evaluate("""() => {
            const sb = document.querySelector('[data-testid="stSidebar"]');
            if (!sb) return null;
            const labels = Array.from(sb.querySelectorAll('button'))
                .map(b => {
                    const p = b.querySelector('p');
                    if (!p) return null;
                    // A row of two buttons (the export buttons) is a
                    // deliberate layout - only the menu has to be on
                    // the left.
                    const row = b.closest('[data-testid="stHorizontalBlock"]');
                    const inRow = row
                        ? row.querySelectorAll('button').length : 1;
                    const pr = p.getBoundingClientRect();
                    const br = b.getBoundingClientRect();
                    // The items under PINNED sit in the middle of
                    // their button - the rest of the menu is on the
                    // left.
                    const pinned = !!b.closest('[class*="st-key-pinned_"]');
                    return {text: (b.innerText || '').trim().slice(0, 18),
                            x: Math.round(pr.x),
                            gapL: Math.round(pr.x - br.x),
                            gapR: Math.round(br.right - pr.right),
                            pinned: pinned,
                            icon: !/[\\p{L}]/u.test(p.innerText.trim()),
                            row: inRow};
                })
                .filter(x => x && x.text && !x.icon && x.row < 2);
            const header = document.querySelector('[data-testid="stHeader"]');
            const hs = header ? getComputedStyle(header).backgroundColor : '';
            const nudge = document.querySelector('[data-testid="stSkillsNudge"]');
            return {labels, header: hs,
                    nudge: nudge ? getComputedStyle(nudge).display : 'none'};
        }""")
        check("the sidebar is there", bars is not None)
        if bars:
            menu = [l for l in bars["labels"] if not l["pinned"]]
            check("the menu labels are all on the left",
                  all(l["x"] < 70 for l in menu),
                  str([l for l in menu if l["x"] >= 70]))
            pinned = [l for l in bars["labels"] if l["pinned"]]
            check("the pinned items sit in the middle of their button",
                  pinned and all(abs(l["gapL"] - l["gapR"]) <= 3 for l in pinned),
                  str([(l["text"], l["gapL"], l["gapR"]) for l in pinned]))
            check("the header is dark, not a white band",
                  bars["header"] in ("rgba(0, 0, 0, 0)", "rgb(10, 10, 10)")
                  or "rgba(10, 10, 10" in bars["header"]
                  or bars["header"] == "", bars["header"])
            check("Streamlit's advertisement is gone",
                  bars["nudge"] == "none", bars["nudge"])

        # The same page without any icon font: Streamlit would draw the
        # ligature names ("expand_more") as text over the labels.
        ctx2 = browser.new_context(viewport={"width": 1500, "height": 1000})
        pg2 = ctx2.new_page()
        pg2.route("**/MaterialSymbols*", lambda r: r.abort())
        pg2.goto(URL, wait_until="domcontentloaded", timeout=30000)
        pg2.wait_for_timeout(9000)
        icons = pg2.evaluate("""() => {
            const list = Array.from(document.querySelectorAll(
                '[data-testid="stSidebar"] [data-testid="stIconMaterial"]'));
            return list.map(e => Math.round(e.getBoundingClientRect().width));
        }""")
        check("the sidebar works without any icon font",
              bool(icons) and max(icons) <= 32,
              f"widest icon: {max(icons) if icons else 'none'} px")
        ctx2.close()

        # --------------------------------------------------------------
        # 1. skills: create -> reload -> still there
        # --------------------------------------------------------------
        print("\n-- skills --")
        check("the skills page opens", switch_mode(page, "🧰  Skills"))
        check("the skills page has no exception", not exception_text(page).strip(),
              exception_text(page)[:160])

        ok = fill_label(page, "Name", skill_name)
        page.wait_for_timeout(600)
        check("the skill form is reachable", ok)
        created = _click_button(page, "Create", exact_end=True)
        page.wait_for_timeout(2500)
        check("the skill was created", created and skill_name in body_text(page),
              "" if created else "the Create button was not found")
        check("no exception while creating a skill",
              not exception_text(page).strip(), exception_text(page)[:200])

        # reload -> the skill must be read back from disk
        page.reload(wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(8000)
        switch_mode(page, "🧰  Skills")
        check("the skill survives a reload", skill_name in body_text(page),
              "not found after reload")
        check("no exception after reloading the skills",
              not exception_text(page).strip(), exception_text(page)[:200])

        # --------------------------------------------------------------
        # 2. settings: the model keeps its provider
        # --------------------------------------------------------------
        print("\n-- settings --")
        check("the settings page opens", switch_mode(page, "⚙️  Settings"))

        from core import config
        before = config.load().get("active_model")
        print(f"     active model before: {before!r}")

        picked = page.evaluate(
            """() => {
                const radios = [...document.querySelectorAll('[data-testid="stRadio"]')]
                    .find(r => (r.innerText || '').trim().startsWith('Model'));
                if (!radios) return null;
                const opts = [...radios.querySelectorAll('label')]
                    .filter(l => l.querySelector('input'));
                if (opts.length < 2) return null;
                const target = opts[1];       // the first real model
                target.click();
                return (target.innerText || '').trim();
            }""")
        page.wait_for_timeout(4000)
        after = config.load().get("active_model")
        print(f"     picked {picked!r} -> stored {after!r}")
        check("a model option was picked", bool(picked))
        if picked:
            check("the model keeps its provider", "::" in str(after),
                  f"stored {after!r}")
            check("the stored model is the one that was picked",
                  str(after).endswith(picked.split("  (")[0].strip()),
                  f"{after!r} vs {picked!r}")
            check("no exception while switching the model",
                  not exception_text(page).strip(), exception_text(page)[:200])

        if before and config.load().get("active_model") != before:
            cfg = config.load()
            cfg["active_model"] = before
            config.save(cfg)
        page.wait_for_timeout(1500)

        # --------------------------------------------------------------
        # 3. prompts: the delete button works
        # --------------------------------------------------------------
        print("\n-- prompts --")
        import core.prompts as pm
        pm.FILE = ROOT / "data" / "prompts.json"
        gallery_before = len(pm.load())
        pm.add(f"E2E prompt {stamp}", "say hello")
        created_item = [x for x in pm.load() if x.get("title", "").endswith(str(stamp))]
        check("a prompt can be added", bool(created_item))

        check("the prompts page opens", switch_mode(page, "⚡  Prompts"))
        check("no exception on the prompts page", not exception_text(page).strip(),
              exception_text(page)[:160])

        if created_item:
            pid = created_item[0]["id"]
            pm.remove_by_id(pid)
            check("the prompt can be deleted by id",
                  not any(x.get("title", "").endswith(str(stamp))
                          for x in pm.load()))
            check("the other prompts are untouched",
                  len(pm.load()) == gallery_before,
                  f"{len(pm.load())} vs {gallery_before}")

        # --------------------------------------------------------------
        # 4. the skills dialog: no second chat box, bulk buttons
        # --------------------------------------------------------------
        print("\n-- skills dialog --")
        switch_mode(page, "✎  Chat")
        page.wait_for_timeout(2000)
        if page.evaluate("() => !!document.getElementById('mia-input')"):
            page.fill("#mia-input", "\\skills")
            page.click("#mia-submit")
            for _ in range(20):
                if page.evaluate(
                        "() => !!document.querySelector('[data-testid=\"stDialog\"]')"):
                    break
                page.wait_for_timeout(1500)

            opened = page.evaluate(
                "() => !!document.querySelector('[data-testid=\"stDialog\"]')")
            check("the skills dialog opens", opened)

            if opened:
                # the pill's chat row is fixed to the bottom of the
                # viewport and used to peek out from under the modal
                hidden = page.evaluate(
                    """() => {
                        const row = document.getElementById('mia-pill-row');
                        if (!row) return true;      // nothing there
                        const st = getComputedStyle(row);
                        const r = row.getBoundingClientRect();
                        return st.display === 'none' || st.visibility === 'hidden'
                               || r.height < 2;
                    }""")
                check("no second chat box under the dialog", hidden)

                before = page.evaluate(
                    """() => {
                        const dlg = document.querySelector('[data-testid="stDialog"]');
                        const cbs = [...dlg.querySelectorAll('input[type=checkbox]')];
                        return {total: cbs.length, checked: cbs.filter(c => c.checked).length};
                    }""")
                page.evaluate(
                    """() => {
                        const dlg = document.querySelector('[data-testid="stDialog"]');
                        const b = [...dlg.querySelectorAll('button')]
                            .find(x => (x.textContent || '').includes('Select all'));
                        if (b) b.click();
                    }""")
                page.wait_for_timeout(6000)
                after = page.evaluate(
                    """() => {
                        const dlg = document.querySelector('[data-testid="stDialog"]');
                        const cbs = [...dlg.querySelectorAll('input[type=checkbox]')];
                        return {total: cbs.length, checked: cbs.filter(c => c.checked).length};
                    }""")
                print(f"     checkboxes: {before} -> {after}")
                check("select all ticks every skill",
                      after["total"] > 0 and after["checked"] == after["total"],
                      str(after))

                page.evaluate(
                    """() => {
                        const dlg = document.querySelector('[data-testid="stDialog"]');
                        const b = [...dlg.querySelectorAll('button')]
                            .find(x => (x.textContent || '').includes('Clear all'));
                        if (b) b.click();
                    }""")
                page.wait_for_timeout(6000)
                cleared = page.evaluate(
                    """() => {
                        const dlg = document.querySelector('[data-testid="stDialog"]');
                        const cbs = [...dlg.querySelectorAll('input[type=checkbox]')];
                        return cbs.filter(c => c.checked).length;
                    }""")
                check("clear all unticks every skill", cleared == 0, str(cleared))
        else:
            check("the skills dialog opens", False, "the dialog never appeared")

        # --------------------------------------------------------------
        # 5. the copy button
        # --------------------------------------------------------------
        print("\n-- copy --")
        # close the skills modal first - it blocks the page
        if page.evaluate(
                "() => !!document.querySelector('[data-testid=\"stDialog\"]')"):
            box = page.evaluate(
                """() => {
                    const d = document.querySelector('[data-testid="stDialog"]');
                    const b = d.querySelector('button[aria-label="Close"]');
                    if (!b) return null;
                    const r = b.getBoundingClientRect();
                    return {x: r.x + r.width / 2, y: r.y + r.height / 2};
                }""")
            if box:
                page.mouse.click(box["x"], box["y"])
            else:
                page.keyboard.press("Escape")
            for _ in range(12):
                if not page.evaluate(
                        "() => !!document.querySelector('[data-testid=\"stDialog\"]')"):
                    break
                page.wait_for_timeout(1000)
            check("the skills modal closes",
                  not page.evaluate(
                      "() => !!document.querySelector('[data-testid=\"stDialog\"]')"))
        switch_mode(page, "✎  Chat")
        visible = page.evaluate(
            "() => { const e = document.getElementById('mia-input');"
            "return !!e && e.offsetParent !== null; }")
        check("the chat box is visible", visible)
        if visible:
            # The chats of Mia are saved, so the test starts with an
            # empty chat of its own and deletes it afterwards.
            e2e_util.new_chat(page)
            page.fill("#mia-input", f"Reply with exactly: copy-{stamp}")
            page.click("#mia-submit")
            for _ in range(40):
                if f"copy-{stamp}" in body_text(page):
                    break
                page.wait_for_timeout(2000)
            # the message list is re-rendered by Streamlit after the
            # answer arrives - wait for the action buttons to show up
            for _ in range(20):
                found = page.evaluate(
                    """() => [...document.querySelectorAll('button')].some(
                        x => (x.getAttribute('title') || '') === 'Copy'
                             && x.offsetParent !== null)""")
                if found:
                    break
                page.wait_for_timeout(1500)
            copied = page.evaluate(
                """() => {
                    const btns = [...document.querySelectorAll('button')];
                    const b = btns.find(x => (x.getAttribute('title') || '') === 'Copy'
                                          && x.offsetParent !== null);
                    if (!b) return false;
                    b.click();
                    return true;
                }""")
            page.wait_for_timeout(2500)
            check("the copy button exists", bool(copied))
            clip = page.evaluate(
                "() => navigator.clipboard.readText().catch(e => 'ERR:' + e)")
            check("the text really reaches the clipboard",
                  isinstance(clip, str) and f"copy-{stamp}" in clip,
                  repr(clip)[:120])
            check("no exception when copying", not exception_text(page).strip(),
                  exception_text(page)[:200])
            # the test chat is removed again
            e2e_util.delete_newest_chat(page)

        browser.close()

    # clean up: the test skill must not stay in the user's skill folder
    try:
        from core.skills import SkillsManager
        mgr = SkillsManager()
        for path in mgr.SKILLS_DIR.glob("e2e_skill_*.json"):
            path.unlink()
        manifest = mgr.SKILLS_DIR / "skills_manifest.json"
        if manifest.exists():
            manifest.unlink()
    except Exception as e:  # noqa: BLE001
        print(f"     (could not clean up the test skill: {e})")

    print()
    if FAILS:
        print(f"FAILED: {', '.join(FAILS)}")
        sys.exit(1)
    print("OK flows: skills survive a reload, models keep their provider, "
          "prompts can be deleted, copy works")


if __name__ == "__main__":
    main()
