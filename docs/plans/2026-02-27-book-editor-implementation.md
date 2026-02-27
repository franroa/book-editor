# Book Editor Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a Python CLI tool that reads `book.yaml` + images + fonts and outputs a print-ready PDF (CMYK, 300dpi, 3mm bleed, crop marks) and a fast-review draft PDF (sRGB, 150dpi).

**Architecture:** Five modules: `color.py` (ICC color conversion), `composer.py` (Pillow page rendering), `pdf_builder.py` (ReportLab PDF assembly), `build.py` (orchestration + validation), plus config/data files. Text is composited directly into the raster image, not as a separate PDF layer.

**Tech Stack:** Python 3.11+, Pillow>=10, ReportLab>=4, colorspacious>=1.1.2, PyYAML>=6

---

## Existing files

- `AGENTS.md` — full spec (do not modify)
- `text` — 27-page book content (Sonic story, each page one letter A–Z)

---

## Task 1: Project scaffold

**Files:**
- Create: `requirements.txt`
- Create: `config.yaml`
- Create: `Makefile`
- Create: `book.yaml`
- Create: `images/.gitkeep`
- Create: `fonts/.gitkeep`
- Create: `icc/.gitkeep`
- Create: `output/draft/.gitkeep`
- Create: `output/final/.gitkeep`

**Step 1: Create `requirements.txt`**

```
Pillow>=10.0.0
reportlab>=4.0.0
colorspacious>=1.1.2
PyYAML>=6.0
```

**Step 2: Create `config.yaml`**

```yaml
# Global constants — do not change without updating build.py

page:
  width_pt: 612        # 8.5" × 72 pt/in
  height_pt: 612
  bleed_pt: 8.5        # 3 mm ≈ 8.504 pt

draft:
  dpi: 150
  colorspace: sRGB

final:
  dpi: 300
  colorspace: CMYK
  icc_profile: icc/ISOcoated_v2_300_eci.icc

defaults:
  font: fonts/Lora-Regular.ttf
  font_size: 24
  text_color: [255, 255, 255]
  text_opacity: 0.85
  text_position: bottom_center
  text_margin: 40
  text_box_width: 0.75
  background_color: [245, 240, 230]
```

**Step 3: Create `Makefile`**

```makefile
.PHONY: draft final clean

draft:
	python build.py --mode draft

final:
	python build.py --mode final

clean:
	rm -f output/draft/*.pdf output/final/*.pdf
```

**Step 4: Create `book.yaml`** using the content from the `text` file (27 pages):

```yaml
title: "La Aventura de Juan José y Sonic"
author: "Fran García"

pages:

  - type: cover
    side: front
    image: images/cover.tif
    title: "La Aventura de Juan José y Sonic"
    author: "Fran García"
    font_title: fonts/Lora-Bold.ttf
    font_size_title: 40
    text_color: [255, 252, 240]
    text_opacity: 0.95
    text_position: bottom_center
    text_margin: 60

  - type: image_with_text
    image: images/page01.tif
    text: "Al amanecer, el amigo azul, Sonic, aparece muy alegre.\nJuan José y él avanzan a la aventura andando."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page02.tif
    text: "Bajo el cielo, en su Base, el malvado Braun Eggman\nbusca el brillante botín."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page03.tif
    text: "Eggman le cuenta un cuento mentiroso a Knuckles.\n«¡Carga con coraje contra el culpable!»."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page04.tif
    text: "El duro Knuckles da un golpe, pero Sonic dice: «¡Detente!»,\ny defiende a su amigo del daño."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page05.tif
    text: "Knuckles es muy fuerte. Él empuja a Sonic y le quita el cristal\na Juan José, cayendo en el engaño."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page06.tif
    text: "Eggman festeja su feroz falsedad. Sube feliz a su nave\nfantástica con el fabuloso cristal."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page07.tif
    text: "Juan José está gimiendo grave, pero se siente guerrero.\nÉl grita: «¡Tengo que recuperar mi cristal!»."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page08.tif
    text: "Juan José y Sonic entran en la base.\n¡Son nuestros héroes heroicos de esta historia!"
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page09.tif
    text: "Juan José tiene un ingenio increíble. Él usa un espejo pequeño\npara impactar e ingeniar un truco."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page10.tif
    text: "Junto a Knuckles, Juan José le dice: «Juegas con la verdad.\nEggman te usó. Juntos venceremos»."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page11.tif
    text: "Knuckles siente el error kilo a kilo. Se da cuenta de su error\ny devuelve el cristal a Juan José."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page12.tif
    text: "Juan José toma el cristal.\n¡Su luz limpia brilla linda y libre más que nunca!"
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page13.tif
    text: "Mientras Eggman mira, su miedo está marchito.\n¡Se mueve malo y miserable por la misión!"
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page14.tif
    text: "Nuestras nuevas nociones son de nobleza.\nKnuckles no dejará que Eggman gane nunca."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page15.tif
    text: "Juan José tiene un plan. Él pinta ñandúes y les ofrece ñoquis\na los robots. ¡Qué ñapa!"
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page16.tif
    text: "Sonic observa y Knuckles ofensivo obligan a la máquina.\n¡El orden es obtenido!"
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page17.tif
    text: "Eggman se escapa. Paz para siempre es la promesa.\n¡Paz prometida por pequeño Juan José!"
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page18.tif
    text: "Queridos amigos, son quienes quieren y quitan el dolor.\n¡Qué querido es Knuckles ahora!"
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page19.tif
    text: "Un respeto real por el rápido Sonic.\nKnuckles reconoce su regalo de risa."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page20.tif
    text: "Seguros siempre con Sonic, el superhéroe.\nÉl salva el día. Sonrisas y sol siempre."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page21.tif
    text: "El tesoro de todos toma tiempo. Todos trabajan juntos.\nEs un tesoro de todo corazón."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page22.tif
    text: "Unidos para siempre, son únicos. Unidos usarán su fuerza\npara proteger el universo."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page23.tif
    text: "La valentía verdadera del niño. Él ve la virtud en Knuckles.\nValentía que vale mucho."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page24.tif
    text: "¡Comen wafles calientes con miel!\nQué rico postre tras la victoria de hoy."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page25.tif
    text: "Exclaman: «¡Xilófono!» Ellos tocan música alegre\ncon el xilófono para celebrar."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page26.tif
    text: "La noche llega. Juan José yace feliz en la hierba.\nYa no hay peligro. Y duermen."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_with_text
    image: images/page27.tif
    text: "La zona está en paz. El Dr. Eggman ya no está.\n¡Qué zona tan zen!"
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: cover
    side: back
    image: images/back_cover.tif
```

