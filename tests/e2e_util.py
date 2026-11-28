"""Helpers for the browser tests.

The chats of Mia are saved on the disk (they survive a restart now).
The tests therefore have to clean up after themselves, otherwise every
test run would leave a chat behind.
"""

import time


def click(page, needle, exact=True):
    """Click the first button with this text."""
    return page.evaluate(
        """([needle, exact]) => {
            const b = [...document.querySelectorAll('button')].find(x => {
                const t = (x.textContent || '').trim();
                return exact ? t.endsWith(needle) : t.includes(needle);
            });
            if (b) { b.scrollIntoView(); b.click(); return true; }
            return false;
        }""", [needle, exact])


def new_chat(page, wait=3000):
    """Start a new (empty) chat."""
    ok = click(page, "New chat", exact=False)
    page.wait_for_timeout(wait)
    return ok


def delete_newest_chat(page, wait=3000):
    """Delete the chat at the top of the chat list.

    The newest chat is the one that was just used - the delete button
    is the first one in the list.
    """
    ok = page.evaluate(
        """() => {
            const btns = [...document.querySelectorAll('button')];
            const b = btns.find(x => (x.textContent || '').includes('🗑')
                                  && x.offsetParent !== null);
            if (b) { b.scrollIntoView(); b.click(); return true; }
            return false;
        }""")
    page.wait_for_timeout(wait)
    return ok


def body_text(page):
    return page.evaluate("() => document.body.innerText")


#: Which popover hides which page.
CATEGORY = {
    "Talk": ["Chat", "Live Call", "DeepSearch"],
    "Create": ["Imagine", "Image Compare", "Canvas", "Prompts", "Puter"],
    "Analyze": ["Library", "Screen", "Camera", "Reverse Engineer",
                "Insights"],
    "Organize": ["Projects", "Automations", "Look"],
}


def open_mode(page, mode, category=None, wait=3500):
    """Open a page, walking the category popovers.

    The pages of Mia hide behind four popovers (Talk, Create, Analyze,
    Organize).  The pinned pages are always visible.
    """
    if category is None:
        for name, modes in CATEGORY.items():
            if mode in modes:
                category = name
                break
    for _ in range(4):
        if page.evaluate(
                """(m) => [...document.querySelectorAll('button')]
                    .some(x => (x.textContent || '').trim().endsWith(m))""",
                mode):
            break
        if category:
            click(page, category, exact=False)
            page.wait_for_timeout(900)
    ok = click(page, mode)
    page.wait_for_timeout(wait)
    return ok


def wait_for(page, needle, timeout=30):
    """Wait until the text is on the page."""
    end = time.perf_counter() + timeout
    while time.perf_counter() < end:
        if needle in body_text(page):
            return True
        page.wait_for_timeout(400)
    return False
