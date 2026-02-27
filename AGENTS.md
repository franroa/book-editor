# AGENTS.md — Book Editor

Sistema de maquetación automatizada para libros ilustrados de **8.5" × 8.5"**.
Genera dos versiones desde la misma fuente: **draft** (baja resolución, vista rápida) y **final** (CMYK, 300 dpi, sangrado, listo para imprenta).

---

## Resumen del proyecto

| Parámetro | Valor |
|-----------|-------|
| Tamaño del libro | 8.5" × 8.5" (216 × 216 mm) |
| Sangrado (bleed) | 3 mm por lado → área total con sangrado: 222 × 222 mm |
| Resolución draft | 150 dpi — para revisión rápida de cambios |
| Resolución final | 300 dpi — para envío a imprenta |
| Espacio de color final | CMYK, perfil ICC FOGRA39 (estándar Europa offset) |
| Espacio de color draft | sRGB |
| Marcas de corte | Solo en versión final |
| Stack tecnológico | Python 3.11+, Pillow, ReportLab, colorspacious |

---

## Estructura del repositorio

```
book-editor/
├── AGENTS.md              ← Este archivo
├── book.yaml              ← Definición completa del libro página a página
├── config.yaml            ← Constantes globales (tamaños, colores, fuentes por defecto)
├── images/                ← Imágenes de entrada (TIFF o JPG de alta resolución)
│   ├── cover.tif
│   ├── page01.tif
│   └── ...
├── fonts/                 ← Tipografías del libro (.ttf / .otf)
│   ├── Lora-Regular.ttf
│   ├── Lora-Bold.ttf
│   └── Lora-Italic.ttf
├── output/
│   ├── draft/             ← PDFs de revisión (sRGB, 150 dpi)
│   │   └── book_draft.pdf
│   └── final/             ← PDFs de imprenta (CMYK, 300 dpi, con sangrado)
│       └── book_final.pdf
├── build.py               ← Script principal de construcción
├── composer.py            ← Lógica de composición de páginas (Pillow)
├── pdf_builder.py         ← Ensambla el PDF final con ReportLab
├── color.py               ← Conversión sRGB → CMYK, gestión de perfiles ICC
├── requirements.txt       ← Dependencias Python
└── Makefile               ← Atajos: make draft, make final, make clean
```

---

## Formato del archivo `book.yaml`

El libro se define completamente en `book.yaml`. Cada entrada es una página o un spread.

### Tipos de página

#### 1. Portada / Contraportada (`cover`)
```yaml
- type: cover
  side: front              # front | back
  image: images/cover.tif
  title: "Nombre del Libro"
  subtitle: "Subtítulo opcional"
  author: "Nombre Autor"
  font_title: fonts/Lora-Bold.ttf
  font_size_title: 48
  font_subtitle: fonts/Lora-Regular.ttf
  font_size_subtitle: 24
  text_color: [255, 255, 255]
  text_opacity: 0.95
```

#### 2. Imagen con texto superpuesto (`image_with_text`)
```yaml
- type: image_with_text
  image: images/page01.tif
  text: "Había una vez un pequeño conejo\nque vivía al borde del bosque."
  font: fonts/Lora-Regular.ttf
  font_size: 24
  text_color: [255, 255, 255]     # RGB; se convierte a CMYK automáticamente en final
  text_opacity: 0.85              # 0.0 transparente — 1.0 sólido
  text_position: bottom_center    # Opciones: top_left, top_center, top_right,
                                  #           center_left, center, center_right,
                                  #           bottom_left, bottom_center, bottom_right
  text_margin: 40                 # Margen en puntos desde el borde de la página
  text_box_width: 0.75            # Ancho del bloque de texto como fracción del ancho de página
  text_background: null           # null | color RGBA, p.ej. [0, 0, 0, 120]
```

#### 3. Imagen sola (`image_only`)
```yaml
- type: image_only
  image: images/page02.tif
```

#### 4. Texto solo (`text_only`)
```yaml
- type: text_only
  text: "Era una mañana de otoño..."
  font: fonts/Lora-Regular.ttf
  font_size: 20
  text_color: [40, 30, 20]
  background_color: [245, 240, 230]   # Color de fondo de la página
  text_align: center                   # left | center | right | justify
  vertical_align: center               # top | center | bottom
  margin: 60                           # Margen interior en puntos
```

#### 5. Doble página / Spread (`spread`)
La imagen (o el texto) ocupa las dos páginas contiguas. El programa la divide por el centro.
```yaml
- type: spread
  image: images/spread01.tif          # Imagen horizontal de 2 × 8.5" de ancho
  text: "Texto opcional sobre el spread"
  font: fonts/Lora-Italic.ttf
  font_size: 22
  text_color: [255, 255, 255]
  text_opacity: 0.80
  text_position: bottom_center
  text_margin: 50
```

