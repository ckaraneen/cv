# One command builds everything:  make
#   cv.pdf          the CV with logos
#   cv-nologos.pdf  the same CV, text only
#   index.html      the web version (collapsible sections), generated from cv.tex
LATEX = pdflatex -interaction=nonstopmode -halt-on-error -output-directory=build

all: cv.pdf cv-nologos.pdf index.html

cv.pdf: cv.tex $(wildcard icons/*)
	mkdir -p build
	$(LATEX) cv >/dev/null && $(LATEX) cv >/dev/null
	cp build/cv.pdf $@

cv-nologos.pdf: cv.tex
	mkdir -p build
	$(LATEX) -jobname=cv-nologos "\def\nologos{}\input{cv}" >/dev/null && $(LATEX) -jobname=cv-nologos "\def\nologos{}\input{cv}" >/dev/null
	cp build/cv-nologos.pdf $@

index.html: cv.tex build_html.py $(wildcard icons/*) $(wildcard icons/fa/*) $(wildcard fonts/*)
	python3 build_html.py

clean:
	rm -rf build

.PHONY: all clean
