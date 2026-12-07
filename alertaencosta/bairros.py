"""Tabela bairro → regional para a busca da página (site/bairros.json).

Cruza os polígonos de "Bairro Popular" com os de "Região Administrativa" (2022, nove
regionais, as mesmas das vistorias), ambos do Portal de Dados Abertos da PBH. Os arquivos
são baixados à mão, como os lotes da URBEL:

    python -m alertaencosta.bairros bairro_popular.csv regional_2022.csv

Para cada bairro, sorteia pontos numa grade dentro do polígono e conta em qual regional
cada ponto cai. Entram as regionais com pelo menos 20% da área do bairro, a maior primeiro.
O arquivo só serve para escolher a regional: a página não mostra nada por bairro (RNF14).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np

from alertaencosta import config

ARQUIVO_SAIDA = config.DIR_SITE / "bairros.json"
PARTE_MINIMA = 0.2
LADO_GRADE = 12

Anel = np.ndarray  # (n, 2), fechado ou não


def aneis_wkt(wkt: str) -> list[Anel]:
    """Todos os anéis de um POLYGON ou MULTIPOLYGON em WKT (externos e buracos)."""
    aneis = []
    for trecho in re.findall(r"\(([^()]+)\)", wkt):
        pontos = [tuple(map(float, par.split())) for par in trecho.split(",")]
        if len(pontos) >= 3:
            aneis.append(np.array(pontos))
    return aneis


def dentro(px: np.ndarray, py: np.ndarray, aneis: list[Anel]) -> np.ndarray:
    """Ponto no polígono por paridade de cruzamentos; buracos e partes separadas incluídos."""
    resultado = np.zeros(px.shape, dtype=bool)
    for anel in aneis:
        x1, y1 = anel[:, 0], anel[:, 1]
        x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
        cruza = (y1 > py[:, None]) != (y2 > py[:, None])
        with np.errstate(divide="ignore", invalid="ignore"):
            x_corte = (x2 - x1) * (py[:, None] - y1) / (y2 - y1) + x1
        resultado ^= (np.count_nonzero(cruza & (px[:, None] < x_corte), axis=1) % 2).astype(bool)
    return resultado


def caixa(aneis: list[Anel]) -> tuple[float, float, float, float]:
    tudo = np.vstack(aneis)
    return tudo[:, 0].min(), tudo[:, 1].min(), tudo[:, 0].max(), tudo[:, 1].max()


def pontos_internos(aneis: list[Anel]) -> tuple[np.ndarray, np.ndarray]:
    x0, y0, x1, y1 = caixa(aneis)
    passo_x, passo_y = (x1 - x0) / LADO_GRADE, (y1 - y0) / LADO_GRADE
    gx, gy = np.meshgrid(x0 + passo_x * (np.arange(LADO_GRADE) + 0.5),
                         y0 + passo_y * (np.arange(LADO_GRADE) + 0.5))
    px, py = gx.ravel(), gy.ravel()
    ok = dentro(px, py, aneis)
    if not ok.any():  # bairro muito estreito: usa os vértices
        tudo = np.vstack(aneis)
        return tudo[:, 0], tudo[:, 1]
    return px[ok], py[ok]


def regionais_do_bairro(aneis: list[Anel], regionais: dict[str, list[Anel]]) -> list[str]:
    px, py = pontos_internos(aneis)
    bx0, by0, bx1, by1 = caixa(aneis)
    contagem = {}
    for nome, aneis_reg in regionais.items():
        rx0, ry0, rx1, ry1 = caixa(aneis_reg)
        if bx1 < rx0 or bx0 > rx1 or by1 < ry0 or by0 > ry1:
            continue
        n = int(dentro(px, py, aneis_reg).sum())
        if n:
            contagem[nome] = n
    total = sum(contagem.values())
    if not total:
        return []
    return [nome for nome, n in sorted(contagem.items(), key=lambda kv: -kv[1])
            if n / total >= PARTE_MINIMA]


def ler_csv(caminho: Path) -> list[dict[str, str]]:
    csv.field_size_limit(sys.maxsize)
    texto = caminho.read_text(encoding="utf-8-sig")
    separador = ";" if texto.split("\n", 1)[0].count(";") > texto.split("\n", 1)[0].count(",") else ","
    return list(csv.DictReader(texto.splitlines(), delimiter=separador))


def chave_ordem(nome: str) -> str:
    sem_acento = unicodedata.normalize("NFD", nome).encode("ascii", "ignore").decode()
    return sem_acento.casefold()


def montar(bairros: list[dict[str, str]], regionais_csv: list[dict[str, str]]) -> tuple[list, list]:
    regionais = {r["NOME"].strip().upper(): aneis_wkt(r["GEOMETRIA"]) for r in regionais_csv}
    desconhecidas = set(regionais) - set(config.REGIONAIS)
    if desconhecidas:
        raise ValueError(f"regionais fora da lista das vistorias: {sorted(desconhecidas)}")
    por_nome: dict[str, list[str]] = {}
    sem_regional = []
    for linha in bairros:
        nome = " ".join(linha["NOME"].split())
        encontradas = regionais_do_bairro(aneis_wkt(linha["GEOMETRIA"]), regionais)
        if not encontradas:
            sem_regional.append(nome)
            continue
        atuais = por_nome.setdefault(nome, [])
        atuais.extend(r for r in encontradas if r not in atuais)
    tabela = [[nome, por_nome[nome]] for nome in sorted(por_nome, key=chave_ordem)]
    return tabela, sem_regional


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bairros", type=Path, help="CSV de Bairro Popular (PBH)")
    parser.add_argument("regionais", type=Path, help="CSV de Região Administrativa 2022 (PBH)")
    parser.add_argument("--saida", type=Path, default=ARQUIVO_SAIDA)
    args = parser.parse_args(argv)

    tabela, sem_regional = montar(ler_csv(args.bairros), ler_csv(args.regionais))
    args.saida.write_text(
        json.dumps({"fonte": "PBH, Portal de Dados Abertos: Bairro Popular e Região "
                             "Administrativa (2022)", "bairros": tabela},
                   ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8")
    divididos = sum(len(regs) > 1 for _, regs in tabela)
    print(f"{len(tabela)} bairros gravados em {args.saida} ({divididos} em mais de uma regional).")
    if sem_regional:
        print(f"Sem regional: {', '.join(sem_regional)}")


if __name__ == "__main__":
    main()
