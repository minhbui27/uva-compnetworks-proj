main.pdf: main.tex refs.bib
	pdflatex -interaction=nonstopmode main >/dev/null || true
	bibtex main
	pdflatex -interaction=nonstopmode main >/dev/null || true
	pdflatex -interaction=nonstopmode main | grep -E "Warning|Error|Output written" || true
clean:
	rm -f main.aux main.bbl main.blg main.log main.out