**Step 5: Create empty placeholder dirs with .gitkeep**

```bash
mkdir -p images fonts icc output/draft output/final
touch images/.gitkeep fonts/.gitkeep icc/.gitkeep output/draft/.gitkeep output/final/.gitkeep
```

**Step 6: Install dependencies**

```bash
pip install -r requirements.txt
```

Expected: packages install without error.

**Step 7: Commit**

```bash
git init
git add requirements.txt config.yaml Makefile book.yaml images/.gitkeep fonts/.gitkeep icc/.gitkeep output/draft/.gitkeep output/final/.gitkeep docs/
git commit -m "feat: project scaffold — config, Makefile, book.yaml, dirs"
```

---

## Task 2: `color.py` — color conversion module

**Files:**
- Create: `color.py`
- Create: `tests/test_color.py`

This module converts RGB tuples/images to CMYK using the ICC profile in draft-safe (no-op) and final (real conversion) modes.

**Step 1: Write the failing tests**

```python
# tests/test_color.py
import pytest
from PIL import Image
from color import rgb_to_cmyk_tuple, convert_image_to_cmyk, convert_image_to_srgb

def test_rgb_to_cmyk_pure_white():
    c, m, y, k = rgb_to_cmyk_tuple((255, 255, 255))
    assert c == pytest.approx(0, abs=5)
    assert m == pytest.approx(0, abs=5)
    assert y == pytest.approx(0, abs=5)
    assert k == pytest.approx(0, abs=5)

def test_rgb_to_cmyk_pure_black():
    c, m, y, k = rgb_to_cmyk_tuple((0, 0, 0))
    assert k == pytest.approx(100, abs=5)

def test_convert_image_to_srgb_returns_rgb_image():
    img = Image.new("RGB", (10, 10), (100, 150, 200))
    result = convert_image_to_srgb(img)
    assert result.mode == "RGB"

def test_convert_image_to_cmyk_returns_cmyk_image():
    img = Image.new("RGB", (10, 10), (100, 150, 200))
    result = convert_image_to_cmyk(img, icc_profile=None)
    assert result.mode == "CMYK"
```

**Step 2: Run to confirm failure**

```bash
python -m pytest tests/test_color.py -v
```
Expected: `ModuleNotFoundError: No module named 'color'`

**Step 3: Implement `color.py`**

```python
"""color.py — sRGB ↔ CMYK conversion for book-editor.

ICC profile path is optional. When None, uses a simple arithmetic
conversion (good enough for draft; not suitable for print).
"""
from __future__ import annotations
import os
from typing import Tuple
from PIL import Image, ImageCms


def rgb_to_cmyk_tuple(rgb: Tuple[int, int, int]) -> Tuple[float, float, float, float]:
    """Convert an (R, G, B) tuple (0–255 each) to (C, M, Y, K) percentages 0–100."""
    r, g, b = (x / 255.0 for x in rgb)
    k = 1.0 - max(r, g, b)
    if k == 1.0:
        return (0.0, 0.0, 0.0, 100.0)
    c = (1.0 - r - k) / (1.0 - k)
    m = (1.0 - g - k) / (1.0 - k)
    y = (1.0 - b - k) / (1.0 - k)
    return (round(c * 100, 2), round(m * 100, 2), round(y * 100, 2), round(k * 100, 2))


def convert_image_to_srgb(img: Image.Image) -> Image.Image:
    """Ensure image is in RGB mode (for draft output)."""
    if img.mode == "RGBA":
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[3])
        return bg
    return img.convert("RGB")


def convert_image_to_cmyk(img: Image.Image, icc_profile: str | None) -> Image.Image:
    """Convert image to CMYK.

    If icc_profile path is given and exists, uses ImageCms for proper
    ICC-based conversion (sRGB → CMYK FOGRA39).
    Otherwise falls back to Pillow's built-in conversion.
    """
    rgb_img = convert_image_to_srgb(img)

    if icc_profile and os.path.exists(icc_profile):
        srgb_profile = ImageCms.createProfile("sRGB")
        cmyk_profile = ImageCms.getOpenProfile(icc_profile)
        transform = ImageCms.buildTransform(
            srgb_profile, cmyk_profile, "RGB", "CMYK"
        )
        return ImageCms.applyTransform(rgb_img, transform)

    # Fallback: Pillow built-in (no ICC, acceptable for draft/testing)
    return rgb_img.convert("CMYK")
```

