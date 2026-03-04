#!/usr/bin/env python3
"""
Generate book images using ComfyUI API (Stable Diffusion XL).
Usage:
  python generate_images.py              # Generate all pages
  python generate_images.py page01       # Generate specific page
  python generate_images.py --list       # List configured pages
"""

import json
import sys
import time
import yaml
import urllib.request
import urllib.error
from pathlib import Path

CONFIG_FILE = "image_gen.yaml"
COMFYUI_URL = None


def load_config():
    with open(CONFIG_FILE) as f:
        return yaml.safe_load(f)


def get_trained_characters(models_dir: str = "models") -> dict[str, str]:
    """Return dict of character_id -> lora_path for all trained LoRAs in models dir."""
    models_path = Path(models_dir)
    if not models_path.is_dir():
        return {}
    characters = {}
    for f in models_path.glob("*.safetensors"):
        char_id = f.stem  # e.g., "JuanJose" from "JuanJose.safetensors"
        characters[char_id.lower()] = char_id
    return characters


def check_comfyui(host, port):
    url = f"http://{host}:{port}/system_stats"
    try:
        urllib.request.urlopen(url, timeout=3)
        return True
    except Exception:
        return False


def detect_characters(prompt: str, trained_chars: dict[str, str]) -> list[str]:
    """Detect which trained characters are mentioned in the prompt."""
    prompt_lower = prompt.lower()
    found = []
    for name, char_id in trained_chars.items():
        if name in prompt_lower and char_id not in found:
            found.append(char_id)
    return found


def get_lora_path(char_id: str, models_dir: str = "models") -> str | None:
    """Return the path to a trained LoRA file if it exists."""
    lora_path = Path(models_dir) / f"{char_id}.safetensors"
    if lora_path.exists():
        return str(lora_path)
    return None


def build_workflow(config, page_key, page_cfg, detected_chars: list[str] | None = None):
    defaults = config["defaults"]
    style = config.get("style_prompt", "")
    negative = config.get("negative_prompt", "")

    prompt_text = page_cfg.get("prompt", "") + ", " + style
    width = page_cfg.get("width", defaults["width"])
    height = page_cfg.get("height", defaults["height"])
    steps = page_cfg.get("steps", defaults["steps"])
    cfg = page_cfg.get("cfg_scale", defaults["cfg_scale"])
    seed = page_cfg.get("seed", defaults.get("seed", -1))
    if seed == -1:
        import random

        seed = random.randint(0, 2**31)

    model = config["comfyui"]["model"]

    # Determine characters to use (from detection or explicit config)
    char_loras = []
    if detected_chars:
        models_dir = config.get("models", {}).get("directory", "models")
        for char_id in detected_chars:
            lora_path = get_lora_path(char_id, models_dir)
            if lora_path:
                char_loras.append((char_id, lora_path))

    # Build workflow
    workflow = {}

    # Node 1: Checkpoint loader (base model)
    workflow["1"] = {
        "class_type": "CheckpointLoaderSimple",
        "inputs": {"ckpt_name": model},
    }

    # Track model output for chaining
    current_model = ["1", 0]
    current_clip = ["1", 1]

    # Add LoRA loaders for each trained character
    lora_node_id = 10
    for char_id, lora_path in char_loras:
        lora_filename = Path(lora_path).name
        workflow[str(lora_node_id)] = {
            "class_type": "LoraLoader",
            "inputs": {
                "model": current_model,
                "clip": current_clip,
                "lora_name": lora_filename,
                "strength_model": 1.0,
                "strength_clip": 1.0,
            },
        }
        # Update model/clip references for next LoRA in chain
        current_model = [str(lora_node_id), 0]
        current_clip = [str(lora_node_id), 1]
        lora_node_id += 1

    # Node 2: CLIP text encode (positive prompt)
    workflow["2"] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": prompt_text.strip(), "clip": current_clip},
    }

    # Node 3: CLIP text encode (negative prompt)
    workflow["3"] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": negative.strip(), "clip": current_clip},
    }

    # Node 4: Empty latent image
    workflow["4"] = {
        "class_type": "EmptyLatentImage",
        "inputs": {"width": width, "height": height, "batch_size": 1},
    }

    # Node 5: KSampler
    workflow["5"] = {
        "class_type": "KSampler",
        "inputs": {
            "model": current_model,
            "positive": ["2", 0],
            "negative": ["3", 0],
            "latent_image": ["4", 0],
            "seed": seed,
            "steps": steps,
            "cfg": cfg,
            "sampler_name": defaults.get("sampler", "dpmpp_2m"),
            "scheduler": defaults.get("scheduler", "karras"),
            "denoise": 1.0,
        },
    }

    # Node 6: VAE decode
    workflow["6"] = {
        "class_type": "VAEDecode",
        "inputs": {"samples": ["5", 0], "vae": ["1", 2]},
    }

    # Node 7: Save image (Juggernaut XL produces better anatomy by default)
    workflow["7"] = {
        "class_type": "SaveImage",
        "inputs": {"images": ["6", 0], "filename_prefix": f"book_{page_key}"},
    }

    return workflow


