"""Multi-provider image generation."""

import os, uuid, base64, urllib.parse, requests
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

DATA = Path(__file__).parent.parent / "data"
GALLERY = DATA / "gallery"
GALLERY.mkdir(parents=True, exist_ok=True)

PROVIDERS = {
    "pollinations": {
        "label": "🌸 Pollinations (free)",
        "models": [],
        "sizes": ["512x512", "768x768", "1024x1024", "1280x720", "720x1280"],
        "help": "Free forever. Works immediately.",
    },
    "perchance": {
        "label": "🎨 Perchance (free)",
        "models": ["ai-text-to-image-generator"],
        "sizes": ["512x512", "768x768", "1024x1024"],
        "art_styles": {
            "Painted Anime": "ref:optionKeyName:Painted Anime",
            "Casual Photo": "ref:optionKeyName:Casual Photo",
            "Cinematic": "ref:optionKeyName:Cinematic",
            "Digital Painting": "ref:optionKeyName:Digital Painting",
            "Concept Art": "ref:optionKeyName:Concept Art",
            "No Style": "ref:optionKeyName:No Style",
            "3D Disney Character": "ref:optionKeyName:3D Disney Character",
            "2D Disney Character": "ref:optionKeyName:2D Disney Character",
            "Disney Sketch": "ref:optionKeyName:Disney Sketch",
            "Concept Sketch": "ref:optionKeyName:Concept Sketch",
            "Painterly": "ref:optionKeyName:Painterly",
            "Oil Painting": "ref:optionKeyName:Oil Painting",
            "Oil Painting - Realism": "ref:optionKeyName:Oil Painting - Realism",
            "Oil Painting - Old": "ref:optionKeyName:Oil Painting - Old",
            "Oil Painting - 70s Pulp": "ref:optionKeyName:Oil Painting - 70s Pulp",
            "Professional Photo": "ref:optionKeyName:Professional Photo",
            "Anime": "ref:optionKeyName:Anime",
            "Drawn Anime": "ref:optionKeyName:Drawn Anime",
            "Anime Screencap": "ref:optionKeyName:Anime Screencap",
            "Cute Anime": "ref:optionKeyName:Cute Anime",
            "Soft Anime": "ref:optionKeyName:Soft Anime",
            "Fantasy Painting": "ref:optionKeyName:Fantasy Painting",
            "Fantasy Landscape": "ref:optionKeyName:Fantasy Landscape",
            "Fantasy Portrait": "ref:optionKeyName:Fantasy Portrait",
            "Studio Ghibli": "ref:optionKeyName:Studio Ghibli",
            "50s Enamel Sign": "ref:optionKeyName:50s Enamel Sign",
            "Vintage Comic": "ref:optionKeyName:Vintage Comic",
            "Franco-Belgian Comic": "ref:optionKeyName:Franco-Belgian Comic",
            "Tintin Comic": "ref:optionKeyName:Tintin Comic",
            "Medieval": "ref:optionKeyName:Medieval",
            "Pixel Art": "ref:optionKeyName:Pixel Art",
            "Furry - Oil": "ref:optionKeyName:Furry - Oil",
            "Furry - Cinematic": "ref:optionKeyName:Furry - Cinematic",
            "Furry - Painted": "ref:optionKeyName:Furry - Painted",
            "Furry - Drawn": "ref:optionKeyName:Furry - Drawn",
            "Cute Figurine": "ref:optionKeyName:Cute Figurine",
            "3D Emoji": "ref:optionKeyName:3D Emoji",
            "Illustration": "ref:optionKeyName:Illustration",
            "Cute Illustration": "ref:optionKeyName:Cute Illustration",
            "Flat Illustration": "ref:optionKeyName:Flat Illustration",
            "Watercolor": "ref:optionKeyName:Watercolor",
            "1990s Photo": "ref:optionKeyName:1990s Photo",
            "1980s Photo": "ref:optionKeyName:1980s Photo",
            "1970s Photo": "ref:optionKeyName:1970s Photo",
            "1960s Photo": "ref:optionKeyName:1960s Photo",
            "1950s Photo": "ref:optionKeyName:1950s Photo",
            "1940s Photo": "ref:optionKeyName:1940s Photo",
            "1930s Photo": "ref:optionKeyName:1930s Photo",
            "1920s Photo": "ref:optionKeyName:1920s Photo",
            "Vintage Pulp Art": "ref:optionKeyName:Vintage Pulp Art",
            "50s Infomercial Anime": "ref:optionKeyName:50s Infomercial Anime",
            "3D Pokemon": "ref:optionKeyName:3D Pokemon",
            "Painted Pokemon": "ref:optionKeyName:Painted Pokemon",
            "2D Pokemon": "ref:optionKeyName:2D Pokemon",
            "Vintage Anime": "ref:optionKeyName:Vintage Anime",
            "Neon Vintage Anime": "ref:optionKeyName:Neon Vintage Anime",
            "Manga": "ref:optionKeyName:Manga",
            "Fantasy World Map": "ref:optionKeyName:Fantasy World Map",
            "Fantasy City Map": "ref:optionKeyName:Fantasy City Map",
            "Old World Map": "ref:optionKeyName:Old World Map",
            "3D Isometric Icon": "ref:optionKeyName:3D Isometric Icon",
            "Flat Style Icon": "ref:optionKeyName:Flat Style Icon",
            "Flat Style Logo": "ref:optionKeyName:Flat Style Logo",
            "Game Art Icon": "ref:optionKeyName:Game Art Icon",
            "Digital Painting Icon": "ref:optionKeyName:Digital Painting Icon",
            "Concept Art Icon": "ref:optionKeyName:Concept Art Icon",
            "Cute 3D Icon": "ref:optionKeyName:Cute 3D Icon",
            "Cute 3D Icon Set": "ref:optionKeyName:Cute 3D Icon Set",
            "Crayon Drawing": "ref:optionKeyName:Crayon Drawing",
            "Pencil": "ref:optionKeyName:Pencil",
            "Tattoo Design": "ref:optionKeyName:Tattoo Design",
            "Waifu": "ref:optionKeyName:Waifu",
            "YuGiOh Art": "ref:optionKeyName:YuGiOh Art",
            "Traditional Japanese": "ref:optionKeyName:Traditional Japanese",
            "Nihonga Painting": "ref:optionKeyName:Nihonga Painting",
            "Claymation": "ref:optionKeyName:Claymation",
            "Cartoon": "ref:optionKeyName:Cartoon",
            "Cursed Photo": "ref:optionKeyName:Cursed Photo",
            "MTG Card": "ref:optionKeyName:MTG Card"
        },
        "help": "Free. Requires perchancy: pip install perchancy",
    },
    "huggingface": {
        "label": "🤗 Hugging Face (free tier)",
        "models": ["black-forest-labs/FLUX.1-schnell",
                   "stabilityai/stable-diffusion-xl-base-1.0"],
        "sizes": ["512x512", "768x768", "1024x1024"],
        "help": "Set HF_TOKEN in .env",
    },
    "together": {
        "label": "⚡ Together AI",
        "models": ["black-forest-labs/FLUX.1-schnell-Free",
                   "black-forest-labs/FLUX.1-schnell"],
        "sizes": ["512x512", "768x768", "1024x1024"],
        "help": "Set TOGETHER_API_KEY in .env",
    },
    "openai": {
        "label": "🧠 OpenAI DALL-E",
        "models": ["dall-e-3", "dall-e-2"],
        "sizes": ["1024x1024", "1024x1792", "1792x1024"],
        "help": "Set OPENAI_API_KEY in .env (paid)",
    },
    "stability": {
        "label": "🖼️ Stability AI",
        "models": ["sd3-large", "sd3-medium"],
        "sizes": ["1024x1024", "1344x768", "768x1344"],
        "help": "Set STABILITY_API_KEY in .env (paid)",
    },
}