**Step 4: Create tests directory and run tests**

```bash
mkdir -p tests && touch tests/__init__.py
python -m pytest tests/test_color.py -v
```
Expected: all 4 tests PASS.

**Step 5: Commit**

```bash
git add color.py tests/
git commit -m "feat: color.py — sRGB to CMYK conversion with ICC profile support"
```

---

## Task 3: `composer.py` — page rasterization

**Files:**
- Create: `composer.py`
- Create: `tests/test_composer.py`

This module renders each page type to a Pillow `Image` object at the requested DPI. Text is composited directly into the image.

**Key constants (derived from config):**
- Page size at 150 dpi: 8.5" × 150 = 1275 × 1275 px
- Page size at 300 dpi: 8.5" × 300 = 2550 × 2550 px
- Bleed at 150 dpi: 3mm / 25.4 * 150 ≈ 18 px per side → total 1311 × 1311 px
- Bleed at 300 dpi: 3mm / 25.4 * 300 ≈ 35 px per side → total 2620 × 2620 px

**Step 1: Write the failing tests**

```python
# tests/test_composer.py
import pytest
from PIL import Image
from composer import Composer, PageConfig

@pytest.fixture
def cfg_draft():
    return PageConfig(dpi=150, bleed=False, colorspace="sRGB")

@pytest.fixture
def cfg_final():
    return PageConfig(dpi=300, bleed=True, colorspace="sRGB")  # sRGB for test; CMYK needs ICC

def test_page_size_draft_no_bleed(cfg_draft):
    c = Composer(cfg_draft)
    assert c.page_px == (1275, 1275)

def test_page_size_final_with_bleed(cfg_final):
    c = Composer(cfg_final)
    # 8.5" + 2 * 3mm bleed at 300dpi
    # 3mm = 3/25.4 * 300 ≈ 35.43 px → round to int
    w, h = c.canvas_px
    assert w > 2550 and h > 2550

def test_image_only_returns_pil_image(tmp_path, cfg_draft):
    img_path = tmp_path / "test.png"
    Image.new("RGB", (1275, 1275), (200, 100, 50)).save(img_path)
    c = Composer(cfg_draft)
    result = c.render_image_only({"image": str(img_path)})
    assert isinstance(result, Image.Image)
    assert result.size == (1275, 1275)

def test_text_only_returns_pil_image(cfg_draft):
    c = Composer(cfg_draft)
    page = {
        "text": "Hello",
        "font_size": 24,
        "text_color": [40, 30, 20],
        "background_color": [245, 240, 230],
        "text_align": "center",
        "vertical_align": "center",
        "margin": 60,
    }
    result = c.render_text_only(page)
    assert isinstance(result, Image.Image)
    assert result.size == (1275, 1275)

def test_image_with_text_returns_pil_image(tmp_path, cfg_draft):
    img_path = tmp_path / "test.png"
    Image.new("RGB", (1275, 1275), (100, 150, 200)).save(img_path)
    c = Composer(cfg_draft)
    page = {
        "image": str(img_path),
        "text": "Test text",
        "font_size": 24,
        "text_color": [255, 255, 255],
        "text_opacity": 0.85,
        "text_position": "bottom_center",
        "text_margin": 40,
        "text_box_width": 0.75,
        "text_background": None,
    }
    result = c.render_image_with_text(page)
    assert isinstance(result, Image.Image)
    assert result.size == (1275, 1275)
```

**Step 2: Run to confirm failure**

```bash
python -m pytest tests/test_composer.py -v
```
Expected: `ModuleNotFoundError: No module named 'composer'`

**Step 3: Implement `composer.py`**