def queue_prompt(host, port, workflow):
    url = f"http://{host}:{port}/prompt"
    data = json.dumps({"prompt": workflow}).encode()
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def wait_for_completion(host, port, prompt_id, timeout=300):
    url = f"http://{host}:{port}/history/{prompt_id}"
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(url) as resp:
                history = json.loads(resp.read())
                if prompt_id in history:
                    return history[prompt_id]
        except Exception:
            pass
        time.sleep(2)
    raise TimeoutError(f"Generation timed out after {timeout}s")


def save_output(host, port, result, output_dir, page_key, fmt):
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)

    outputs = result.get("outputs", {})
    for node_id, node_output in outputs.items():
        if "images" in node_output:
            for img in node_output["images"]:
                filename = img["filename"]
                subfolder = img.get("subfolder", "")
                url = f"http://{host}:{port}/view?filename={filename}&subfolder={subfolder}&type=output"
                out_path = output_dir / f"{page_key}.{fmt}"
                urllib.request.urlretrieve(url, out_path)
                print(f"  Saved: {out_path}")
                return str(out_path)
    return None


def main():
    config = load_config()
    host = config["comfyui"]["host"]
    port = config["comfyui"]["port"]
    pages = config.get("pages", {})
    output_dir = config["output"]["directory"]
    fmt = config["output"]["format"]

    # Handle flags
    if "--list" in sys.argv:
        print("Configured pages:")
        for key in pages:
            print(f"  {key}: {pages[key].get('prompt', '')[:60]}...")
        return

    # Determine which pages to generate
    targets = [a for a in sys.argv[1:] if not a.startswith("--")]
    if targets:
        pages = {k: v for k, v in pages.items() if k in targets}
        if not pages:
            print(f"No matching pages found for: {targets}")
            sys.exit(1)

    # Check ComfyUI is running
    if not check_comfyui(host, port):
        print(f"ERROR: ComfyUI is not running at {host}:{port}")
        print(f"Start it with: ~/ComfyUI/start.sh")
        sys.exit(1)

    # Discover trained character LoRAs
    models_dir = config.get("models", {}).get("directory", "models")
    trained_chars = get_trained_characters(models_dir)
    if trained_chars:
        print(f"Found trained characters: {', '.join(trained_chars.values())}")
    else:
        print(f"No trained LoRAs found in {models_dir}/ (will use base model only)")

    print(f"\nGenerating {len(pages)} image(s)...")
    for page_key, page_cfg in pages.items():
        prompt = page_cfg.get("prompt", "")
        print(f"\n[{page_key}] {prompt[:60]}...")

        # Detect characters in prompt and load their LoRAs if trained
        detected_chars = detect_characters(prompt, trained_chars)
        if detected_chars:
            loaded = []
            for char_id in detected_chars:
                if get_lora_path(char_id, models_dir):
                    loaded.append(char_id)
            if loaded:
                print(f"  Using trained LoRAs: {', '.join(loaded)}")

        workflow = build_workflow(config, page_key, page_cfg, detected_chars)
        result = queue_prompt(host, port, workflow)
        prompt_id = result["prompt_id"]
        print(f"  Queued: {prompt_id}")
        history = wait_for_completion(host, port, prompt_id)
        path = save_output(host, port, history, output_dir, page_key, fmt)
        if path:
            print(f"  Done: {path}")
        else:
            print(f"  WARNING: No output found for {page_key}")

    print("\nAll images generated.")


if __name__ == "__main__":
    main()
