.PHONY: draft final clean train generate generate-auto pipeline

draft:
	.venv/bin/python build.py --mode draft

final:
	.venv/bin/python build.py --mode final

clean:
	rm -f output/draft/*.pdf output/final/*.pdf

# AI image pipeline
train: ## Train LoRA models for all characters
	.venv/bin/python train.py

generate: ## Generate page images from book.yaml prompts
	.venv/bin/python generate.py

generate-auto: ## Generate page images, auto-creating missing prompts via LLM (uses prev text)
	.venv/bin/python generate.py --auto-prompt --use-prev-text --force

# Full pipeline: train → generate → draft
pipeline: train generate draft