```python
"""composer.py — Pillow-based page rasterization for book-editor.

All rendering happens in sRGB. Color conversion to CMYK is applied
later by build.py before handing off to pdf_builder.py.
"""
from __future__ import annotations
import math
import os
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont


# ---------------------------------------------------------------------------
# Configuration dataclass
# ---------------------------------------------------------------------------

@dataclass
class PageConfig:
    dpi: int                        # 150 (draft) or 300 (final)
    bleed: bool                     # False for draft, True for final
    colorspace: str = "sRGB"        # "sRGB" or "CMYK"
    icc_profile: Optional[str] = None
    font_default: str = "fonts/Lora-Regular.ttf"


# ---------------------------------------------------------------------------
# Size helpers
# ---------------------------------------------------------------------------

_PAGE_INCHES = 8.5      # square book
_BLEED_MM = 3.0


def _page_px(dpi: int) -> Tuple[int, int]:
    px = round(_PAGE_INCHES * dpi)
    return (px, px)


def _canvas_px(dpi: int, bleed: bool) -> Tuple[int, int]:
    bleed_px = round(_BLEED_MM / 25.4 * dpi) if bleed else 0
    base = round(_PAGE_INCHES * dpi)
    total = base + 2 * bleed_px
    return (total, total)


def _bleed_offset(dpi: int, bleed: bool) -> int:
    """Pixel offset from canvas edge to page edge."""
    if not bleed:
        return 0
    return round(_BLEED_MM / 25.4 * dpi)


# ---------------------------------------------------------------------------
# Text layout helpers
# ---------------------------------------------------------------------------

_POSITION_MAP = {
    "top_left":      (0.0, 0.0),
    "top_center":    (0.5, 0.0),
    "top_right":     (1.0, 0.0),
    "center_left":   (0.0, 0.5),
    "center":        (0.5, 0.5),
    "center_right":  (1.0, 0.5),
    "bottom_left":   (0.0, 1.0),
    "bottom_center": (0.5, 1.0),
    "bottom_right":  (1.0, 1.0),
}


def _load_font(font_path: Optional[str], size: int, fallback: str) -> ImageFont.FreeTypeFont:
    path = font_path or fallback
    if path and os.path.exists(path):
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    """Word-wrap text to fit within max_width pixels."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        current = ""
        for word in words:
            test = (current + " " + word).strip()
            bbox = font.getbbox(test)
            if bbox[2] - bbox[0] <= max_width:
                current = test
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines


def _render_text_overlay(
    canvas: Image.Image,
    text: str,
    font_path: Optional[str],
    font_size: int,
    text_color: Tuple[int, int, int],
    text_opacity: float,
    text_position: str,
    text_margin: int,
    text_box_width: float,
    text_background: Optional[list],
    page_size: Tuple[int, int],
    offset: int,
    font_default: str,
) -> None:
    """Composite text onto canvas in-place."""
    pw, ph = page_size
    font = _load_font(font_path, font_size, font_default)
    max_text_w = int(pw * text_box_width)
    lines = _wrap_text(text, font, max_text_w)

    line_height = font_size + max(4, font_size // 6)
    total_text_h = len(lines) * line_height
    total_text_w = max(
        (font.getbbox(l)[2] - font.getbbox(l)[0] for l in lines),
        default=0,
    )

    ax, ay = _POSITION_MAP.get(text_position, (0.5, 1.0))

    # Anchor x/y in page coordinates
    if ax == 0.0:
        box_x = text_margin
    elif ax == 1.0:
        box_x = pw - text_margin - total_text_w
    else:
        box_x = (pw - total_text_w) // 2

    if ay == 0.0:
        box_y = text_margin
    elif ay == 1.0:
        box_y = ph - text_margin - total_text_h
    else:
        box_y = (ph - total_text_h) // 2

    # Shift to canvas coordinates
    cx = box_x + offset
    cy = box_y + offset

    # Optional text background
    if text_background:
        bg_color = tuple(text_background[:3])
        bg_alpha = text_background[3] if len(text_background) > 3 else 180
        pad = font_size // 3
        bg_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        bg_draw = ImageDraw.Draw(bg_layer)
        bg_draw.rectangle(
            [cx - pad, cy - pad, cx + total_text_w + pad, cy + total_text_h + pad],
            fill=(*bg_color, bg_alpha),
        )
        canvas.paste(Image.alpha_composite(canvas.convert("RGBA"), bg_layer).convert("RGB"))

    # Text layer with opacity
    text_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(text_layer)
    alpha = int(text_opacity * 255)
    color_with_alpha = (*text_color, alpha)

    for i, line in enumerate(lines):
        lw = font.getbbox(line)[2] - font.getbbox(line)[0]
        if ax == 0.5:
            lx = cx + (total_text_w - lw) // 2
        elif ax == 1.0:
            lx = cx + (total_text_w - lw)
        else:
            lx = cx
        draw.text((lx, cy + i * line_height), line, font=font, fill=color_with_alpha)

    base = canvas.convert("RGBA")
    merged = Image.alpha_composite(base, text_layer)
    canvas.paste(merged.convert("RGB"))


# ---------------------------------------------------------------------------
# Composer class
# ---------------------------------------------------------------------------

class Composer:
    def __init__(self, cfg: PageConfig):
        self.cfg = cfg
        self.page_px = _page_px(cfg.dpi)
        self.canvas_px = _canvas_px(cfg.dpi, cfg.bleed)
        self.offset = _bleed_offset(cfg.dpi, cfg.bleed)

    def _load_and_scale_image(self, path: str, target: Tuple[int, int]) -> Image.Image:
        img = Image.open(path)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        return img.resize(target, Image.LANCZOS)

    def render_image_only(self, page: Dict[str, Any]) -> Image.Image:
        canvas = Image.new("RGB", self.canvas_px, (255, 255, 255))
        img = self._load_and_scale_image(page["image"], self.canvas_px)
        canvas.paste(img, (0, 0))
        return canvas

    def render_image_with_text(self, page: Dict[str, Any]) -> Image.Image:
        canvas = self.render_image_only(page)
        if page.get("text"):
            _render_text_overlay(
                canvas=canvas,
                text=page["text"],
                font_path=page.get("font"),
                font_size=page.get("font_size", 24),
                text_color=tuple(page.get("text_color", [255, 255, 255])),
                text_opacity=page.get("text_opacity", 0.85),
                text_position=page.get("text_position", "bottom_center"),
                text_margin=page.get("text_margin", 40),
                text_box_width=page.get("text_box_width", 0.75),
                text_background=page.get("text_background"),
                page_size=self.page_px,
                offset=self.offset,
                font_default=self.cfg.font_default,
            )
        return canvas

    def render_cover(self, page: Dict[str, Any]) -> Image.Image:
        canvas = self.render_image_only(page)
        # Title
        if page.get("title"):
            _render_text_overlay(
                canvas=canvas,
                text=page["title"],
                font_path=page.get("font_title"),
                font_size=page.get("font_size_title", 48),
                text_color=tuple(page.get("text_color", [255, 255, 255])),
                text_opacity=page.get("text_opacity", 0.95),
                text_position=page.get("text_position", "bottom_center"),
                text_margin=page.get("text_margin", 60),
                text_box_width=0.85,
                text_background=None,
                page_size=self.page_px,
                offset=self.offset,
                font_default=self.cfg.font_default,
            )
        # Author below title
        if page.get("author"):
            author_margin = page.get("text_margin", 60) - page.get("font_size_title", 48) - 10
            _render_text_overlay(
                canvas=canvas,
                text=page["author"],
                font_path=page.get("font_subtitle", page.get("font_title")),
                font_size=page.get("font_size_subtitle", 24),
                text_color=tuple(page.get("text_color", [255, 255, 255])),
                text_opacity=page.get("text_opacity", 0.95),
                text_position="bottom_center",
                text_margin=max(10, author_margin),
                text_box_width=0.85,
                text_background=None,
                page_size=self.page_px,
                offset=self.offset,
                font_default=self.cfg.font_default,
            )
        return canvas

    def render_text_only(self, page: Dict[str, Any]) -> Image.Image:
        bg = tuple(page.get("background_color", [245, 240, 230]))
        canvas = Image.new("RGB", self.canvas_px, bg)
        if page.get("text"):
            _render_text_overlay(
                canvas=canvas,
                text=page["text"],
                font_path=page.get("font"),
                font_size=page.get("font_size", 24),
                text_color=tuple(page.get("text_color", [40, 30, 20])),
                text_opacity=1.0,
                text_position={
                    "top": "top_center",
                    "center": "center",
                    "bottom": "bottom_center",
                }.get(page.get("vertical_align", "center"), "center"),
                text_margin=page.get("margin", 60),
                text_box_width=0.80,
                text_background=None,
                page_size=self.page_px,
                offset=self.offset,
                font_default=self.cfg.font_default,
            )
        return canvas

    def render_spread(self, page: Dict[str, Any]) -> Tuple[Image.Image, Image.Image]:
        """Render a spread: returns (left_page, right_page)."""
        img = Image.open(page["image"])
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        # Scale to double-wide canvas
        double_w = self.canvas_px[0] * 2
        target = (double_w, self.canvas_px[1])
        img = img.resize(target, Image.LANCZOS)

        # Apply text overlay on full spread before splitting
        if page.get("text"):
            _render_text_overlay(
                canvas=img,
                text=page["text"],
                font_path=page.get("font"),
                font_size=page.get("font_size", 24),
                text_color=tuple(page.get("text_color", [255, 255, 255])),
                text_opacity=page.get("text_opacity", 0.85),
                text_position=page.get("text_position", "bottom_center"),
                text_margin=page.get("text_margin", 50),
                text_box_width=0.75,
                text_background=None,
                page_size=(double_w, self.canvas_px[1]),
                offset=0,
                font_default=self.cfg.font_default,
            )

        left = img.crop((0, 0, self.canvas_px[0], self.canvas_px[1]))
        right = img.crop((self.canvas_px[0], 0, double_w, self.canvas_px[1]))
        return left, right

    def render_page(self, page: Dict[str, Any]) -> Image.Image | Tuple[Image.Image, Image.Image]:
        t = page["type"]
        if t == "image_only":
            return self.render_image_only(page)
        elif t == "image_with_text":
            return self.render_image_with_text(page)
        elif t == "cover":
            return self.render_cover(page)
        elif t == "text_only":
            return self.render_text_only(page)
        elif t == "spread":
            return self.render_spread(page)
        else:
            raise ValueError(f"Unknown page type: {t!r}")
```

