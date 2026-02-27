.PHONY: draft final clean

draft:
	python build.py --mode draft

final:
	python build.py --mode final

clean:
	rm -f output/draft/*.pdf output/final/*.pdf
