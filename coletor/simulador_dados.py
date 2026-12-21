"""Dados do simulador de carteiras (www.alissonprata.io/calculadora, parte "Simulador de carteiras").

Tudo em séries mensais, que é o que o simulador usa. Grava em dados/simulador/ (o gerar.py copia para o site):

- fundos: fundos de investimento (FIF) e FIDCs em funcionamento, pelos dados abertos da CVM.
  FIF: cota diária (informe diário, inf_diario_fi), retorno do mês = cota do último dia do mês sobre a do mês anterior.
  FIDC: rentabilidade do mês que o próprio fundo informa por série (informe mensal, tab X-3).
  Grava fundos_idx.json (busca por nome ou CNPJ) e fundos/<dois primeiros dígitos do CNPJ>.json (retornos em 0,01%).
- acoes: ações, FIIs e ETFs (componentes do Ibovespa, IDIV, SMLL e IFIX na B3, mais uma lista de ETFs) pelo Yahoo Finance,
  com dividendos reinvestidos (fechamento ajustado). Grava acoes.json.
- indices: Ibovespa, IFIX, IDIV, IMA, IHFA, IDA, S&P 500 com dividendos e ouro, convertidos para reais quando em dólar,
  a partir de dados/mercado e dados/bcb. Grava indices.json.
- diario: séries diárias dos últimos ~5 anos (calendário do Ibovespa) para o VaR e o CVaR diários:
  diario/cal.json (datas), diario/idx.json (índices e CDI) e diario/acoes/<TICKER>.json (ações, FIIs e ETFs).
  Cada série é o retorno de cada dia em 0,01% (inteiro; o CDI em 1e-8); ações são gravadas junto com a coleta de ações.

Uso:
    python coletor/simulador_dados.py                 # os três, completando só os últimos 3 meses dos fundos
    python coletor/simulador_dados.py fundos --completo   # reconstrói os fundos desde 2021 (baixa ~700 MB da CVM)
    python coletor/simulador_dados.py acoes | indices
Se uma parte falhar, os arquivos anteriores ficam como estão.
"""

import base64
import csv
import io
import json
import re
import sys
import time
import urllib.request
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "dados" / "simulador"
CVM = "https://dados.cvm.gov.br/dados"
INICIO = 202012  # um mês antes do primeiro retorno (2021-01), para ter a cota de partida
MIN_MESES = 6
UA = {"User-Agent": "Mozilla/5.0"}


def _baixar(url: str, tentativas: int = 3, timeout: int = 180) -> bytes | None:
    for t in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            erro = e
        except Exception as e:
            erro = e
        time.sleep(3 * (t + 1))
    print(f"  falhou {url}: {erro}", file=sys.stderr)
    return None