**Step 4: Run tests**

```bash
python -m pytest tests/test_composer.py -v
```
Expected: all tests PASS.

**Step 5: Commit**

```bash
git add composer.py tests/test_composer.py
git commit -m "feat: composer.py — Pillow page rasterization for all 5 page types"
```

---

## Task 4: `pdf_builder.py` — PDF assembly

**Files:**
- Create: `pdf_builder.py`
- Create: `tests/test_pdf_builder.py`

Assembles a list of rendered `Image` objects into a single PDF using ReportLab. In final mode, adds crop marks.

**Step 1: Write failing tests**

```python
# tests/test_pdf_builder.py
import os
import pytest
from PIL import Image
from pdf_builder import build_pdf

def test_build_pdf_draft_creates_file(tmp_path):
    pages = [Image.new("RGB", (1275, 1275), (200, 100, 50)) for _ in range(3)]
    out = tmp_path / "draft.pdf"
    build_pdf(pages, str(out), mode="draft", dpi=150, bleed=False)
    assert out.exists()
    assert out.stat().st_size > 1000  # non-empty PDF

def test_build_pdf_final_with_bleed_creates_file(tmp_path):
    pages = [Image.new("CMYK", (2620, 2620), (0, 0, 0, 0)) for _ in range(2)]
    out = tmp_path / "final.pdf"
    build_pdf(pages, str(out), mode="final", dpi=300, bleed=True)
    assert out.exists()
    assert out.stat().st_size > 1000
```

