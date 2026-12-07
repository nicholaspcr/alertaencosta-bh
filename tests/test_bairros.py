import json

import numpy as np
import pytest

from alertaencosta import bairros, config


def quadrado(x0, y0, lado):
    return f"(({x0} {y0}, {x0 + lado} {y0}, {x0 + lado} {y0 + lado}, {x0} {y0 + lado}, {x0} {y0}))"


def test_aneis_wkt_le_polygon_e_multipolygon():
    assert len(bairros.aneis_wkt(f"POLYGON {quadrado(0, 0, 1)}")) == 1
    multi = f"MULTIPOLYGON ({quadrado(0, 0, 1)}, {quadrado(5, 5, 1)})"
    assert len(bairros.aneis_wkt(multi)) == 2


def test_dentro_respeita_buraco():
    externo, buraco = bairros.aneis_wkt(
        "POLYGON ((0 0, 10 0, 10 10, 0 10, 0 0), (4 4, 6 4, 6 6, 4 6, 4 4))")
    px, py = np.array([1.0, 5.0, 11.0]), np.array([1.0, 5.0, 5.0])
    assert bairros.dentro(px, py, [externo, buraco]).tolist() == [True, False, False]


def _regional(nome, x0):
    return {"NOME": nome, "GEOMETRIA": f"POLYGON {quadrado(x0, 0, 10)}"}


def test_bairro_na_divisa_entra_nas_duas_regionais_maior_primeiro():
    regionais = [_regional("LESTE", 0), _regional("OESTE", 10)]
    linhas = [
        {"NOME": "Inteiro", "GEOMETRIA": f"POLYGON {quadrado(1, 1, 2)}"},
        {"NOME": "Divisa", "GEOMETRIA": "POLYGON ((7 1, 17 1, 17 3, 7 3, 7 1))"},
        {"NOME": "Pontinha", "GEOMETRIA": "POLYGON ((9.5 1, 19.5 1, 19.5 3, 9.5 3, 9.5 1))"},
        {"NOME": "Fora", "GEOMETRIA": f"POLYGON {quadrado(50, 50, 1)}"},
    ]
    tabela, sem_regional = bairros.montar(linhas, regionais)
    assert dict(map(tuple, tabela)) == {
        "Divisa": ["OESTE", "LESTE"],  # 70% em Oeste, 30% em Leste
        "Inteiro": ["LESTE"],
        "Pontinha": ["OESTE"],  # só 5% em Leste: fica de fora
    }
    assert sem_regional == ["Fora"]


def test_regional_fora_da_lista_das_vistorias_e_recusada():
    with pytest.raises(ValueError, match="HIPERCENTRO"):
        bairros.montar([], [_regional("HIPERCENTRO", 0)])


def test_arquivo_publicado_so_tem_regionais_conhecidas_e_nenhum_dado_de_risco():
    dados = json.loads((config.DIR_SITE / "bairros.json").read_text(encoding="utf-8"))
    assert set(dados) == {"fonte", "bairros"}
    for nome, regionais in dados["bairros"]:
        assert isinstance(nome, str) and nome
        assert regionais and set(regionais) <= set(config.REGIONAIS)
