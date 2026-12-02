"""Fechamento diário do Ibovespa desde 2000, para o retorno por regime da página de regimes (site/regimes.py).

O Banco Central deixou de publicar o Ibovespa (SGS 7) em setembro de 2019; a fonte passa a ser o Yahoo Finance
(^BVSP). Conferido contra o SGS 7 de 2002 a 2019: diferença mediana zero e menor que 0,11% em 99% dos dias.

Uso: python coletor/ibovespa.py   (grava dados/mercado/ibovespa.csv; se falhar, o CSV anterior fica)
"""

import csv
import json
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

URL = "https://query1.finance.yahoo.com/v8/finance/chart/%5EBVSP?period1=946684800&period2={fim}&interval=1d"
DESTINO = Path(__file__).resolve().parent.parent / "dados" / "mercado" / "ibovespa.csv"
BRT = timezone(timedelta(hours=-3))


def _baixar() -> dict:
    for tentativa in range(3):
        try:
            req = urllib.request.Request(URL.format(fim=int(time.time()) + 86400), headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)["chart"]["result"][0]
        except Exception:
            if tentativa == 2:
                raise
            time.sleep(15)


def main() -> None:
    r = _baixar()
    fech = {}
    for ts, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        if c:
            fech[datetime.fromtimestamp(ts, BRT).date().isoformat()] = round(c, 2)
    if len(fech) < 6000:
        raise SystemExit(f"histórico curto demais ({len(fech)} dias); CSV anterior mantido")
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    with DESTINO.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["data", "fechamento"])
        w.writerows(sorted(fech.items()))
    print(f"Ibovespa: {len(fech)} dias, de {min(fech)} a {max(fech)}")


if __name__ == "__main__":
    main()