**Step 2: Run to confirm failure**

```bash
python -m pytest tests/test_pdf_builder.py -v
```
Expected: `ModuleNotFoundError: No module named 'pdf_builder'`

**Step 3: Implement `pdf_builder.py`**

```python
"""pdf_builder.py — ReportLab PDF assembly for book-editor."""
from __future__ import annotations
import io
import os
from typing import List

from PIL import Image
from reportlab.lib.units import mm, pt
from reportlab.pdfgen import canvas as rl_canvas


_PAGE_PT = 612.0          # 8.5" in points
_BLEED_MM = 3.0
_BLEED_PT = _BLEED_MM / 25.4 * 72   # ≈ 8.504 pt
_CANVAS_PT = _PAGE_PT + 2 * _BLEED_PT   # ≈ 629 pt


def _draw_crop_marks(c: rl_canvas.Canvas, bleed_pt: float, page_pt: float) -> None:
    """Draw 4 corner crop marks on the current page."""
    mark_len = 10  # pt
    gap = 2        # pt between trim edge and mark start
    b = bleed_pt
    p = page_pt

    c.setStrokeColorRGB(0, 0, 0)
    c.setLineWidth(0.25)

    corners = [
        # (trim_x, trim_y) for each corner in ReportLab coords (bottom-left origin)
        (b, b),           # bottom-left
        (b + p, b),       # bottom-right
        (b, b + p),       # top-left
        (b + p, b + p),   # top-right
    ]
    for tx, ty in corners:
        # horizontal mark
        hx0 = tx - b - gap - mark_len if tx == b else tx + b + gap
        hx1 = hx0 + mark_len if tx == b else tx + b + gap + mark_len
        # simpler: just draw outward from trim
        dx = -1 if tx == b else 1
        dy = -1 if ty == b else 1
        # horizontal
        c.line(tx + dx * (gap), ty, tx + dx * (gap + mark_len), ty)
        # vertical
        c.line(tx, ty + dy * (gap), tx, ty + dy * (gap + mark_len))


def build_pdf(
    pages: List[Image.Image],
    output_path: str,
    mode: str,
    dpi: int,
    bleed: bool,
) -> None:
    """Write a PDF from a list of PIL images.

    Args:
        pages: Rendered page images (RGB for draft, CMYK for final).
        output_path: Destination file path.
        mode: "draft" or "final".
        dpi: Resolution used to render the images.
        bleed: Whether images include bleed area.
    """
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    bleed_pt = _BLEED_PT if bleed else 0.0
    page_pt = _PAGE_PT
    canvas_pt = page_pt + 2 * bleed_pt

    c = rl_canvas.Canvas(output_path, pagesize=(canvas_pt, canvas_pt))
    c.setAuthor("book-editor")
    c.setTitle("Book")

    for img in pages:
        # Save image to in-memory buffer as JPEG (RGB) or TIFF (CMYK)
        buf = io.BytesIO()
        if img.mode == "CMYK":
            img.save(buf, format="TIFF", compression="tiff_lzw")
            buf.seek(0)
            c.drawInlineImage(Image.open(buf), 0, 0, width=canvas_pt, height=canvas_pt)
        else:
            img_rgb = img.convert("RGB")
            img_rgb.save(buf, format="JPEG", quality=92, dpi=(dpi, dpi))
            buf.seek(0)
            c.drawInlineImage(Image.open(buf), 0, 0, width=canvas_pt, height=canvas_pt)

        if mode == "final" and bleed:
            _draw_crop_marks(c, bleed_pt, page_pt)

        c.showPage()

    c.save()
```

**Step 4: Run tests**

```bash
python -m pytest tests/test_pdf_builder.py -v
```
Expected: both tests PASS.

**Step 5: Commit**

```bash
git add pdf_builder.py tests/test_pdf_builder.py
git commit -m "feat: pdf_builder.py — ReportLab PDF assembly with crop marks"
```

---

## Task 5: `build.py` — orchestration + validation

**Files:**
- Create: `build.py`
- Create: `tests/test_build.py`

Main entry point. Loads `book.yaml` + `config.yaml`, validates everything, renders all pages, calls `pdf_builder`.

**Step 1: Write failing tests**

