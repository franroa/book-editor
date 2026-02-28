.PHONY: draft final clean

draft:
	.venv/bin/python build.py --mode draft

final:
	.venv/bin/python build.py --mode final

clean:
	rm -f output/draft/*.pdf output/final/*.pdf
