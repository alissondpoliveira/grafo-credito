"""Números-índice diários para a comparação de classes da página de regimes (site/regimes.py).

- ANBIMA, família IMA (IRF-M, IMA-B 5, IMA-B 5+, IMA-B, IMA-S): um arquivo por data de referência no site da ANBIMA
  (informacoes/ima/ima-sh-down.asp). Grava dados/mercado/ima.csv.
- B3, IFIX e IDIV: fechamentos diários por ano nas estatísticas históricas de índices da B3. Grava dados/mercado/indices_b3.csv.
- ANBIMA, IHFA (multimercados): o histórico inteiro, desde 28/09/2007, na planilha pública do ANBIMA Data (baixada
  inteira a cada rodada; sai com 3 dias úteis de defasagem). Grava dados/mercado/ihfa.csv.
- ANBIMA, IDA-DI e IDA-IPCA (debêntures): o histórico inteiro, desde 05/01/2009, nas planilhas do ANBIMA Data.
  Grava dados/mercado/ida.csv.

Os dias úteis vêm do CDI diário do Banco Central (dados/bcb/cdi_diario.csv).

Uso:
    python coletor/indices_mercado.py          # completa os últimos 15 dias úteis do IMA e os dois últimos anos da B3
    python coletor/indices_mercado.py 2005     # reconstrói tudo desde 2005
"""

import base64
import csv
import io
import json
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "dados" / "mercado"
URL_IMA = "https://www.anbima.com.br/informacoes/ima/ima-sh-down.asp"
URL_B3 = "https://sistemaswebb3-listados.b3.com.br/indexStatisticsProxy/IndexCall/GetPortfolioDay/{}"
IMA = ["IRF-M", "IMA-B 5", "IMA-B 5+", "IMA-B", "IMA-S"]
B3 = ["IFIX", "IDIV"]
URL_ANBIMA_DATA = "https://s3-data-prd-use1-precos.s3.us-east-1.amazonaws.com/arquivos/indices-historico/{}-HISTORICO.xls"


def _get(req) -> bytes:
    for tentativa in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception:
            if tentativa == 2:
                raise
            time.sleep(10)


def _num(s: str) -> float:
    return float(s.replace(".", "").replace(",", "."))


def _ler(p: Path) -> dict:
    if not p.exists():
        return {}
    with p.open(encoding="utf-8") as f:
        return {r["data"]: r for r in csv.DictReader(f)}


def _gravar(p: Path, linhas: dict, cols: list) -> None:
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["data"] + cols, lineterminator="\n")
        w.writeheader()
        for d in sorted(linhas):
            w.writerow({k: linhas[d].get(k, "") for k in ["data"] + cols})


def ima_dia(d: date) -> dict | None:
    corpo = urllib.parse.urlencode({"Tipo": "", "DataRef": "", "Pai": "ima", "escolha": "2", "Idioma": "PT",
                                    "saida": "csv", "Dt_Ref": d.strftime("%d/%m/%Y")}).encode()
    req = urllib.request.Request(URL_IMA, data=corpo, headers={"User-Agent": "Mozilla/5.0"})
    out = {}
    for r in csv.reader(io.StringIO(_get(req).decode("latin-1")), delimiter=";"):
        if len(r) > 2 and r[0] in IMA and r[1] == d.strftime("%d/%m/%Y"):
            out[r[0]] = f"{_num(r[2]):.6f}"
    return out if len(out) == len(IMA) else None


def coletar_ima(dias: list) -> None:
    p = PASTA / "ima.csv"
    linhas = _ler(p)
    novos = 0
    faltam = [d for d in dias if d.isoformat() not in linhas]
    with ThreadPoolExecutor(4) as ex:  # reconstrução desde 2005: um pedido por dia útil
        for d, v in zip(faltam, ex.map(ima_dia, faltam)):
            if v:
                linhas[d.isoformat()] = {"data": d.isoformat(), **v}
                novos += 1
                if novos % 500 == 0:
                    _gravar(p, linhas, IMA)
                    print(f"IMA: {novos} dias novos, até {d}", flush=True)
    _gravar(p, linhas, IMA)
    print(f"IMA: {len(linhas)} dias, {novos} novos")


