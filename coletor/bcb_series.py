"""Séries do BCB (SGS) para a calculadora de retornos históricos (www.alissonprata.io/calculadora), desde 1995.

CDI (12) e Selic (11) em % ao dia; dólar PTAX venda (1); IPCA (433) e IGP-M (189) em % ao mês; poupança pela
regra antiga (25, depósitos até 03/05/2012) e pela nova (195, depósitos a partir de 04/05/2012), em % no mês que
começa na data de aniversário; Selic meta (432), em % ao ano, para o sinal de juros da página de regimes
(site/regimes.py). Um CSV por série em dados/bcb/. A API devolve no máximo 10 anos por consulta nas
séries diárias, então a coleta vai em blocos de 5 anos. Se uma série falhar, o CSV anterior fica como está.

Uso: python coletor/bcb_series.py
"""

import csv
import json
import time
import urllib.request
from datetime import date
from pathlib import Path

SERIES = {
    "cdi_diario": 12,
    "selic_diaria": 11,
    "ptax_venda": 1,
    "ipca_mensal_calc": 433,
    "igpm_mensal": 189,
    "poupanca_antiga": 25,
    "poupanca_nova": 195,
    "selic_meta": 432,
}
INICIO = 1995
URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.%d/dados?formato=json&dataInicial=01/01/%d&dataFinal=31/12/%d"
DESTINO = Path(__file__).resolve().parent.parent / "dados" / "bcb"


def _baixar(codigo: int, ano_ini: int, ano_fim: int) -> list:
    for tentativa in range(3):
        try:
            req = urllib.request.Request(URL % (codigo, ano_ini, ano_fim), headers={"User-Agent": "grafo-credito/0.1"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except Exception:
            if tentativa == 2:
                raise
            time.sleep(10)


def _iso(d: str) -> str:
    dia, mes, ano = d.split("/")
    return f"{ano}-{mes}-{dia}"


def coletar(nome: str, codigo: int) -> int:
    linhas = {}
    for ano in range(INICIO, date.today().year + 1, 5):
        for p in _baixar(codigo, ano, min(ano + 4, date.today().year)):
            linhas[_iso(p["data"])] = p["valor"]
    if not linhas:
        raise ValueError("série vazia")
    DESTINO.mkdir(parents=True, exist_ok=True)
    with (DESTINO / f"{nome}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["data", "valor"])
        for d in sorted(linhas):
            w.writerow([d, linhas[d]])
    return len(linhas)


def main() -> None:
    falhas = []
    for nome, codigo in SERIES.items():
        try:
            n = coletar(nome, codigo)
            print(f"{nome} (SGS {codigo}): {n} pontos")
        except Exception as e:
            falhas.append(nome)
            print(f"{nome} (SGS {codigo}): falhou ({e}); CSV anterior mantido")
    if falhas:
        raise SystemExit(f"séries com falha: {', '.join(falhas)}")


if __name__ == "__main__":
    main()