def _generate_filename(name="unnamed"):
    """Generate a consistent filename with serial number."""
    GALLERY.mkdir(parents=True, exist_ok=True)
    existing = GALLERY.glob("*.png")
    # Count existing files with same base name pattern
    base = name.replace(".png", "").replace(".jpg", "").replace(".jpeg", "")
    # Count files starting with this base
    count = sum(1 for f in existing if f.name.startswith(base.replace(".png", "").replace(".jpg", "")))
    # Use timestamp + serial number
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{stamp}_{count:03d}.png"

def _save(img_bytes):
    name = _generate_filename()
    path = GALLERY / name
    path.write_bytes(img_bytes)
    return path


def _pollinations(prompt, size, model, seed, art_style=None, num_images=1):
    w, h = size.split("x")
    url = (f"https://image.pollinations.ai/prompt/"
           f"{urllib.parse.quote(prompt)}?width={w}&height={h}"
           f"&nologo=true&seed={seed}")
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    return r.content


def _perchance(prompt, size, model, seed=None, art_style=None, num_images=1):
    try:
        import perchancy
    except ImportError:
        raise RuntimeError(
            "Perchance needs: pip install perchancy\n"
            "Or use Pollinations instead.")
    try:
        c = perchancy.Client(headless=False)
        # Push the window off-screen so it doesn't show
        try:
            page = c.core.page
            if page and hasattr(page, 'driver'):
                page.driver.set_window_position(-10000, -10000)
                page.driver.set_window_size(1, 1)
        except Exception:
            pass
        extra_params = {}
        if art_style:
            # art_style is a display name; map to actual option value
            style_map = PROVIDERS.get("perchance", {}).get("art_styles", {})
            actual_style = style_map.get(art_style, art_style)
            extra_params["style"] = actual_style
        result = c.images.generate(
            prompt=prompt,
            model=model or "ai-text-to-image-generator",
            time_for_image=120,
            size=size,
            seed=seed if seed > 0 else None,
            extra_params=extra_params if extra_params else None,
            disable_safety_settings=True,
        )
        if isinstance(result, dict):
            if result.get("error"):
                raise RuntimeError(result["error"])
            data = result.get("data") or []
            if data:
                url = data[0].get("url", "")
                if url.startswith("data:image/"):
                    return base64.b64decode(url.split(",", 1)[1])
                if url.startswith("http"):
                    return requests.get(url, timeout=60).content
                if url and not url.startswith("data:"):
                    # Raw base64 (e.g. "iVBORw0KGgo...")
                    try:
                        return base64.b64decode(url)
                    except Exception:
                        pass
            if result.get("image"):
                return base64.b64decode(result["image"])
            if result.get("url"):
                return requests.get(result["url"], timeout=60).content
        if isinstance(result, bytes):
            return result
        if isinstance(result, str):
            if result.startswith("http"):
                return requests.get(result, timeout=60).content
            return Path(result).read_bytes()
        raise RuntimeError(f"Unexpected Perchance result: {type(result)}")
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Perchance failed: {e}")


