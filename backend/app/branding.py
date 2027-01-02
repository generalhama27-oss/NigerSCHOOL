from pathlib import Path

LOGO = str(Path(__file__).with_name("brand.png"))


def draw_brand(canvas, x, y):
    """Signature produit, séparée du nom de l’établissement."""
    canvas.drawImage(LOGO, x, y, width=106, height=21, mask="auto", preserveAspectRatio=True)
