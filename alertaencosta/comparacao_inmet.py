from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from alertaencosta import config
from alertaencosta.fonte_chuva import COLUNAS
from alertaencosta.ingestao_chuva import ler_serie

LINHAS_CABECALHO = 8
HORAS_POR_DIA = 24
MESES_CHUVOSOS = (10, 11, 12, 1, 2, 3)
DIA_FORTE_MM = 30.0
PERIODOS = ("ano todo", "chuvoso", "seco")


def ler_inmet(caminho: Path) -> pd.DataFrame:
    with open(caminho, encoding="latin-1") as arquivo:
        cabecalho = [next(arquivo) for _ in range(LINHAS_CABECALHO)]
    codigo = next((linha.split(";")[1].strip() for linha in cabecalho
                   if linha.upper().startswith("CODIGO")), None)
    if codigo not in config.PONTOS:
        raise ValueError(f"{Path(caminho).name}: estação {codigo!r} fora do projeto")
    bruto = pd.read_csv(caminho, sep=";", skiprows=LINHAS_CABECALHO, encoding="latin-1",
                        usecols=[0, 1, 2], dtype=str, keep_default_na=False)
    data, hora, chuva = (bruto.iloc[:, i].str.strip() for i in range(3))
    valor = pd.to_numeric(chuva.str.replace(",", ".", regex=False), errors="coerce")
    tabela = pd.DataFrame({
        "estacao": codigo,
        "data_hora_utc": pd.to_datetime(data + " " + hora.str[:4], format="%Y/%m/%d %H%M", utc=True),
        "precipitacao_mm": valor.where(valor >= 0),
    })
    return tabela[COLUNAS]


def totais_diarios(tabela: pd.DataFrame) -> pd.DataFrame:
    hora_local = (tabela["data_hora_utc"] - pd.Timedelta(hours=1)).dt.tz_convert(config.FUSO_BH)
    agrupado = tabela.assign(dia=hora_local.dt.date).groupby(["estacao", "dia"])["precipitacao_mm"]
    diario = agrupado.agg(mm="sum", horas="count").reset_index()
    return diario[diario["horas"] == HORAS_POR_DIA].drop(columns="horas").reset_index(drop=True)


def pares_diarios(open_meteo: pd.DataFrame, inmet: pd.DataFrame) -> pd.DataFrame:
    pares = totais_diarios(open_meteo).merge(
        totais_diarios(inmet), on=["estacao", "dia"], suffixes=("_open_meteo", "_inmet"))
    dentro = (pares["dia"] >= config.INICIO_PERIODO) & (pares["dia"] <= config.FIM_PERIODO)
    pares = pares[dentro].reset_index(drop=True)
    chuvoso = pd.to_datetime(pares["dia"]).dt.month.isin(MESES_CHUVOSOS)
    return pares.assign(periodo=np.where(chuvoso, "chuvoso", "seco"))


def _razao(parte: pd.Series, referencia: pd.Series) -> float:
    total = float(referencia.sum())
    return float(parte.sum()) / total if total > 0 else np.nan


def _resumo(pares: pd.DataFrame) -> dict:
    modelo, medido = pares["mm_open_meteo"], pares["mm_inmet"]
    fortes = medido >= DIA_FORTE_MM
    return {
        "dias": len(pares),
        "correlacao": float(modelo.corr(medido)),
        "diferenca_media_mm": float((modelo - medido).mean()),
        "razao_total": _razao(modelo, medido),
        "dias_fortes": int(fortes.sum()),
        "razao_dias_fortes": _razao(modelo[fortes], medido[fortes]),
    }


def comparar(open_meteo: pd.DataFrame, inmet: pd.DataFrame) -> pd.DataFrame:
    pares = pares_diarios(open_meteo, inmet)
    linhas = []
    for estacao, da_estacao in pares.groupby("estacao"):
        for periodo in PERIODOS:
            recorte = da_estacao if periodo == "ano todo" else da_estacao[da_estacao["periodo"] == periodo]
            if recorte.empty:
                continue
            linhas.append({"estacao": estacao, "periodo": periodo, **_resumo(recorte)})
    return pd.DataFrame(linhas)


def _numero(valor: float, casas: int) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


def texto_para_pagina(resultado: pd.DataFrame) -> str:
    partes = []
    for linha in resultado[resultado["periodo"] == "ano todo"].itertuples():
        ponto = config.PONTOS[linha.estacao]
        texto = (f"{ponto.nome} ({linha.estacao}): correlação de {_numero(linha.correlacao, 2)} em "
                 f"{linha.dias} dias; no total, o modelo somou {_numero(linha.razao_total * 100, 0)}% "
                 "da chuva medida")
        if linha.dias_fortes:
            texto += (f"; nos {linha.dias_fortes} dias com {DIA_FORTE_MM:.0f} mm ou mais no "
                      f"pluviômetro, somou {_numero(linha.razao_dias_fortes * 100, 0)}%")
        partes.append(texto)
    inicio, fim = config.INICIO_PERIODO.year, config.FIM_PERIODO.year
    return (f"Comparamos a chuva diária do modelo com os pluviômetros do INMET nos mesmos pontos, "
            f"de {inicio} a {fim} (correlação 1 = acompanha perfeitamente). "
            + "; ".join(partes) + ".")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m alertaencosta.comparacao_inmet")
    parser.add_argument("arquivos", nargs="+", type=Path)
    parser.add_argument("--serie", type=Path, default=config.ARQUIVO_SERIE)
    parser.add_argument("--saida", type=Path, default=config.ARQUIVO_COMPARACAO_INMET)
    args = parser.parse_args(argv)
    try:
        inmet = pd.concat([ler_inmet(a) for a in args.arquivos], ignore_index=True)
    except (OSError, ValueError, StopIteration) as erro:
        print(f"Arquivo do INMET inválido: {erro}", file=sys.stderr)
        return 1
    resultado = comparar(ler_serie(args.serie), inmet)
    print(resultado.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    args.saida.write_text(texto_para_pagina(resultado) + "\n", encoding="utf-8")
    print(f"Gravado {args.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