### Ejemplo completo de `book.yaml`
```yaml
title: "El Bosque de Luna"
author: "Fran García"
isbn: "978-x-xxxx-xxxx-x"         # opcional, aparece en contraportada
pages:

  - type: cover
    side: front
    image: images/cover.tif
    title: "El Bosque de Luna"
    author: "Fran García"
    font_title: fonts/Lora-Bold.ttf
    font_size_title: 52
    text_color: [255, 252, 240]
    text_opacity: 0.95
    text_position: bottom_center
    text_margin: 60

  - type: image_with_text
    image: images/page01.tif
    text: "Había una vez un pequeño conejo\nque vivía al borde del bosque."
    font: fonts/Lora-Regular.ttf
    font_size: 26
    text_color: [255, 255, 255]
    text_opacity: 0.85
    text_position: bottom_center
    text_margin: 48

  - type: image_only
    image: images/page02.tif

  - type: spread
    image: images/spread01.tif
    text: "Y el bosque entero brilló bajo la luz de la luna."
    font: fonts/Lora-Italic.ttf
    font_size: 28
    text_color: [240, 236, 210]
    text_opacity: 0.90
    text_position: bottom_center
    text_margin: 55

  - type: text_only
    text: "FIN"
    font: fonts/Lora-Bold.ttf
    font_size: 48
    text_color: [60, 40, 20]
    background_color: [245, 240, 228]
    text_align: center
    vertical_align: center

  - type: cover
    side: back
    image: images/back_cover.tif
```

---

## Comandos de construcción

```bash
# Instalar dependencias (primera vez)
pip install -r requirements.txt

# Generar draft (rápido, sRGB, 150 dpi) — para revisar cambios
make draft
# equivalente: python build.py --mode draft

# Generar final (lento, CMYK, 300 dpi, sangrado, marcas de corte) — para imprenta
make final
# equivalente: python build.py --mode final

# Limpiar outputs
make clean
```

---

## Especificaciones técnicas de impresión

### Tamaños y márgenes

| Concepto | Valor |
|----------|-------|
| Tamaño acabado | 8.5" × 8.5" = 612 pt × 612 pt |
| Sangrado (bleed) | 3 mm = ~8.5 pt por lado |
| Área total con sangrado | 628 pt × 628 pt |
| Margen seguro interior | 10 mm desde el borde acabado = ~28.3 pt |
| Resolución imágenes entrada | Mínimo 300 dpi al tamaño de uso (ideal: 400 dpi) |

### Color

- **Draft:** sRGB, sin conversión de color
- **Final:** Conversión sRGB → CMYK usando perfil ICC FOGRA39 (`ISOcoated_v2_300_eci.icc`)
- Las imágenes TIFF con perfil ICC embebido se respetan; las sin perfil se asumen sRGB
- Negro de texto: CMYK `(0, 0, 0, 100)` — negro puro para texto pequeño
- Negros profundos para fondos grandes: `(60, 40, 40, 100)` — rich black

### Fuentes

- Se incrustan en el PDF final (embebidas, no como contornos)
- Tamaño mínimo recomendado: 10 pt para texto de lectura
- El script soporta `.ttf` y `.otf`

---

## Guía de trabajo para el agente

### Flujo de trabajo principal

1. El usuario proporciona:
   - `book.yaml` con la estructura de páginas
   - Carpeta `images/` con los archivos de imagen
   - Carpeta `fonts/` con las tipografías

2. El agente ejecuta `make draft` para verificación visual rápida

3. El usuario revisa `output/draft/book_draft.pdf` y ajusta `book.yaml`

4. Cuando el libro está aprobado, ejecutar `make final` para el PDF de imprenta

### Reglas para el agente

- **NUNCA modificar las imágenes originales en `images/`** — solo leer, nunca escribir
- **Siempre generar el draft primero** antes de lanzar el proceso final (el final puede tardar varios minutos)
- **Validar el `book.yaml` antes de procesar** — reportar errores de configuración con página y campo específico
- Si una imagen no existe, **detener el proceso y reportar** qué archivo falta
- Los spreads requieren imágenes con **relación de aspecto 2:1** — validar antes de procesar
- Las imágenes de portada requieren el sangrado incluido — recordar al usuario que la imagen debe tener 222 × 222 mm a 300 dpi = **2622 × 2622 px** (con sangrado), o **2480 × 2480 px** (sin sangrado, el programa añade el sangrado)

### Validaciones obligatorias antes de generar

- [ ] Todos los archivos de imagen referenciados en `book.yaml` existen en `images/`
- [ ] Todas las fuentes referenciadas existen en `fonts/`
- [ ] Las imágenes de spread tienen relación de aspecto ≈ 2:1
- [ ] Los valores de `text_opacity` están entre 0.0 y 1.0
- [ ] Los colores RGB están en el rango [0, 255]
- [ ] Los tipos de página son válidos: `cover`, `image_with_text`, `image_only`, `text_only`, `spread`
- [ ] Existe exactamente un `cover` con `side: front`

---

## Dependencias (`requirements.txt`)

```
Pillow>=10.0.0
reportlab>=4.0.0
colorspacious>=1.1.2
PyYAML>=6.0
```

Instalar perfil ICC FOGRA39:
```bash
# Descargar ISOcoated_v2_300_eci.icc y colocarlo en:
mkdir -p icc
# Descargar desde: https://www.eci.org/en/downloads
# Archivo: ISOcoated_v2_300_eci.icc → icc/ISOcoated_v2_300_eci.icc
```

---

## Decisiones de diseño

| Decisión | Justificación |
|----------|---------------|
| Python + Pillow + ReportLab | Máximo control sobre píxeles, color CMYK nativo en ReportLab, sin postproceso externo |
| YAML como formato de entrada | Legible para no-programadores, fácil de editar manualmente |
| Dos modos (draft / final) | El modo draft permite iteración rápida sin esperar el proceso CMYK |
| Spreads como tipo propio | Las dobles páginas requieren tratamiento especial en imposición y división central |
| ICC FOGRA39 | Estándar europeo para impresión offset en papel couché — máxima compatibilidad con imprentas |
| Texto con opacidad | Permite texto legible sin bloquear la imagen de fondo — característica central del álbum infantil |