def _gravar(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(p)


def _meses(a: int, b: int) -> list:
    """Lista de aaaamm de a até b, inclusive."""
    m, saida = a, []
    while m <= b:
        saida.append(m)
        m = m + 89 if m % 100 == 12 else m + 1
    return saida


def _mes_ant(m: int, k: int = 1) -> int:
    for _ in range(k):
        m = m - 89 if m % 100 == 1 else m - 1
    return m


def _csv(zf: zipfile.ZipFile, nome: str):
    return csv.DictReader(io.TextIOWrapper(zf.open(nome), encoding="latin-1", newline=""), delimiter=";")


def _cnpj(s: str) -> str:
    return re.sub(r"\D", "", s or "")


# ------------------------------------------------------------------ fundos
def _universo() -> dict:
    """CNPJ da classe -> {n: nome, t: FIF ou FIDC, c: classificação}, só fundos em funcionamento e não exclusivos."""
    dados = _baixar(f"{CVM}/FI/CAD/DADOS/registro_fundo_classe.zip", timeout=300)
    if not dados:
        raise RuntimeError("cadastro da CVM indisponível")
    zf = zipfile.ZipFile(io.BytesIO(dados))
    uni, subs = {}, {}
    for r in _csv(zf, "registro_classe.csv"):
        tipo = r["Tipo_Classe"]
        if r["Situacao"] != "Em Funcionamento Normal" or r["Exclusivo"] == "S":
            continue
        if "FIDC" in tipo:
            t = "FIDC"
        elif "FIF" in tipo:
            t = "FIF"
        else:
            continue
        uni[_cnpj(r["CNPJ_Classe"])] = {"n": " ".join(r["Denominacao_Social"].split()), "t": t, "c": r["Classificacao"] or ""}
    cls_por_id = {}
    for r in _csv(zf, "registro_classe.csv"):
        cls_por_id[r["ID_Registro_Classe"]] = _cnpj(r["CNPJ_Classe"])
    for r in _csv(zf, "registro_subclasse.csv"):
        if r["Situacao"] != "Em Funcionamento Normal" or r["Exclusivo"] == "S":
            continue
        cnpj = cls_por_id.get(r["ID_Registro_Classe"])
        if cnpj in uni:
            subs[r["ID_Subclasse"]] = (cnpj, " ".join(r["Denominacao_Social"].split()))
    return {"classes": uni, "subs": subs}


def _quotas_fif(ym: int, uni: dict) -> dict:
    """chave -> cota do último dia do mês, para o mês aaaamm."""
    dados = _baixar(f"{CVM}/FI/DOC/INF_DIARIO/DADOS/inf_diario_fi_{ym}.zip")
    if not dados:
        return {}
    zf = zipfile.ZipFile(io.BytesIO(dados))
    ult = {}
    for r in _csv(zf, zf.namelist()[0]):
        cnpj = _cnpj(r.get("CNPJ_FUNDO_CLASSE") or r.get("CNPJ_FUNDO"))
        sub = r.get("ID_SUBCLASSE") or ""
        if sub:
            if sub not in uni["subs"]:
                continue
            chave = f"{cnpj}#{sub}"
        elif cnpj in uni["classes"]:
            chave = cnpj
        else:
            continue
        try:
            q = float(r["VL_QUOTA"])
        except ValueError:
            continue
        d = r["DT_COMPTC"]
        if q > 0 and (chave not in ult or d >= ult[chave][0]):
            ult[chave] = (d, q)
    return {k: v[1] for k, v in ult.items()}


def _rentab_fidc(ym: int, uni: dict, cache: dict) -> dict:
    """(cnpj|série) -> rentabilidade do mês em %, informe mensal dos FIDCs."""
    ano = ym // 100
    atual = _baixar(f"{CVM}/FIDC/DOC/INF_MENSAL/DADOS/inf_mensal_fidc_{ym}.zip")
    if atual is None:
        if ano not in cache:  # 2021 a 2024 vêm em um zip por ano, na pasta HIST
            cache[ano] = _baixar(f"{CVM}/FIDC/DOC/INF_MENSAL/DADOS/HIST/inf_mensal_fidc_{ano}.zip", timeout=300) or b""
        dados = cache[ano]
    else:
        dados = atual
    if not dados:
        return {}
    zf = zipfile.ZipFile(io.BytesIO(dados))
    alvo = [n for n in zf.namelist() if re.search(rf"tab_X_3_{ym}\.csv$", n)]
    saida = {}
    for n in alvo:
        for r in _csv(zf, n):
            cnpj = _cnpj(r.get("CNPJ_FUNDO_CLASSE") or r.get("CNPJ_FUNDO"))
            if cnpj not in uni["classes"]:
                continue
            try:
                saida[f"{cnpj}|{' '.join(r['TAB_X_CLASSE_SERIE'].split())}"] = float(r["TAB_X_VL_RENTAB_MES"])
            except ValueError:
                continue
    return saida


def _carregar_existente() -> dict:
    """chave -> {aaaamm: retorno em 0,01%}, lido dos arquivos já gravados."""
    saida = {}
    for p in (SAIDA / "fundos").glob("*.json"):
        for chave, s in json.loads(p.read_text(encoding="utf-8")).items():
            m = s["i"]
            saida[chave] = {}
            for r in s["r"]:
                saida[chave][m] = r
                m = m + 89 if m % 100 == 12 else m + 1
    return saida


def _familia(nome: str) -> str:
    n = nome.lower()
    for f in ("senior", "sênior", "mezanino", "subordinad"):
        if f in n:
            return f.replace("sênior", "senior")
    return ""


def _emendar_series_renomeadas(retornos: dict) -> None:
    """FIDC que renomeia a série (ex.: "Subclasse Senior" vira "Subclasse Senior Subclasse 1") quebra a série em duas:
    a antiga para e a nova começa curta. Junta as duas quando a nova começa no mês seguinte ao fim da antiga,
    no mesmo CNPJ e na mesma família (sênior, mezanino ou subordinada), com um único par possível."""
    grupos = {}
    for chave in retornos:
        if "|" in chave and "#" not in chave:
            cnpj, nome = chave.split("|", 1)
            if _familia(nome):
                grupos.setdefault((cnpj, _familia(nome)), []).append(chave)
    for chaves in grupos.values():
        for nova in chaves:
            if nova not in retornos or not retornos[nova]:
                continue
            ini = min(retornos[nova])
            antigas = [c for c in chaves if c != nova and c in retornos and retornos[c] and max(retornos[c]) == _mes_ant(ini)]
            novas = [c for c in chaves if c in retornos and retornos[c] and min(retornos[c]) == ini]
            if len(antigas) == 1 and len(novas) == 1:
                retornos[antigas[0]].update(retornos.pop(nova))


def coletar_fundos(completo: bool) -> None:
    uni = _universo()
    hoje = date.today()
    fim = hoje.year * 100 + hoje.month
    retornos = {} if completo else _carregar_existente()
    meses = _meses(INICIO, fim) if completo else _meses(_mes_ant(fim, 3), fim)
    print(f"fundos: {len(uni['classes'])} classes no cadastro, meses {meses[0]} a {meses[-1]}")

    quotas = {}  # aaaamm -> chave -> cota
    for ym in meses:
        quotas[ym] = _quotas_fif(ym, uni)
        print(f"  FIF {ym}: {len(quotas[ym])} cotas")
    for ym in meses[1:]:
        for chave, q in quotas[ym].items():
            ant = quotas[_mes_ant(ym)].get(chave)
            if ant:
                retornos.setdefault(chave, {})[ym] = round((q / ant - 1) * 10000)

    cache = {}
    for ym in (meses if completo else meses[1:]):
        if ym < 202101:
            continue
        rent = _rentab_fidc(ym, uni, cache)
        print(f"  FIDC {ym}: {len(rent)} séries")
        for chave, pct in rent.items():
            retornos.setdefault(chave, {})[ym] = round(pct * 100)

    _emendar_series_renomeadas(retornos)
    # série contínua até o último mês com dado; descarta o que tem pouco histórico, está parado ou tem retorno absurdo
    ultimo = max((max(s) for s in retornos.values() if s), default=0)
    indice, shards = [], {}
    for chave, s in retornos.items():
        fim_s = max(s)
        if fim_s < _mes_ant(ultimo, 2):
            continue
        i = fim_s
        while _mes_ant(i) in s:
            i = _mes_ant(i)
        r = [s[m] for m in _meses(i, fim_s)]
        if len(r) < MIN_MESES or max(abs(x) for x in r) > 10000:
            continue
        cnpj = chave.split("#")[0].split("|")[0]
        if cnpj not in uni["classes"] or ("#" in chave and chave.split("#")[1] not in uni["subs"]):
            continue  # fundo que saiu do cadastro (encerrado ou exclusivo): não entra mais
        info = uni["classes"][cnpj]
        nome = info["n"]
        if "#" in chave:
            nome = uni["subs"][chave.split("#")[1]][1]
        elif "|" in chave:
            nome = f"{nome} — {chave.split('|')[1]}"
        shards.setdefault(cnpj[:2], {})[chave] = {"i": i, "r": r}
        indice.append([chave, nome, info["t"], info["c"], i, len(r)])
    indice.sort(key=lambda x: x[1])
    for sufixo, dic in shards.items():
        _gravar(SAIDA / "fundos" / f"{sufixo}.json", dic)
    for p in (SAIDA / "fundos").glob("*.json"):
        if p.stem not in shards:
            p.unlink()
    _gravar(SAIDA / "fundos_idx.json", {"gerado": hoje.isoformat(), "ultimo": ultimo, "f": indice})
    print(f"fundos: {len(indice)} séries gravadas (último mês {ultimo})")


# ------------------------------------------------------------------ ações, FIIs e ETFs
ETFS = {"BOVA11": "iShares Ibovespa", "IVVB11": "iShares S&P 500", "SMAL11": "iShares Small Caps", "DIVO11": "It Now IDIV",
        "BOVV11": "It Now Ibovespa", "HASH11": "Hashdex Crypto", "GOLD11": "Trend Ouro", "NASD11": "Trend Nasdaq 100",
        "XINA11": "Trend China", "IMAB11": "iShares IMA-B", "B5P211": "It Now IMA-B 5", "IRFM11": "It Now IRF-M",
        "FIXA11": "It Now Pré", "MATB11": "It Now Materiais Básicos", "FIND11": "It Now Financeiro", "GOVE11": "It Now IGCT",
        "ECOO11": "iShares ICO2", "SPXI11": "iShares S&P 500", "WRLD11": "Trend Global", "ACWI11": "Trend ACWI"}
INDICES_B3 = ["IBOV", "IDIV", "SMLL", "IFIX"]


def _componentes(indice: str) -> list:
    p = json.dumps({"language": "pt-br", "pageNumber": 1, "pageSize": 200, "index": indice, "segment": "1"}, separators=(",", ":"))
    url = "https://sistemaswebb3-listados.b3.com.br/indexProxy/indexCall/GetPortfolioDay/" + base64.b64encode(p.encode()).decode()
    dados = _baixar(url, timeout=60)
    return json.loads(dados)["results"] if dados else []


def _yahoo_mensal(ticker: str) -> dict | None:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}.SA?range=max&interval=1mo&events=div"
    dados = _baixar(url, tentativas=2, timeout=60)
    if not dados:
        return None
    try:
        r = json.loads(dados)["chart"]["result"][0]
        ts, adj = r["timestamp"], r["indicators"]["adjclose"][0]["adjclose"]
    except (KeyError, IndexError, TypeError):
        return None
    mes = {}
    for t, v in zip(ts, adj):
        if v:
            d = datetime.fromtimestamp(t, timezone.utc)
            mes[d.year * 100 + d.month] = v
    if len(mes) < MIN_MESES:
        return None
    ini = min(mes)
    seq = [mes.get(m) for m in _meses(ini, max(mes))]
    for k in range(1, len(seq)):  # mês sem barra: repete o anterior
        if seq[k] is None:
            seq[k] = seq[k - 1]
    return {"i": ini, "v": [round(x, 4) for x in seq]}