def _huggingface(prompt, size, model, seed, art_style=None, num_images=1):
    token = os.getenv("HF_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Set HF_TOKEN in .env")
    model = model or "black-forest-labs/FLUX.1-schnell"
    r = requests.post(
        f"https://api-inference.huggingface.co/models/{model}",
        headers={"Authorization": f"Bearer {token}"},
        json={"inputs": prompt, "parameters": {"seed": seed}},
        timeout=180)
    if r.status_code == 503:
        raise RuntimeError("Model loading — wait 30s and retry")
    r.raise_for_status()
    return r.content


def _together(prompt, size, model, seed, art_style=None, num_images=1):
    key = os.getenv("TOGETHER_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Set TOGETHER_API_KEY in .env")
    model = model or "black-forest-labs/FLUX.1-schnell-Free"
    w, h = size.split("x")
    r = requests.post(
        "https://api.together.xyz/v1/images/generations",
        headers={"Authorization": f"Bearer {key}",
                 "Content-Type": "application/json"},
        json={"model": model, "prompt": prompt,
              "width": int(w), "height": int(h), "steps": 4,
              "seed": seed, "response_format": "b64_json"},
        timeout=180)
    r.raise_for_status()
    data = r.json()["data"][0]
    if data.get("b64_json"):
        return base64.b64decode(data["b64_json"])
    if data.get("url"):
        return requests.get(data["url"], timeout=60).content
    raise RuntimeError("Together returned no image")


def _openai(prompt, size, model, seed, art_style=None, num_images=1):
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Set OPENAI_API_KEY in .env")
    r = requests.post(
        "https://api.openai.com/v1/images/generations",
        headers={"Authorization": f"Bearer {key}",
                 "Content-Type": "application/json"},
        json={"model": model or "dall-e-3", "prompt": prompt,
              "size": size, "n": 1, "response_format": "b64_json"},
        timeout=180)
    r.raise_for_status()
    return base64.b64decode(r.json()["data"][0]["b64_json"])


def _stability(prompt, size, model, seed, art_style=None, num_images=1):
    key = os.getenv("STABILITY_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Set STABILITY_API_KEY in .env")
    model = model or "sd3-large"
    endpoint = model.split("-")[0]
    r = requests.post(
        f"https://api.stability.ai/v2beta/stable-image/generate/{endpoint}",
        headers={"Authorization": f"Bearer {key}", "Accept": "image/*"},
        files={"prompt": (None, prompt),
               "output_format": (None, "png"),
               "seed": (None, str(seed))},
        timeout=180)
    r.raise_for_status()
    return r.content


_DISPATCH = {
    "pollinations": _pollinations, "perchance": _perchance,
    "huggingface": _huggingface, "together": _together,
    "openai": _openai, "stability": _stability,
}


def generate(prompt, provider="pollinations", size="768x768",
             model="", seed=-1, save=True, art_style=None, num_images=1):
    if provider not in _DISPATCH:
        raise RuntimeError(f"Unknown provider: {provider}")
    if seed is None or seed < 0:
        seed = uuid.uuid4().int % 999_999
    img = _DISPATCH[provider](prompt, size, model, seed, art_style, num_images)
    if not img or len(img) < 100:
        raise RuntimeError(f"{provider} returned empty image")
    path = _save(img) if save else None
    return img, path


def list_gallery():
    if not GALLERY.exists():
        return []
    return sorted(GALLERY.glob("*.png"),
                  key=lambda p: p.stat().st_mtime, reverse=True)


def delete_from_gallery(path):
    try:
        Path(path).unlink()
    except Exception:
        pass