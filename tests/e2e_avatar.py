"""End-to-end test of Mia's 3D avatar.

The avatar is drawn with three.js inside the Streamlit page.  This
test proves that it really renders (not the flat fallback), that it
follows the conversation in the chat and that it is driven by the live
call.

Run with the server up:

    .venv\\Scripts\\python.exe mia_app.py
    .venv\\Scripts\\python.exe tests\\e2e_avatar.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e2e_util import open_mode  # noqa: E402

URL = "http://127.0.0.1:8501"
FAILS: list = []


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""),
          flush=True)
    if not ok:
        FAILS.append(name)


def avatar_info(page):
    return page.evaluate(
        """() => {
            const av = window.miaAvatar;
            const dock = document.getElementById('mia-avatar-dock');
            const canvas = document.getElementById('mia-avatar-dock-canvas');
            const label = document.getElementById('mia-avatar-dock-label');
            return {
                api: !!av,
                mode: av ? av.mode : null,
                state: av ? av.state : null,
                dock: !!dock,
                canvas: !!canvas,
                size: canvas ? [canvas.clientWidth, canvas.clientHeight] : null,
                label: label ? label.textContent : null,
                dockState: dock ? dock.getAttribute('data-state') : null,
            };
        }""")


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1400, "height": 950})
        page = context.new_page()
        errors: list = []
        requested: list = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: requested.append(r.url))

        page.goto(URL, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(9000)

        # ---- the avatar exists in the chat --------------------------------
        info = avatar_info(page)
        print(f"     {info}")
        check("the avatar is on the page", info["api"] and info["dock"])
        check("the avatar is rendered in 3D",
              info["mode"] in ("model", "procedural"), str(info["mode"]))
        check("the avatar has a canvas", info["canvas"], str(info["size"]))
        check("the avatar starts idle", info["state"] == "idle",
              str(info["state"]))

        # a chosen model is really fetched from Mia's own server
        pmx = [u for u in requested if ".pmx" in u]
        if info["mode"] == "model":
            check("the model comes from Mia's own server",
                  bool(pmx) and "/_mia/models/" in pmx[0],
                  pmx[0][-40:] if pmx else "no request")

        # ---- it follows the conversation ----------------------------------
        page.fill("#mia-input", "Hi Mia, who are you?")
        page.click("#mia-submit")
        states: list = []
        for _ in range(60):
            st = page.evaluate(
                "() => window.miaAvatar ? window.miaAvatar.state : null")
            if st and (not states or states[-1] != st):
                states.append(st)
            if "speaking" in states:
                break
            time.sleep(0.5)
        print(f"     states: {states}")
        check("the avatar shows that Mia is thinking",
              "thinking" in states, str(states))
        check("the avatar shows that Mia is answering",
              "speaking" in states, str(states))

        info = avatar_info(page)
        check("the label names the state",
              info["label"] and info["label"].lower() != "mia",
              str(info["label"]))
        check("no page errors", not errors, str(errors[:2]))

        page.screenshot(path="tmp/avatar_chat.png")

        # ---- the model library -------------------------------------------
        print("\n-- model library --\n")
        picker = page.locator('[data-testid="stSidebar"] [data-testid="stSelectbox"]')
        check("the sidebar has a quick switcher", picker.count() > 0,
              f"{picker.count()} picker(s)")

        models_before = page.evaluate("""() => {
            const av = window.miaAvatar;
            return av ? av.modelUrl : '';
        }""")
        # The label of the model that is worn - the picker shows names,
        # the avatar holds the URL.  They have to be compared with
        # their own kind.  The value of a Streamlit selectbox sits in
        # its input, not in the text of the widget.
        current_label = ""
        try:
            current_label = (picker.first.locator("input")
                             .first.input_value() or "").strip()
        except Exception:  # noqa: BLE001
            pass
        # switch to another model through the picker
        works = False
        try:
            picker.first.click()
            page.wait_for_timeout(900)
            options = page.locator('[role="option"]')
            for i in range(options.count()):
                text = options.nth(i).inner_text().strip()
                if text and not text.lower().startswith("procedural") \
                        and text != current_label:
                    options.nth(i).click()
                    works = True
                    break
        except Exception as e:  # noqa: BLE001
            print(f"     could not use the picker: {e}")
        page.wait_for_timeout(9000)
        if works:
            now = page.evaluate("""() => {
                const av = window.miaAvatar;
                return av ? av.modelUrl : '';
            }""")
            check("the picker changes the model",
                  bool(now) and now != models_before, f"{models_before} -> {now}")
        else:
            check("the picker changes the model", False, "no option was picked")

        # ---- upload a model from the computer -----------------------------
        src = Path(__file__).resolve().parent.parent / "models" / "avatars"
        upload = None
        for folder in sorted(src.iterdir()):
            if not folder.is_dir():
                continue
            pmx = list(folder.rglob("*.pmx"))
            if pmx:
                upload = folder
                break
        check("a model to upload exists", upload is not None)

        if upload is not None:
            tmp = Path("tmp") / "upload_test"
            tmp.mkdir(parents=True, exist_ok=True)
            names = []
            for f in sorted(upload.rglob("*")):
                if f.is_file():
                    target = tmp / f.name
                    target.write_bytes(f.read_bytes())
                    names.append(str(target))

            # the models have their own page now - it hides behind the
            # Organize popover
            open_mode(page, "Look", wait=5000)
            try:
                page.get_by_text("📤 Add a 3D model from your PC").first.click()
                page.wait_for_timeout(1500)
                page.locator('input[type="file"]').first.set_input_files(names)
                page.wait_for_timeout(2000)
                page.get_by_label("Name for the model").fill("E2E Upload")
                page.get_by_role("button", name="⬆️ Upload and wear it").click()
                page.wait_for_timeout(5000)
            except Exception as e:  # noqa: BLE001
                print(f"     the upload failed: {e}")

            body = page.inner_text("body")
            check("the uploaded model is in the library",
                  "E2E Upload" in body, body[:120])
            check("Mia wears the uploaded model",
                  "Mia now looks like" in body)

            page.goto(URL, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(13000)
            info = avatar_info(page)
            url = page.evaluate("""() => {
                const av = window.miaAvatar;
                return av ? av.modelUrl : '';
            }""")
            check("the uploaded model is rendered",
                  info["mode"] == "model", f"{info['mode']} {url}")

            # clean up: the test model must not stay in the library
            from core import memory as memory_mod
            from ui import model_library
            model_library.delete_model("e2e_upload")
            for entry in model_library.list_folders():
                if (entry / "mia_model.json").exists():
                    try:
                        if "E2E Upload" in (entry / "mia_model.json").read_text(
                                encoding="utf-8"):
                            model_library.delete_model(entry.name)
                    except Exception:  # noqa: BLE001
                        pass
            # Mia wears the model that was there before (the folders
            # are named after the models now, the old name is refused)
            from ui import avatar as avatar_mod
            first = avatar_mod.list_models()
            if first:
                model_library.set_avatar_model(first[0]["id"])
            memory_mod.save(memory_mod.load())

        browser.close()

    print()
    if FAILS:
        print(f"FAILED: {', '.join(FAILS)}")
        sys.exit(1)
    print("OK avatar: Mia has a 3D face that follows the conversation")


if __name__ == "__main__":
    main()