def b3_ano(indice: str, ano: int) -> dict:
    par = base64.b64encode(json.dumps({"index": indice, "language": "pt-br", "year": str(ano)}).encode()).decode()
    req = urllib.request.Request(URL_B3.format(par), headers={"User-Agent": "Mozilla/5.0"})
    out = {}
    for r in json.loads(_get(req)).get("results") or []:
        for m in range(1, 13):
            v = r.get(f"rateValue{m}")
            if v:
                out[date(ano, m, r["day"]).isoformat()] = f"{_num(v):.2f}"
    return out


def coletar_b3(anos: range) -> None:
    p = PASTA / "indices_b3.csv"
    linhas = _ler(p)
    for ind in B3:
        for ano in anos:
            for d, v in b3_ano(ind, ano).items():
                linhas.setdefault(d, {"data": d})[ind] = v
    _gravar(p, linhas, B3)
    print(f"B3: {len(linhas)} dias, de {min(linhas)} a {max(linhas)}")


def anbima_data(arquivo: str, nome: str) -> dict:
    """Histórico de um índice no ANBIMA Data. A planilha tem extensão .xls, mas é um .xlsx (zip com XML): lida só
    com a biblioteca padrão. Devolve {data ISO: número-índice}."""
    req = urllib.request.Request(URL_ANBIMA_DATA.format(arquivo), headers={"User-Agent": "Mozilla/5.0"})
    z = zipfile.ZipFile(io.BytesIO(_get(req)))
    m = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    textos = ["".join(t.text or "" for t in si.iter(m + "t"))
              for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(m + "si")]
    out = {}
    for lin in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(m + "row"):
        cel = {}
        for c in lin.iter(m + "c"):
            v = c.find(m + "v")
            if v is not None:
                cel[c.get("r").rstrip("0123456789")] = textos[int(v.text)] if c.get("t") == "s" else v.text
        # o nome varia dentro da mesma planilha ("IDA-DI" e "IDA - DI"); a primeira linha é o cabeçalho
        if (cel.get("A") or "").replace(" ", "") != nome.replace(" ", "") or not cel.get("B") or not cel.get("C"):
            continue
        d = (date(1899, 12, 30) + timedelta(days=int(float(cel["B"])))).isoformat()  # data serial do Excel
        out[d] = f"{float(cel['C']):.6f}"
    if len(out) < 4000:
        raise ValueError(f"planilha do {nome} com só {len(out)} dias")
    return out


def coletar_anbima_data(csv_nome: str, indices: dict) -> None:
    """indices: {coluna do CSV: arquivo no ANBIMA Data}; o nome na planilha é o da coluna."""
    linhas = {}
    for col, arquivo in indices.items():
        for d, v in anbima_data(arquivo, col).items():
            linhas.setdefault(d, {"data": d})[col] = v
    _gravar(PASTA / csv_nome, linhas, list(indices))
    print(f"{', '.join(indices)}: {len(linhas)} dias, de {min(linhas)} a {max(linhas)}")

def main() -> None:
    with (RAIZ / "dados" / "bcb" / "cdi_diario.csv").open(encoding="utf-8") as f:
        uteis = [date.fromisoformat(r["data"]) for r in csv.DictReader(f)]
    hoje = date.today()
    if len(sys.argv) > 1:
        ini = int(sys.argv[1])
        # inclui o fim do ano anterior: a tabela por ano usa o último pregão do ano anterior como base
        dias, anos = [d for d in uteis if d >= date(ini - 1, 12, 20)], range(ini, hoje.year + 1)
    else:
        dias, anos = uteis[-15:], range(hoje.year - 1, hoje.year + 1)
    PASTA.mkdir(parents=True, exist_ok=True)
    falhas = []
    for nome, f in (("IMA", lambda: coletar_ima(dias)), ("B3", lambda: coletar_b3(anos)), ("IHFA", lambda: coletar_anbima_data("ihfa.csv", {"IHFA": "IHFA"})),
                    ("IDA", lambda: coletar_anbima_data("ida.csv", {"IDA-DI": "IDADI", "IDA-IPCA": "IDAIPCA"}))):
        try:
            f()
        except Exception as e:
            falhas.append(nome)
            print(f"{nome}: falhou ({e}); CSV anterior mantido")
    if falhas:
        raise SystemExit(f"com falha: {', '.join(falhas)}")


if __name__ == "__main__":
    main()
