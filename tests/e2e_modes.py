"""Visit every page of Mia and make sure that none of them breaks.

Each mode is opened in the browser and the page is checked for a
Python traceback.  A mode that reads a value that is not there any
more (a deleted project, a removed provider, a model that was taken
away) shows up here.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from playwright.sync_api import sync_playwright

URL = "http://localhost:8501"

fails = []


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
    if not ok:
        fails.append(name)


MODES = [
    "✎  Chat", "🎧  Live Call", "🔬  DeepSearch",
    "📷  Camera", "🎨  Imagine", "🖼️  Image Compare", "📄  Library",
    "🖥️  Screen", "📁  Projects", "🕒  Automations", "🕵️  Reverse Engineer",
    "📐  Canvas", "⚡  Prompts", "☁️  Puter", "🧠  Memory", "🧰  Skills", "⚙️  Settings",
    "🔌  Integrations", "🧩  Plugins", "👤  Look", "📊  Insights",
]


def _buttons(page, needle, exact_end=False):
    return page.evaluate(
        """([needle, exact_end]) => [...document.querySelectorAll('button')]
            .filter(x => {
                const t = (x.textContent || '').trim();
                return exact_end ? t.endsWith(needle) : t.includes(needle);
            }).length""", [needle, exact_end])


def _click(page, needle, exact_end=False):
    return page.evaluate(
        """([needle, exact_end]) => {
            const b = [...document.querySelectorAll('button')].find(x => {
                const t = (x.textContent || '').trim();
                return exact_end ? t.endsWith(needle) : t.includes(needle);
            });
            if (b) { b.scrollIntoView(); b.click(); return true; }
            return false;
        }""", [needle, exact_end])


CATEGORY = {
    "✎  Chat": "Talk", "🎧  Live Call": "Talk", "🔬  DeepSearch": "Talk",
    "🎨  Imagine": "Create", "🖼️  Image Compare": "Create",
    "📐  Canvas": "Create", "⚡  Prompts": "Create",
    "☁️  Puter": "Create",
    "📄  Library": "Analyze", "🖥️  Screen": "Analyze",
    "📊  Insights": "Analyze",
    "📷  Camera": "Analyze", "🕵️  Reverse Engineer": "Analyze",
    "📁  Projects": "Organize", "🕒  Automations": "Organize",
    "👤  Look": "Organize",
}


def switch_mode(page, mode):
    """Open the mode, whatever popover it hides behind."""
    category = CATEGORY.get(mode)
    for _ in range(4):
        if _buttons(page, mode, exact_end=True):
            break
        if category:
            _click(page, category)
        page.wait_for_timeout(900)
    if not _click(page, mode, exact_end=True):
        return False
    page.wait_for_timeout(3500)
    return True


def exception_text(page):
    parts = []
    for sel in ('[data-testid="stException"]',
                '[data-testid="stExceptionElement"]',
                ".stException", "[data-testid='stAlertContainer']"):
        try:
            for el in page.locator(sel).all():
                text = el.inner_text().strip()
                if text:
                    parts.append(text)
        except Exception:  # noqa: BLE001
            continue
    return "\n".join(parts)


with sync_playwright() as pw:
    browser = pw.chromium.launch(args=[
        "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
        "--autoplay-policy=no-user-gesture-required"])
    page = browser.new_page(viewport={"width": 1500, "height": 1000})
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(14000)

    for mode in MODES:
        opened = switch_mode(page, mode)
        if not opened:
            check(f"{mode} opens", False, "the button was not found")
            continue
        page.wait_for_timeout(3500)
        text = exception_text(page)
        # a warning about a missing API key is not a crash
        crash = ("Traceback" in text or "StreamlitAPIException" in text
                 or "KeyError" in text or "TypeError" in text
                 or "ValueError" in text or "AttributeError" in text)
        check(f"{mode} has no exception", not crash, text[:160])

    browser.close()

print("\n" + ("FAILED: " + ", ".join(fails) if fails else "OK every mode works"))
sys.exit(1 if fails else 0)
