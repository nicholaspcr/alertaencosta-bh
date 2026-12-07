PY ?= .venv/bin/python

.PHONY: instalar testes ingestao treino publicar pagina comparacao estimar site lote bairros

instalar:
	python3.13 -m venv .venv
	$(PY) -m pip install -r requirements-dev.txt

testes:
	$(PY) -m pytest -q --cov=alertaencosta --cov-report=term-missing

bairros:
	$(PY) -m alertaencosta.bairros $(BAIRROS) $(REGIONAIS)

ingestao:
	$(PY) -m alertaencosta.ingestao_chuva

treino:
	$(PY) -m alertaencosta.treino

publicar:
	$(PY) -m alertaencosta.publicar $(VERSAO)

pagina:
	$(PY) -m alertaencosta.publicar --pagina

comparacao:
	$(PY) -m alertaencosta.comparacao_inmet $(ARQUIVOS)

estimar:
	$(PY) -m alertaencosta.estimar --saida site/estimativas.json

lote:
	$(PY) -m alertaencosta.carga_lote $(ARQUIVO)

site:
	$(PY) -m http.server 8000 --directory site