```python
# tests/test_build.py
import pytest
import yaml
from pathlib import Path
from build import validate_book, BuildError

def test_validate_missing_front_cover():
    book = {"pages": [{"type": "image_only", "image": "images/p.tif"}]}
    with pytest.raises(BuildError, match="front cover"):
        validate_book(book, check_files=False)

def test_validate_invalid_page_type():
    book = {"pages": [
        {"type": "cover", "side": "front", "image": "images/c.tif"},
        {"type": "unicorn", "image": "images/p.tif"},
    ]}
    with pytest.raises(BuildError, match="Unknown page type"):
        validate_book(book, check_files=False)

def test_validate_opacity_out_of_range():
    book = {"pages": [
        {"type": "cover", "side": "front", "image": "images/c.tif"},
        {"type": "image_with_text", "image": "images/p.tif", "text": "hi", "text_opacity": 1.5},
    ]}
    with pytest.raises(BuildError, match="text_opacity"):
        validate_book(book, check_files=False)

def test_validate_color_out_of_range():
    book = {"pages": [
        {"type": "cover", "side": "front", "image": "images/c.tif"},
        {"type": "image_with_text", "image": "images/p.tif", "text": "hi", "text_color": [300, 0, 0]},
    ]}
    with pytest.raises(BuildError, match="text_color"):
        validate_book(book, check_files=False)

def test_validate_valid_book_passes():
    book = {"pages": [
        {"type": "cover", "side": "front", "image": "images/c.tif"},
        {"type": "image_only", "image": "images/p.tif"},
    ]}
    # Should not raise
    validate_book(book, check_files=False)
```

**Step 2: Run to confirm failure**

```bash
python -m pytest tests/test_build.py -v
```
Expected: `ModuleNotFoundError: No module named 'build'`

**Step 3: Implement `build.py`**

```python
"""build.py — main orchestration script for book-editor.

Usage:
    python build.py --mode draft
    python build.py --mode final
"""
from __future__ import annotations
import argparse
import os
import sys
from typing import Any, Dict, List

import yaml
from PIL import Image

from color import convert_image_to_cmyk, convert_image_to_srgb
from composer import Composer, PageConfig
from pdf_builder import build_pdf


# ---------------------------------------------------------------------------
# Error type
# ---------------------------------------------------------------------------

class BuildError(Exception):
    pass


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

_VALID_TYPES = {"cover", "image_with_text", "image_only", "text_only", "spread"}
_IMAGE_FIELDS = {"cover": "image", "image_with_text": "image", "image_only": "image", "spread": "image"}


def validate_book(book: Dict[str, Any], check_files: bool = True) -> None:
    pages = book.get("pages", [])

    # Must have exactly one front cover
    front_covers = [p for p in pages if p.get("type") == "cover" and p.get("side") == "front"]
    if len(front_covers) != 1:
        raise BuildError(f"Book must have exactly one front cover (found {len(front_covers)})")

    for i, page in enumerate(pages):
        label = f"Page {i + 1} (type={page.get('type')!r})"
        t = page.get("type")

        # Valid type
        if t not in _VALID_TYPES:
            raise BuildError(f"{label}: Unknown page type {t!r}. Valid: {_VALID_TYPES}")

        # Image file exists
        if check_files and t in _IMAGE_FIELDS:
            img_path = page.get("image")
            if not img_path:
                raise BuildError(f"{label}: Missing 'image' field")
            if not os.path.exists(img_path):
                raise BuildError(f"{label}: Image file not found: {img_path!r}")

        # Font files exist
        for font_field in ("font", "font_title", "font_subtitle"):
            if check_files and page.get(font_field):
                fp = page[font_field]
                if not os.path.exists(fp):
                    raise BuildError(f"{label}: Font file not found: {fp!r}")

        # Opacity range
        if "text_opacity" in page:
            v = page["text_opacity"]
            if not (0.0 <= v <= 1.0):
                raise BuildError(f"{label}: text_opacity must be 0.0–1.0, got {v}")

        # Color range
        for color_field in ("text_color", "background_color"):
            if color_field in page:
                for component in page[color_field]:
                    if not (0 <= component <= 255):
                        raise BuildError(
                            f"{label}: {color_field} component out of range [0, 255]: {page[color_field]}"
                        )

        # Spread aspect ratio
        if check_files and t == "spread" and page.get("image"):
            try:
                with Image.open(page["image"]) as img:
                    w, h = img.size
                    ratio = w / h
                    if not (1.8 <= ratio <= 2.2):
                        raise BuildError(
                            f"{label}: Spread image aspect ratio should be ~2:1, got {ratio:.2f} ({w}×{h})"
                        )
            except FileNotFoundError:
                pass  # Already caught above


# ---------------------------------------------------------------------------
# Build pipeline
# ---------------------------------------------------------------------------

def load_config(path: str = "config.yaml") -> Dict[str, Any]:
    with open(path) as f:
        return yaml.safe_load(f)


def load_book(path: str = "book.yaml") -> Dict[str, Any]:
    with open(path) as f:
        return yaml.safe_load(f)


def build(mode: str, book_path: str = "book.yaml", config_path: str = "config.yaml") -> str:
    cfg = load_config(config_path)
    book = load_book(book_path)

    print(f"[book-editor] Validating {book_path}...")
    validate_book(book, check_files=True)
    print("[book-editor] Validation passed.")

    mode_cfg = cfg[mode]
    dpi = mode_cfg["dpi"]
    bleed = (mode == "final")
    icc = cfg["final"].get("icc_profile") if mode == "final" else None
    font_default = cfg["defaults"]["font"]

    page_cfg = PageConfig(
        dpi=dpi,
        bleed=bleed,
        colorspace=mode_cfg["colorspace"],
        icc_profile=icc,
        font_default=font_default,
    )
    composer = Composer(page_cfg)

    rendered: List[Image.Image] = []
    pages = book.get("pages", [])
    total = len(pages)

    for i, page in enumerate(pages):
        print(f"[book-editor] Rendering page {i + 1}/{total} ({page['type']})...")
        result = composer.render_page(page)

        if isinstance(result, tuple):
            # spread → two pages
            left, right = result
            rendered.extend([left, right])
        else:
            rendered.append(result)

    # Color conversion for final mode
    if mode == "final":
        print("[book-editor] Converting to CMYK...")
        converted = []
        for img in rendered:
            converted.append(convert_image_to_cmyk(img, icc_profile=icc))
        rendered = converted

    os.makedirs(f"output/{mode}", exist_ok=True)
    out_path = f"output/{mode}/book_{mode}.pdf"

    print(f"[book-editor] Assembling PDF → {out_path}")
    build_pdf(rendered, out_path, mode=mode, dpi=dpi, bleed=bleed)
    print(f"[book-editor] Done! Output: {out_path}")
    return out_path


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Book Editor — PDF builder")
    parser.add_argument("--mode", choices=["draft", "final"], required=True)
    parser.add_argument("--book", default="book.yaml")
    parser.add_argument("--config", default="config.yaml")
    args = parser.parse_args()
    try:
        build(args.mode, book_path=args.book, config_path=args.config)
    except BuildError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
```

