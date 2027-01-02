import base64
from io import BytesIO
from pathlib import Path

from PIL import Image
from reportlab.lib.utils import ImageReader

LOGO = str(Path(__file__).with_name("brand.png"))
DEFAULTS = dict(color="#126653", accent="#ed842f", logo="", motto="", white_label=False)


def identity(prefs):
    return {key: prefs.get(key, default) for key, default in DEFAULTS.items()}


def png(value):
    prefix = "data:image/png;base64,"
    if not value.startswith(prefix):
        raise ValueError("PNG")
    raw = base64.b64decode(value[len(prefix):], validate=True)
    try:
        with Image.open(BytesIO(raw), formats=["PNG"]) as image:
            if max(image.size) > 512 or image.is_animated:
                raise ValueError("PNG")
            image.verify()
        with Image.open(BytesIO(raw), formats=["PNG"]) as image:
            image.load()
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("PNG") from exc
    return raw


def foreground(color):
    channels = [int(color[i:i+2], 16)/255 for i in (1, 3, 5)]
    light = sum(w * (c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4)
                for w, c in zip((.2126, .7152, .0722), channels))
    return "#000000" if light > .179 else "#ffffff"


def draw_brand(canvas, x, y, brand, bottom):
    canvas.saveState()
    canvas.setFillColor(brand["accent"])
    canvas.rect(0, bottom, 596, 4, fill=1, stroke=0)
    if brand["logo"]:
        try:
            image = ImageReader(BytesIO(png(brand["logo"])))
        except ValueError:  # anciens fichiers invalides
            image = None
        if image:
            canvas.setFillColor("white")
            canvas.roundRect(498, 767, 60, 60, 8, fill=1, stroke=0)
            canvas.drawImage(image, 502, 771, width=52, height=52, mask="auto", preserveAspectRatio=True)
    if brand["motto"]:
        canvas.setFillColor("#203849")
        canvas.setFont("Vera", 9)
        canvas.drawCentredString(298, 10, brand["motto"])
    if not brand["white_label"]:
        canvas.drawImage(LOGO, x, y, width=106, height=21, mask="auto", preserveAspectRatio=True)
    canvas.restoreState()
