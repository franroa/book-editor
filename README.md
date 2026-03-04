# Book Editor — AI Image Pipeline

Automated book layout system for 8.5" x 8.5" illustrated children's books with AI-generated images.

## Pipeline Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│  1. TRAIN         2. GENERATE           3. BUILD                    │
│  ─────────        ───────────           ─────────                   │
│  Reference     →  Page prompts       →  Compose pages               │
│  images           + LoRA weights        + text overlay              │
│  ↓                ↓                     ↓                           │
│  LoRA model       AI images             PDF (draft/final)           │
│  (.safetensors)   (1024×1024)           (150/300 dpi)               │
└─────────────────────────────────────────────────────────────────────┘
```

## Quick Start

```bash
# Full pipeline: train characters → generate images → build draft PDF
make pipeline

# Or step by step:
make train      # Train LoRA for characters defined in config.yaml
make generate   # Generate images from book.yaml prompts
make draft      # Build 150 dpi preview PDF
make final      # Build 300 dpi CMYK print-ready PDF
```

## Step 1: Train Character LoRAs

Place 10-20 reference images per character in `characters/<name>/`:

```
characters/
├── juan-jose/
│   ├── photo1.jpg
│   ├── photo2.jpg
│   └── ...
└── sonic/
    └── ...
```

Define characters in `config.yaml`:

```yaml
characters:
  juan-jose:
    trigger_word: juanjose_boy
    description: >
      A cheerful 6-year-old Latino boy with short dark hair...
```

Run training:

```bash
make train                              # all characters
python train.py --characters juan-jose  # specific character
python train.py --dry-run               # validate only
```

Output: `models/<name>.safetensors`

## Step 2: Generate Page Images

Add `image_prompt` and `characters` to pages in `book.yaml`:

```yaml
pages:
  - type: image_with_text
    image: images/page01.png
    image_prompt: "A boy standing at the edge of a forest at sunset"
    characters: [juan-jose]
    text: "Once upon a time..."
```

Run generation:

```bash
make generate                     # pages with image_prompt only
make generate-auto                # auto-generate missing prompts via LLM
python generate.py --book custom.yaml
```

### Auto-Prompt Mode

With `--auto-prompt`, the LLM generates image prompts from page text:

```yaml
prompt_generation:
  provider: openai     # or: ollama
  model: gpt-4o-mini
  ollama_model: llama3
  ollama_url: http://localhost:11434
```

Set `OPENAI_API_KEY` for OpenAI, or run Ollama locally.

## Step 3: Build PDF

```bash
make draft   # Fast preview (sRGB, 150 dpi)
make final   # Print-ready (CMYK, 300 dpi, bleed, crop marks)
```

## Configuration Reference

### `config.yaml` — Generation Settings

| Section | Key | Description |
|---------|-----|-------------|
| `image_style` | — | Appended to all prompts (style consistency) |
| `negative_prompt` | — | What to avoid in generated images |
| `training.*` | — | LoRA training hyperparameters |
| `generation.*` | — | SDXL inference settings |

### `book.yaml` — Page Definition

| Field | Required | Description |
|-------|----------|-------------|
| `image` | yes | Output path for generated image |
| `image_prompt` | no* | Prompt for image generation |
| `characters` | no | List of character names (loads their LoRAs) |
| `text` | no | Text overlay on final page |

*Required unless using `--auto-prompt`

## CLI Options

### train.py

```
--characters NAME [NAME...]   Train specific characters only
--config PATH                 Config file (default: config.yaml)
--models-dir PATH             Output directory (default: models/)
--dry-run                     Validate without training
```

### generate.py

```
--book PATH         Book file (default: book.yaml)
--config PATH       Config file (default: config.yaml)
--models-dir PATH   LoRA models directory (default: models/)
--auto-prompt       Generate missing prompts via LLM
```

### build.py

```
--mode {draft,final}   Output quality (default: draft)
```

## Requirements

```bash
pip install -r requirements.txt

# For AI generation:
pip install diffusers transformers accelerate torch

# For training:
git submodule update --init --recursive  # kohya_ss
pip install tomli-w
```

## File Structure

```
book-editor/
├── config.yaml          # Global settings + character definitions
├── book.yaml            # Page-by-page book definition
├── characters/          # Reference images for LoRA training
├── models/              # Trained LoRA files (.safetensors)
├── images/              # Generated/source images
├── fonts/               # Typography files
└── output/
    ├── draft/           # Preview PDFs
    └── final/           # Print-ready PDFs
```
