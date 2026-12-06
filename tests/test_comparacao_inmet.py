import pandas as pd
import pytest

from alertaencosta import comparacao_inmet
from tests.conftest import serie

CABECALHO_INMET = (
    "REGIAO:;SE\nUF:;MG\nESTACAO:;BELO HORIZONTE (PAMPULHA)\nCODIGO (WMO):;{codigo}\n"
    "LATITUDE:;-19,88\nLONGITUDE:;-43,96\nALTITUDE:;854,02\nDATA DE FUNDACAO:;10/10/06\n"
    "Data;Hora UTC;PRECIPITAÇÃO TOTAL, HORÁRIO (mm);PRESSAO ATMOSFERICA (mB);\n"
)


def _arquivo_inmet(caminho, linhas, codigo="A521"):
    corpo = "".join(f"{data};{hora} UTC;{chuva};917,8;\n" for data, hora, chuva in linhas)
    caminho.write_text(CABECALHO_INMET.format(codigo=codigo) + corpo, encoding="latin-1")
    return caminho


def _dia_inmet(dia, valor="1", ausentes=()):
    inicio = pd.Timestamp(dia, tz=comparacao_inmet.config.FUSO_BH) + pd.Timedelta(hours=1)
    horas = pd.date_range(inicio, periods=24, freq="h").tz_convert("UTC")
    return [(h.strftime("%Y/%m/%d"), h.strftime("%H%M"), "" if i in ausentes else valor)
            for i, h in enumerate(horas)]


def test_d09_leitura_do_arquivo_anual(tmp_path):
    arquivo = _arquivo_inmet(tmp_path / "a521.csv", [
        ("2025/01/01", "0000", ",2"), ("2025/01/01", "0100", ""), ("2025/01/01", "0200", "-9999"),
        ("2025/01/01", "0300", "12,4")])
    tabela = comparacao_inmet.ler_inmet(arquivo)
    assert list(tabela.columns) == ["estacao", "data_hora_utc", "precipitacao_mm"]
    assert tabela["estacao"].eq("A521").all()
    assert tabela["data_hora_utc"].iloc[3] == pd.Timestamp("2025-01-01T03:00Z")
    assert tabela["precipitacao_mm"].iloc[0] == pytest.approx(0.2)
    assert tabela["precipitacao_mm"].iloc[1:3].isna().all()
    assert tabela["precipitacao_mm"].iloc[3] == pytest.approx(12.4)


def test_d09_estacao_fora_do_projeto_rejeitada(tmp_path):
    arquivo = _arquivo_inmet(tmp_path / "a572.csv", [("2025/01/01", "0000", "0")], codigo="A572")
    with pytest.raises(ValueError):
        comparacao_inmet.ler_inmet(arquivo)
    assert comparacao_inmet.main([str(arquivo)]) == 1


def test_d09_dia_incompleto_fica_fora_e_hora_ausente_nao_vira_zero(tmp_path):
    linhas = _dia_inmet("2025-01-10") + _dia_inmet("2025-01-11", ausentes={5})
    inmet = comparacao_inmet.ler_inmet(_arquivo_inmet(tmp_path / "a521.csv", linhas))
    diario = comparacao_inmet.totais_diarios(inmet)
    assert diario["dia"].astype(str).tolist() == ["2025-01-10"]
    assert diario["mm"].iloc[0] == pytest.approx(24.0)


def test_d09_serie_igual_ao_pluviometro(tmp_path):
    om = serie("A521", "2025-03-01T04:00Z", 24 * 61, valor=0.5)
    om.loc[om.index % 37 == 0, "precipitacao_mm"] = 40.0
    inmet = om.copy()
    resultado = comparacao_inmet.comparar(om, inmet)
    ano = resultado[resultado["periodo"] == "ano todo"].iloc[0]
    assert ano["correlacao"] == pytest.approx(1.0)
    assert ano["diferenca_media_mm"] == pytest.approx(0.0)
    assert ano["razao_total"] == pytest.approx(1.0)
    assert ano["razao_dias_fortes"] == pytest.approx(1.0)
    assert set(resultado["periodo"]) == {"ano todo", "chuvoso", "seco"}
    texto = comparacao_inmet.texto_para_pagina(resultado)
    assert "Pampulha (A521): correlação de 1,00" in texto


def test_d09_modelo_que_suaviza_picos(tmp_path):
    inmet = serie("A521", "2025-01-01T04:00Z", 24 * 30, valor=0.0)
    inmet.loc[inmet.index % 48 == 0, "precipitacao_mm"] = 40.0
    om = inmet.assign(precipitacao_mm=inmet["precipitacao_mm"] / 2)
    ano = comparacao_inmet.comparar(om, inmet).iloc[0]
    assert ano["dias_fortes"] == 15
    assert ano["razao_dias_fortes"] == pytest.approx(0.5)
    assert ano["diferenca_media_mm"] < 0


def test_d09_texto_sem_dias_fortes_omite_a_parte():
    om = serie("A521", "2025-01-01T04:00Z", 24 * 10, valor=0.5)
    om.loc[om.index % 30 == 0, "precipitacao_mm"] = 2.0
    texto = comparacao_inmet.texto_para_pagina(comparacao_inmet.comparar(om, om.copy()))
    assert "30 mm ou mais" not in texto and "nan" not in texto