def _yahoo_diario(ticker: str, cal: list) -> list | None:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}.SA?range=5y&interval=1d&events=div"
    dados = _baixar(url, tentativas=2, timeout=60)
    if not dados:
        return None
    try:
        r = json.loads(dados)["chart"]["result"][0]
        ts, adj = r["timestamp"], r["indicators"]["adjclose"][0]["adjclose"]
    except (KeyError, IndexError, TypeError):
        return None
    niv = {}
    for t, v in zip(ts, adj):
        if v:
            d = datetime.fromtimestamp(t, timezone.utc)
            niv[d.year * 10000 + d.month * 100 + d.day] = v
    if len(niv) < 60:
        return None
    return _retornos_dia(cal, niv)


def coletar_acoes() -> None:
    papeis = {}
    for ind in INDICES_B3:
        for c in _componentes(ind):
            cod = c["cod"].strip()
            nome = " ".join(c["asset"].split())
            papeis.setdefault(cod, {"n": nome, "k": "FII" if ind == "IFIX" else "Ação"})
        print(f"  {ind}: {len(papeis)} papéis até aqui")
    for cod, nome in ETFS.items():
        papeis.setdefault(cod, {"n": nome, "k": "ETF"})
    saida = {}
    cal = _calendario()
    (SAIDA / "diario" / "acoes").mkdir(parents=True, exist_ok=True)
    _gravar(SAIDA / "diario" / "cal.json", {"gerado": date.today().isoformat(), "d": cal})
    for cod, info in sorted(papeis.items()):
        s = _yahoo_mensal(cod)
        if s:
            saida[cod] = {**info, **s}
            time.sleep(0.4)
            dia = _yahoo_diario(cod, cal) if cal else None
            if dia:
                _gravar(SAIDA / "diario" / "acoes" / f"{cod}.json", {"r": dia})
        time.sleep(0.4)
    if len(saida) < 100:
        raise RuntimeError(f"só {len(saida)} papéis com histórico; mantendo o arquivo anterior")
    _gravar(SAIDA / "acoes.json", {"gerado": date.today().isoformat(), "a": saida})
    print(f"acoes: {len(saida)} de {len(papeis)} papéis gravados")


