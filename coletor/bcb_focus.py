"""Expectativas do Focus (BCB): medianas anuais de Selic (fim de ano) e IPCA, para o cenário Focus da projeção da
calculadora (www.alissonprata.io/calculadora). Guarda só a pesquisa mais recente, em dados/bcb/focus_anual.csv.

Uso: python coletor/bcb_focus.py
"""

import csv
import json
import urllib.parse
import urllib.request
from pathlib import Path

URL = "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/ExpectativasMercadoAnuais"
DESTINO = Path(__file__).resolve().parent.parent / "dados" / "bcb" / "focus_anual.csv"


def main() -> None:
    q = {"$top": "60", "$orderby": "Data desc", "$format": "json",
         "$filter": "(Indicador eq 'Selic' or Indicador eq 'IPCA') and baseCalculo eq 0",
         "$select": "Indicador,Data,DataReferencia,Mediana"}
    req = urllib.request.Request(URL + "?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote),
                                 headers={"User-Agent": "grafo-credito/0.1"})
    with urllib.request.urlopen(req, timeout=90) as r:
        linhas = json.load(r)["value"]
    ultima = max(x["Data"] for x in linhas)
    atuais = sorted((x for x in linhas if x["Data"] == ultima), key=lambda x: (x["Indicador"], x["DataReferencia"]))
    if not {x["Indicador"] for x in atuais} >= {"Selic", "IPCA"}:
        raise SystemExit("Focus sem Selic ou IPCA na pesquisa de %s; CSV anterior mantido" % ultima)
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    with DESTINO.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["data_pesquisa", "indicador", "ano", "mediana"])
        for x in atuais:
            w.writerow([x["Data"], x["Indicador"], x["DataReferencia"], x["Mediana"]])
    print(f"Focus de {ultima}: {len(atuais)} medianas")


if __name__ == "__main__":
    main()
