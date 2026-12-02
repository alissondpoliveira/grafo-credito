"""Fechamento diário do Ibovespa desde 2000 e do ETF de small caps SMAL11 desde 2008, para a página de regimes.

O Banco Central deixou de publicar o Ibovespa (SGS 7) em setembro de 2019; a fonte passa a ser o Yahoo Finance
(^BVSP). Conferido contra o SGS 7 de 2002 a 2019: diferença mediana zero e menor que 0,11% em 99% dos dias.

O SMAL11 (iShares, reinveste os dividendos) entra na comparação de classes por regime como small caps.
Ouro (contrato futuro GC=F, US$ por onça) e S&P 500 com dividendos (^SP500TR, em US$) entram convertidos pela PTAX.

Uso: python coletor/ibovespa.py   (grava dados/mercado/ibovespa.csv, smal11.csv, ouro_usd.csv e sp500tr_usd.csv; se um falhar, o CSV anterior fica)
"""

import csv
import json
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{ativo}?period1=946684800&period2={fim}&interval=1d"
PASTA = Path(__file__).resolve().parent.parent / "dados" / "mercado"
ATIVOS = {"ibovespa": ("%5EBVSP", 6000), "smal11": ("SMAL11.SA", 4000),
          "ouro_usd": ("GC%3DF", 6000), "sp500tr_usd": ("%5ESP500TR", 6000)}  # nome: (código Yahoo, mínimo de dias)
BRT = timezone(timedelta(hours=-3))


def _baixar(ativo: str) -> dict:
    for tentativa in range(3):
        try:
            req = urllib.request.Request(URL.format(ativo=ativo, fim=int(time.time()) + 86400), headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)["chart"]["result"][0]
        except Exception:
            if tentativa == 2:
                raise
            time.sleep(15)


def coletar(nome: str, ativo: str, minimo: int) -> None:
    r = _baixar(ativo)
    fech = {}
    for ts, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        if c:
            fech[datetime.fromtimestamp(ts, BRT).date().isoformat()] = round(c, 2)
    if len(fech) < minimo:
        raise ValueError(f"histórico curto demais ({len(fech)} dias)")
    PASTA.mkdir(parents=True, exist_ok=True)
    with (PASTA / f"{nome}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["data", "fechamento"])
        w.writerows(sorted(fech.items()))
    print(f"{nome}: {len(fech)} dias, de {min(fech)} a {max(fech)}")


def main() -> None:
    falhas = []
    for nome, (ativo, minimo) in ATIVOS.items():
        try:
            coletar(nome, ativo, minimo)
        except Exception as e:
            falhas.append(nome)
            print(f"{nome}: falhou ({e}); CSV anterior mantido")
    if falhas:
        raise SystemExit(f"com falha: {', '.join(falhas)}")


if __name__ == "__main__":
    main()