# ------------------------------------------------------------------ índices
def _csv_mercado(nome: str) -> list:
    with open(RAIZ / "dados" / "mercado" / f"{nome}.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _mensal(pares: list, ptax: dict | None = None) -> dict:
    """[(data iso, valor)] -> último valor de cada mês (em reais se ptax vier)."""
    mes = {}
    for d, v in pares:
        if v in ("", None):
            continue
        x = float(v)
        if ptax:
            x *= ptax[d]
        mes[int(d[:4]) * 100 + int(d[5:7])] = x
    ini = min(mes)
    seq = [mes.get(m) for m in _meses(ini, max(mes))]
    for k in range(1, len(seq)):
        if seq[k] is None:
            seq[k] = seq[k - 1]
    return {"i": ini, "v": [round(x, 4) for x in seq]}


NDIAS = 1260  # ~5 anos de pregões


def _calendario() -> list:
    """Datas (aaaammdd) dos últimos NDIAS pregões, pelo Ibovespa."""
    ds = [int(r["data"].replace("-", "")) for r in _csv_mercado("ibovespa") if r["fechamento"]]
    return ds[-NDIAS:]


def _retornos_dia(cal: list, serie: dict) -> list:
    """{aaaammdd: nível} -> retorno de cada pregão do calendário (de 1 em diante), em 0,01%; sem dado, 0."""
    ult, out = None, []
    for d in cal:
        v = serie.get(d)
        if v is None:
            v = ult
        out.append(v)
        if v is not None:
            ult = v
    r = []
    for k in range(1, len(cal)):
        a, b = out[k - 1], out[k]
        r.append(round((b / a - 1) * 10000) if a and b else 0)
    return r


def coletar_diario_indices() -> None:
    cal = _calendario()
    ini = cal[0]
    fx = {}
    with open(RAIZ / "dados" / "bcb" / "ptax_venda.csv", encoding="utf-8", newline="") as f:
        pt = [(int(r["data"].replace("-", "")), float(r["valor"])) for r in csv.DictReader(f)]
    ult_fx, k = None, 0
    pt.sort()
    for d in cal:
        while k < len(pt) and pt[k][0] <= d:
            ult_fx = pt[k][1]
            k += 1
        fx[d] = ult_fx

    def nivel(nome, coluna="fechamento", dolar=False):
        o = {}
        for r in _csv_mercado(nome):
            if r[coluna] in ("", None):
                continue
            d = int(r["data"].replace("-", ""))
            if d >= ini:
                o[d] = float(r[coluna]) * (fx.get(d) or 1 if dolar else 1)
        return o

    series = {
        "IBOV": nivel("ibovespa"), "IFIX": nivel("indices_b3", "IFIX"), "IDIV": nivel("indices_b3", "IDIV"),
        "SMLL": nivel("smal11"), "SP500": nivel("sp500tr_usd", dolar=True), "OURO": nivel("ouro_usd", dolar=True),
        "IRFM": nivel("ima", "IRF-M"), "IMAB5": nivel("ima", "IMA-B 5"), "IMAB5M": nivel("ima", "IMA-B 5+"),
        "IMAB": nivel("ima", "IMA-B"), "IMAS": nivel("ima", "IMA-S"), "IHFA": nivel("ihfa", "IHFA"),
        "IDADI": nivel("ida", "IDA-DI"), "IDAIPCA": nivel("ida", "IDA-IPCA"),
    }
    saida = {k: _retornos_dia(cal, v) for k, v in series.items() if len(v) > 100}
    cdi = {}
    with open(RAIZ / "dados" / "bcb" / "cdi_diario.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            cdi[int(r["data"].replace("-", ""))] = float(r["valor"])
    ult_c, cd = 0.0, []
    for d in cal[1:]:
        ult_c = cdi.get(d, ult_c)  # dia ainda sem CDI publicado: repete o último
        cd.append(round(ult_c * 1e6))
    saida["CDI"] = cd
    (SAIDA / "diario").mkdir(parents=True, exist_ok=True)
    _gravar(SAIDA / "diario" / "cal.json", {"gerado": date.today().isoformat(), "d": cal})
    _gravar(SAIDA / "diario" / "idx.json", {"gerado": date.today().isoformat(), "x": saida})
    print(f"diario: {len(saida)} índices, {len(cal)} pregões")


def coletar_indices() -> None:
    with open(RAIZ / "dados" / "bcb" / "ptax_venda.csv", encoding="utf-8", newline="") as f:
        ptax_bruto = [(r["data"], float(r["valor"])) for r in csv.DictReader(f)]
    ptax, ult = {}, None
    for d, v in ptax_bruto:
        ptax[d] = ult = v
    def em_reais(nome: str) -> dict:
        """Série em dólar para reais; no dia sem PTAX vale a última anterior."""
        linhas = _csv_mercado(nome)
        fx, pt, k = {}, sorted(ptax), 0
        ult_p = None
        for r in linhas:
            while k < len(pt) and pt[k] <= r["data"]:
                ult_p = ptax[pt[k]]
                k += 1
            if ult_p:
                fx[r["data"]] = ult_p
        return _mensal([(r["data"], r["fechamento"]) for r in linhas if r["data"] in fx], fx)

    def col(nome: str, coluna: str) -> dict:
        return _mensal([(r["data"], r[coluna]) for r in _csv_mercado(nome)])

    ima = lambda c: col("ima", c)
    saida = {
        "IBOV": {"n": "Ibovespa", **_mensal([(r["data"], r["fechamento"]) for r in _csv_mercado("ibovespa")])},
        "IFIX": {"n": "IFIX (fundos imobiliários)", **col("indices_b3", "IFIX")},
        "IDIV": {"n": "IDIV (dividendos)", **col("indices_b3", "IDIV")},
        "SMLL": {"n": "SMAL11 (small caps)", **_mensal([(r["data"], r["fechamento"]) for r in _csv_mercado("smal11")])},
        "SP500": {"n": "S&P 500 com dividendos (em reais)", **em_reais("sp500tr_usd")},
        "OURO": {"n": "Ouro (em reais)", **em_reais("ouro_usd")},
        "IRFM": {"n": "IRF-M (prefixados)", **ima("IRF-M")},
        "IMAB5": {"n": "IMA-B 5 (IPCA+ até 5 anos)", **ima("IMA-B 5")},
        "IMAB5M": {"n": "IMA-B 5+ (IPCA+ acima de 5 anos)", **ima("IMA-B 5+")},
        "IMAB": {"n": "IMA-B (IPCA+)", **ima("IMA-B")},
        "IMAS": {"n": "IMA-S (Selic)", **ima("IMA-S")},
        "IHFA": {"n": "IHFA (multimercados)", **col("ihfa", "IHFA")},
        "IDADI": {"n": "IDA-DI (debêntures CDI)", **col("ida", "IDA-DI")},
        "IDAIPCA": {"n": "IDA-IPCA (debêntures IPCA+)", **col("ida", "IDA-IPCA")},
    }
    _gravar(SAIDA / "indices.json", {"gerado": date.today().isoformat(), "x": saida})
    print(f"indices: {len(saida)} gravados")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    partes = args or ["indices", "acoes", "fundos"]
    erros = 0
    for parte in partes:
        try:
            if parte == "fundos":
                coletar_fundos("--completo" in sys.argv)
            elif parte == "acoes":
                coletar_acoes()
            elif parte == "indices":
                coletar_indices()
                coletar_diario_indices()
        except Exception as e:  # uma parte falhar não derruba as outras
            erros += 1
            print(f"ERRO em {parte}: {e}", file=sys.stderr)
    sys.exit(1 if erros == len(partes) else 0)
