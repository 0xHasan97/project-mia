"""Check the "Mia's look" page: the preview, the turn and the library."""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e2e_util import open_mode  # noqa: E402

URL = "http://localhost:8501"
OUT = Path("tmp")
OUT.mkdir(exist_ok=True)

fails = []


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
    if not ok:
        fails.append(name)


def drawn(png: bytes) -> int:
    """How much of the picture is not the background (in percent)."""
    im = Image.open(io.BytesIO(png)).convert("RGB")
    pixels = list(im.getdata())
    bright = sum(1 for r, g, b in pixels if r + g + b > 90)
    return bright * 100 // max(1, len(pixels))


def changed(a: bytes, b: bytes) -> int:
    """How much of the two pictures is different (in percent).

    The amount of "drawn" pixels is not enough: a camera that moves a
    little can leave the model just as big as before.  What has to
    change is the picture itself.
    """
    im1 = Image.open(io.BytesIO(a)).convert("RGB")
    im2 = Image.open(io.BytesIO(b)).convert("RGB")
    if im1.size != im2.size:
        return 100
    p1, p2 = list(im1.getdata()), list(im2.getdata())
    diff = sum(1 for x, y in zip(p1, p2)
               if abs(x[0] - y[0]) + abs(x[1] - y[1]) + abs(x[2] - y[2]) > 24)
    return diff * 100 // max(1, len(p1))


with sync_playwright() as pw:
    browser = pw.chromium.launch(args=[
        "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
        "--autoplay-policy=no-user-gesture-required"])
    page = browser.new_page(viewport={"width": 1500, "height": 1000})
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(14000)

    # open the new section - it hides behind the Organize popover
    open_mode(page, "Look", wait=9000)

    body = page.inner_text("body")
    check("the Look page opens", "Mia's look" in body, body[:80])
    check("the page has a preview", "Preview" in body)
    check("the page has the library", "The library" in body)

    canvases = page.locator("#mia-look-stage canvas")
    check("the preview canvas is there", canvases.count() > 0,
          f"{canvases.count()} canvas")

    # wait until the model is really there
    try:
        page.wait_for_function(
            "() => window.miaAvatarFor('mia-look-canvas')"
            " && window.miaAvatarFor('mia-look-canvas').ready === true",
            timeout=60000)
    except Exception:  # noqa: BLE001
        pass

    info = page.evaluate("""() => {
        const av = window.miaAvatarFor('mia-look-canvas');
        const c = document.querySelector('#mia-look-stage canvas');
        return {mode: av ? av.mode : 'none',
                model: av ? av.modelUrl : '',
                w: c ? c.clientWidth : 0, h: c ? c.clientHeight : 0};
    }""")
    check("the preview renders a model", info["mode"] == "model",
          f"{info['mode']} {info['model']}")
    check("the preview has a size", info["w"] > 200 and info["h"] > 200,
          f"{info['w']}x{info['h']}")

    stage = page.locator("#mia-look-stage").first
    page.screenshot(path=str(OUT / "look_preview.png"))
    percent = drawn(stage.screenshot())
    check("something is drawn in the preview", percent > 5, f"{percent}%")

    # --- the model can be turned ------------------------------------
    box = canvases.first.bounding_box()
    before = page.evaluate(
        "() => window.miaAvatarFor('mia-look-canvas').user.yaw")
    shot_before = stage.screenshot()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] / 2 + 180,
                    box["y"] + box["height"] / 2, steps=12)
    page.mouse.up()
    page.wait_for_timeout(1200)
    after = page.evaluate(
        "() => window.miaAvatarFor('mia-look-canvas').user.yaw")
    check("the model can be turned with the mouse",
          abs(after - before) > 0.2, f"yaw {before} -> {after}")

    # Two scenes on one canvas would fight over it: the picture of the
    # stage would stand still while the numbers change.
    diff = changed(shot_before, stage.screenshot())
    check("the picture turns with the model", diff > 3, f"{diff}% different")

    # zoom
    page.mouse.wheel(0, -600)
    page.wait_for_timeout(700)
    zoom = page.evaluate(
        "() => window.miaAvatarFor('mia-look-canvas').user.zoom")
    check("the model can be zoomed", zoom < 0.99, f"zoom {zoom}")

    # --- the scene of the preview is the one that paints ---
    # The camera of a model is framed again every frame - that is on
    # purpose.  What has to be true is that the preview has its own
    # scene and not one that fights with the one in the corner.
    scenes = page.evaluate(
        """() => Object.keys(window.miaAvatars || {})""")
    check("every scene has its own place",
          any(s.startswith("mia-look-canvas") for s in scenes)
          and len(scenes) == len(set(scenes)), str(scenes))

    # --- every model of the library loads ----------------------------
    buttons = page.locator('button:has-text("👁 Preview"):visible')
    count = buttons.count()
    check("the library has buttons", count >= 11, f"{count} models")
    empty = []
    for index in range(count):
        button = buttons.nth(index)
        button.evaluate("el => el.scrollIntoView({block: 'center'})")
        page.wait_for_timeout(500)
        button.click()
        page.wait_for_timeout(3500)
        try:
            page.wait_for_function(
                "() => window.miaAvatarFor('mia-look-canvas')"
                " && window.miaAvatarFor('mia-look-canvas').ready === true",
                timeout=30000)
        except Exception:  # noqa: BLE001
            pass
        url = page.evaluate(
            "() => window.miaAvatarFor('mia-look-canvas').modelUrl")
        percent = drawn(page.locator("#mia-look-stage").first.screenshot())
        if percent <= 5:
            empty.append(url[-24:])
    check("every model of the library is drawn", not empty, str(empty))

    # --- the library lists every model ------------------------------
    names = ["简", "艾莲", "薇薇安", "凯撒", "柏妮思", "里希", "星临者",
             "耀嘉音", "苍鹭"]
    missing = [n for n in names if n not in body]
    check("every model is listed", not missing, str(missing))

    # --- switch the model from the page -----------------------------
    wear = page.locator('button:has-text("👗 Wear"):visible:not([disabled])').first
    wear.evaluate("el => el.scrollIntoView({block: 'center'})")
    page.wait_for_timeout(400)
    wear.click()
    page.wait_for_timeout(5000)
    body = page.inner_text("body")
    check("a model can be worn from the page", "is wearing" in body,
          body[:80])

    from core import memory as memory_mod
    mem = memory_mod.load()
    print("     Mia wears now:", mem.get("avatar_model"))

    browser.close()

print("\n" + ("FAILED: " + ", ".join(fails) if fails else "OK look page"))
sys.exit(1 if fails else 0)
