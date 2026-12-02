"""Componentes diários do índice de sentimento (página de regimes, site/regimes.py), a partir do COTAHIST da B3.

Decisão do Alisson em 02/12/2026: quatro componentes de preço sobre o arquivo histórico de cotações da B3, com o
universo líquido de cada data (sem viés de sobrevivência). Fluxo estrangeiro e aluguel de ações ficam para depois.

Universo: em cada pregão, as 100 ações (mercado à vista, lote padrão) de maior volume financeiro médio nos 63
pregões anteriores, com pelo menos 252 pregões de histórico.

Componentes, por pregão:
- abaixo_mm200: % do universo com fechamento abaixo da média de 200 pregões.
- max_min_52s: % do universo no maior fechamento de 252 pregões menos % no menor.
- mcclellan_vol: EMA(19) - EMA(39) do saldo de volume (volume das que subiram - das que caíram) / (soma dos dois).
- baixo_risco_3m: retorno de 63 pregões do quintil de menor volatilidade (252 pregões, medida 63 pregões antes)
  menos o retorno médio do universo no mesmo período. Mede o fator baixo risco descontado o mercado.

Preços sem ajuste de proventos no COTAHIST: salto de mais de 10 vezes (para cima ou para baixo) entre dois pregões
é tratado como evento societário (grupamentos da época da cotação por lote de mil) e ajustado pela razão exata;
entre 1,8 e 10 vezes, só quando fica a menos de 5% de 2, 3, 4, 5, 6, 8 ou 10 (desdobramento ou grupamento). O
histórico anterior ao evento é ajustado. Dividendos não são ajustados.

Uso:
    python coletor/b3_sentimento.py              # baixa os 3 últimos anos e atualiza os últimos 90 pregões
    python coletor/b3_sentimento.py 2003 PASTA   # reconstrói tudo desde 2003 (zips em PASTA, baixa os que faltam)
"""

import csv
import io
import sys
import time
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

URL = "https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_A{ano}.ZIP"
DESTINO = Path(__file__).resolve().parent.parent / "dados" / "b3" / "sentimento_componentes.csv"
LISTADAS = DESTINO.parent / "empresas_listadas.csv"
# raiz do CNPJ -> código de negociação, quando o FCA traz código inválido (conferido no FCA de 2026)
CODIGO_FCA = {"30306294": "BPAC", "33042730": "CSNA", "08902291": "CMIN", "03853896": "MBRF"}
FCA = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/fca_cia_aberta_{ano}.zip"
N_UNIVERSO = 100
RAZOES = [2, 3, 4, 5, 6, 8, 10]
COLUNAS = ["data", "universo", "abaixo_mm200", "max_min_52s", "mcclellan_vol", "baixo_risco_3m"]


def _zip(ano: int, pasta: Path | None) -> bytes:
    if pasta and (pasta / f"A{ano}.zip").exists():
        return (pasta / f"A{ano}.zip").read_bytes()
    for tentativa in range(3):
        try:
            req = urllib.request.Request(URL.format(ano=ano), headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=600) as r:
                b = r.read()
            if pasta:
                (pasta / f"A{ano}.zip").write_bytes(b)
            return b
        except Exception:
            if tentativa == 2:
                raise
            time.sleep(20)


def ler_ano(ano: int, pasta: Path | None = None) -> dict:
    """{ticker: {data: (fechamento, volume financeiro)}} das ações à vista, lote padrão."""
    out = defaultdict(dict)
    with zipfile.ZipFile(io.BytesIO(_zip(ano, pasta))) as z:
        with z.open(z.namelist()[0]) as f:
            for linha in io.TextIOWrapper(f, encoding="latin-1"):
                if linha[:2] != "01" or linha[10:12] != "02" or linha[24:27] != "010":
                    continue
                if not linha[39:49].strip().startswith(("ON", "PN", "UNT")):
                    continue
                fatcot = int(linha[210:217]) or 1
                fech = int(linha[108:121]) / 100 / fatcot
                vol = int(linha[170:188]) / 100
                if fech > 0:
                    d = linha[2:10]
                    out[linha[12:24].strip()][date(int(d[:4]), int(d[4:6]), int(d[6:]))] = (fech, vol)
    return out


