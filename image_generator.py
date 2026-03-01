"""image_generator.py — generate page images via SDXL + diffusers LoRA."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from prompt_builder import build_prompt, PromptError


class GenerationError(Exception):
    pass


def output_path_for_page(page: Dict[str, Any]) -> Optional[Path]:
    """Return the output image path for a page, or None if the page has no image field."""
    img = page.get("image")
    return Path(img) if img else None


class ImageGenerator:
    """Generates images for book pages using SDXL + LoRA via diffusers."""

    def __init__(self, config: Dict[str, Any], models_dir: str | Path = "models"):
        self.config = config
        self.models_dir = Path(models_dir)
        self._pipeline = None  # lazy-loaded on first generate() call

    def _load_pipeline(self) -> Any:
        """Lazy-load the SDXL pipeline (expensive: ~10 seconds, ~6 GB VRAM)."""
        try:
            import torch
            from diffusers import StableDiffusionXLPipeline
        except ImportError:
            raise GenerationError(
                "diffusers/torch not installed. Run: pip install diffusers transformers accelerate torch"
            )

        gen_cfg = self.config["generation"]
        pipe = StableDiffusionXLPipeline.from_pretrained(
            gen_cfg["model"],
            torch_dtype=torch.float16,
            use_safetensors=True,
        )
        device = "cuda" if torch.cuda.is_available() else "cpu"
        pipe = pipe.to(device)
        return pipe

    def _load_lora_for_characters(self, pipeline: Any, char_names: list[str]) -> None:
        """Load LoRA weights for the listed characters into the pipeline."""
        for char_name in char_names:
            lora_path = self.models_dir / f"{char_name}.safetensors"
            if not lora_path.exists():
                raise GenerationError(
                    f"LoRA not found for character '{char_name}': '{lora_path}'. "
                    f"Run train.py first."
                )
            pipeline.load_lora_weights(str(lora_path), adapter_name=char_name)

        if char_names:
            pipeline.set_adapters(char_names)

    def _run_pipeline(
        self, prompt: str, negative_prompt: str, page: Dict[str, Any]
    ) -> Any:
        """Run the diffusers pipeline and return a PIL Image."""
        import torch

        if self._pipeline is None:
            self._pipeline = self._load_pipeline()

        char_names = page.get("characters", [])
        self._load_lora_for_characters(self._pipeline, char_names)

        gen_cfg = self.config["generation"]
        generator = torch.Generator().manual_seed(gen_cfg["seed"])
        result = self._pipeline(
            prompt=prompt,
            negative_prompt=negative_prompt,
            num_inference_steps=gen_cfg["steps"],
            guidance_scale=gen_cfg["cfg_scale"],
            width=gen_cfg["width"],
            height=gen_cfg["height"],
            generator=generator,
        )
        return result.images[0]

    def generate(self, page: Dict[str, Any]) -> str:
        """Generate the image for a page.

        Returns:
            'skipped' — output image already exists
            'ok'      — image generated and saved

        Raises:
            GenerationError: if no image path on page, LoRA missing, or pipeline fails.
        """
        out_path = output_path_for_page(page)
        if out_path is None:
            raise GenerationError(
                f"Page type '{page.get('type')}' has no image path — "
                f"generation skipped (no image field). "
                f"Only image_only, image_with_text, spread, and cover pages are generated."
            )

        # Idempotent: skip if already generated
        if out_path.exists():
            return "skipped"

        try:
            prompt = build_prompt(page, self.config)
        except PromptError as e:
            raise GenerationError(str(e)) from e

        negative_prompt = self.config.get("negative_prompt", "")
        image = self._run_pipeline(prompt, negative_prompt, page)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        image.save(str(out_path))
        return "ok"