**Step 4: Run tests**

```bash
python -m pytest tests/test_build.py -v
```
Expected: all 5 tests PASS.

**Step 5: Commit**

```bash
git add build.py tests/test_build.py
git commit -m "feat: build.py — orchestration, YAML validation, full build pipeline"
```

---

## Task 6: End-to-end smoke test (no real images)

Verify the full pipeline runs with synthetic test images.

**Step 1: Run all tests**

```bash
python -m pytest tests/ -v
```
Expected: all tests PASS.

**Step 2: Create synthetic images for smoke test**

```bash
python - <<'EOF'
from PIL import Image
import os

os.makedirs("images", exist_ok=True)
os.makedirs("fonts", exist_ok=True)

# Cover and back cover
for name in ["cover", "back_cover"]:
    Image.new("RGB", (2550, 2550), (80, 120, 200)).save(f"images/{name}.tif")

# 27 page images
for i in range(1, 28):
    color = (i * 9 % 255, i * 5 % 255, i * 13 % 255)
    Image.new("RGB", (2550, 2550), color).save(f"images/page{i:02d}.tif")

print("Synthetic images created.")
EOF
```

**Step 3: Download a test font (or use any TTF available on the system)**

```bash
# Check if any font is already available
ls fonts/ 2>/dev/null || echo "fonts/ is empty"
# If empty, copy a system font for testing:
cp /usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf fonts/Lora-Regular.ttf 2>/dev/null || \
cp /usr/share/fonts/TTF/DejaVuSerif.ttf fonts/Lora-Regular.ttf 2>/dev/null || \
echo "Copy a .ttf font to fonts/Lora-Regular.ttf manually"
# Also create Bold and Italic symlinks if only one font available:
cp fonts/Lora-Regular.ttf fonts/Lora-Bold.ttf 2>/dev/null || true
cp fonts/Lora-Regular.ttf fonts/Lora-Italic.ttf 2>/dev/null || true
```

**Step 4: Run draft build**

```bash
python build.py --mode draft
```
Expected:
```
[book-editor] Validating book.yaml...
[book-editor] Validation passed.
[book-editor] Rendering page 1/29 (cover)...
...
[book-editor] Assembling PDF → output/draft/book_draft.pdf
[book-editor] Done! Output: output/draft/book_draft.pdf
```

**Step 5: Verify PDF exists and is non-empty**

```bash
ls -lh output/draft/book_draft.pdf
```
Expected: file size > 500 KB.

**Step 6: Commit**

```bash
git add .
git commit -m "test: smoke test passes — draft PDF generated from synthetic images"
```

---

## Summary

| Task | Files | Tests |
|------|-------|-------|
| 1. Scaffold | `requirements.txt`, `config.yaml`, `Makefile`, `book.yaml` | — |
| 2. color.py | `color.py` | `tests/test_color.py` (4 tests) |
| 3. composer.py | `composer.py` | `tests/test_composer.py` (5 tests) |
| 4. pdf_builder.py | `pdf_builder.py` | `tests/test_pdf_builder.py` (2 tests) |
| 5. build.py | `build.py` | `tests/test_build.py` (5 tests) |
| 6. Smoke test | synthetic images | full pipeline |

After Task 6 passes, the system is ready for real images and fonts.