def _ajustar(serie: list) -> list:
    """serie: [(data, fechamento, volume)] em ordem. Ajusta o passado por desdobramento ou grupamento."""
    precos = [p for _, p, _ in serie]
    for i in range(1, len(precos)):
        r = precos[i] / precos[i - 1]
        if 0.55 < r < 1.8:
            continue
        alvo = 1 / r if r < 1 else r
        if alvo > 10:  # nenhuma ação líquida anda 10 vezes num pregão: evento societário, ajusta pela razão exata
            fator = r
        else:
            k = min(RAZOES, key=lambda x: abs(alvo / x - 1))
            if abs(alvo / k - 1) >= 0.05:
                continue
            fator = 1 / k if r < 1 else k
        for j in range(i):
            precos[j] *= fator
    return [(d, p, v) for (d, _, v), p in zip(serie, precos)]


def _ema(xs: list, n: int) -> list:
    a, out, e = 2 / (n + 1), [], None
    for x in xs:
        e = x if e is None else e + a * (x - e)
        out.append(e)
    return out


def componentes(dados: dict) -> list[dict]:
    """dados: {ticker: {data: (fech, vol)}} de vários anos juntos. Uma linha por pregão (numpy, matriz pregão x ação)."""
    import numpy as np
    from numpy.lib.stride_tricks import sliding_window_view as janela

    datas = sorted({d for s in dados.values() for d in s})
    pos = {d: i for i, d in enumerate(datas)}
    tickers = sorted(dados)
    n, m = len(datas), len(tickers)
    P = np.full((n, m), np.nan)
    V = np.zeros((n, m))
    for j, t in enumerate(tickers):
        for d, pr, vo in _ajustar(sorted((d, p, v) for d, (p, v) in dados[t].items())):
            P[pos[d], j], V[pos[d], j] = pr, vo
    # sem negócio no dia: repete o último fechamento (volume fica zero)
    for i in range(1, n):
        falta = np.isnan(P[i])
        P[i, falta] = P[i - 1, falta]
    existe = ~np.isnan(P)
    idade = np.cumsum(existe, axis=0)  # pregões com preço até a data
    cv = np.vstack([np.zeros(m), np.cumsum(V, axis=0)])
    Pz = np.nan_to_num(P)
    cp = np.vstack([np.zeros(m), np.cumsum(Pz, axis=0)])
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.vstack([np.full(m, np.nan), np.log(P[1:] / P[:-1])])
    rz = np.nan_to_num(r)
    c1 = np.vstack([np.zeros(m), np.cumsum(rz, axis=0)])
    c2 = np.vstack([np.zeros(m), np.cumsum(rz ** 2, axis=0)])
    vol252 = np.full((n, m), np.nan)
    s1, s2 = c1[252:] - c1[:-252], c2[252:] - c2[:-252]
    vol252[251:] = np.sqrt(np.maximum(s2 / 252 - (s1 / 252) ** 2, 0))
    maxi = np.full((n, m), np.nan)
    mini = np.full((n, m), np.nan)
    maxi[251:] = janela(Pz, 252, axis=0).max(axis=2)
    mini[251:] = janela(np.where(existe, P, np.inf), 252, axis=0).min(axis=2)

    linhas, saldo = [], []
    for i in range(315, n):
        eleg = np.where((idade[i] >= 316) & existe[i])[0]
        if len(eleg) < 30:
            saldo.append(0.0)
            linhas.append(None)
            continue
        adtv = (cv[i + 1, eleg] - cv[i - 62, eleg]) / 63
        uni = eleg[np.argsort(-adtv)[:N_UNIVERSO]]
        mm200 = (cp[i + 1, uni] - cp[i - 199, uni]) / 200
        abaixo = np.mean(P[i, uni] < mm200)
        mx = np.mean(P[i, uni] >= maxi[i, uni])
        mn = np.mean(P[i, uni] <= mini[i, uni])
        dif = P[i, uni] - P[i - 1, uni]
        sobe, cai = V[i, uni][dif > 0].sum(), V[i, uni][dif < 0].sum()
        saldo.append((sobe - cai) / (sobe + cai) if sobe + cai else 0.0)
        base = i - 63
        ub = uni[idade[base, uni] >= 253]
        br = None
        if len(ub) >= 25:
            q = ub[np.argsort(vol252[base, ub])[: max(1, len(ub) // 5)]]
            ret = lambda ts: float(np.mean(P[i, ts] / P[base, ts] - 1))
            br = (ret(q) - ret(ub)) * 100
        linhas.append({"data": datas[i].isoformat(), "universo": int(len(uni)), "abaixo_mm200": float(abaixo) * 100,
                       "max_min_52s": float(mx - mn) * 100, "baixo_risco_3m": br})
    mc = [a - b for a, b in zip(_ema(saldo, 19), _ema(saldo, 39))]
    out = []
    for l, v in zip(linhas, mc):
        if l:
            l["mcclellan_vol"] = v * 100
            out.append(l)
    return out


def gravar(novas: list[dict], so_ultimos: int | None) -> None:
    antigas = {}
    if so_ultimos and DESTINO.exists():
        with DESTINO.open(encoding="utf-8") as f:
            antigas = {r["data"]: r for r in csv.DictReader(f)}
        novas = novas[-so_ultimos:]
    for l in novas:
        antigas[l["data"]] = {k: ("" if l.get(k) is None else (f"{l[k]:.4f}" if isinstance(l[k], float) else l[k])) for k in COLUNAS}
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    with DESTINO.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS, lineterminator="\n")
        w.writeheader()
        for d in sorted(antigas):
            w.writerow(antigas[d])
    print(f"sentimento: {len(antigas)} pregões, até {max(antigas)}")


def main() -> None:
    hoje = date.today().year
    if len(sys.argv) > 1:
        ini, pasta = int(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None
        so = None
    else:
        ini, pasta, so = hoje - 2, None, 90
    dados = defaultdict(dict)
    for ano in range(ini, hoje + 1):
        for t, s in ler_ano(ano, pasta).items():
            dados[t].update(s)
        print(f"COTAHIST {ano}: lido")
    gravar(componentes(dados), so)
    gravar_negociadas(dados)


def _fca(ano: int) -> list[dict]:
    req = urllib.request.Request(FCA.format(ano=ano), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r, zipfile.ZipFile(io.BytesIO(r.read())) as z:
        with z.open(f"fca_cia_aberta_valor_mobiliario_{ano}.csv") as f:
            return list(csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"), delimiter=";"))


def gravar_negociadas(dados: dict, pregoes: int = 21) -> None:
    """Ações de companhias abertas (CNPJ pelo FCA da CVM) com negócio na B3 nos últimos pregões.
    A página de regimes só lista empresas com ações negociadas em bolsa."""
    datas = sorted({d for s in dados.values() for d in s})[-pregoes:]
    ult = {t: max(s) for t, s in dados.items() if max(s) >= datas[0]}
    linhas = set()
    for ano in (date.today().year - 1, date.today().year):
        try:
            fca = _fca(ano)
        except Exception as e:
            print(f"FCA {ano}: {e}")
            continue
        for r in fca:
            if r["Mercado"] != "Bolsa" or not r["Valor_Mobiliario"].startswith(("Ações", "Units")):
                continue
            cnpj = "".join(c for c in r["CNPJ_Companhia"] if c.isdigit())
            t = r["Codigo_Negociacao"].strip().upper()
            # o FCA às vezes traz só a raiz (LMED) ou um código inválido (BTG Pactual: 000000)
            raiz = t if len(t) == 4 and t.isalpha() else CODIGO_FCA.get(cnpj[:8])
            for u in ([x for x in ult if x[:4] == raiz and x[4:].isdigit()] if raiz else [t]):
                if u in ult:
                    linhas.add((cnpj, u, ult[u].isoformat()))
    if not linhas:
        print("FCA indisponível: empresas_listadas.csv mantido")
        return
    with LISTADAS.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cnpj", "ticker", "ultimo_pregao"])
        w.writerows(sorted(linhas))
    print(f"empresas listadas com negócio desde {datas[0]}: {len({c for c, _, _ in linhas})}")


if __name__ == "__main__":
    main()
