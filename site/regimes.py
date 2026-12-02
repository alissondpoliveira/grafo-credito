"""Regimes de juros e inflação (www.alissonprata.io/regimes), linha de estudo do Alisson, 02/12/2026.

Cada dia útil desde 2005 cai em um de quatro regimes, cruzando dois sinais públicos:
- Juros: LTN de 1 ano (coletor/tesouro_ltn.py) contra a Selic meta (SGS 432). Corte quando a LTN fica 0,5 p.p. ou
  mais abaixo da Selic; alta quando fica 0,5 p.p. ou mais acima; entre as duas, mantém o estado anterior.
- Inflação: IPCA de 12 meses contra o IPCA de 36 meses anualizado (SGS 433). Subindo quando o de 12 meses é maior.
  O IPCA de um mês só entra no dia 15 do mês seguinte, depois da divulgação do IBGE.

Retorno por regime: o retorno do Ibovespa (coletor/ibovespa.py) e do CDI entre dois pregões vai para o regime do
pregão anterior, o último conhecido no momento da decisão. Retorno real descontado pelo IPCA do mês, distribuído
pelos dias úteis do mês; o cálculo para no último mês com IPCA publicado.

Decisões do Alisson em 02/12/2026: página descritiva, sem recomendação; metodologia própria e publicada inteira;
LTN de 1 ano no lugar do swap de 360 dias (descontinuado no SGS em 2019); banda de 0,5 p.p. no sinal de juros.
"""

import csv
import json
import math
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BCB = RAIZ / "dados" / "bcb"
BANDA = 0.5
DIA_IPCA = 15
INICIO = date(2005, 1, 1)

# código: (inflação subindo?, juros em corte?)
REGIMES = {"R1": (False, True), "R2": (False, False), "R3": (True, True), "R4": (True, False)}
NOME = {"R1": "Inflação caindo, juros em corte", "R2": "Inflação caindo, juros em alta",
        "R3": "Inflação subindo, juros em corte", "R4": "Inflação subindo, juros em alta"}
COR = {"R1": "--s3", "R2": "--s1", "R3": "--s4", "R4": "--s8"}


def _csv(p: Path) -> list[dict]:
    with p.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _d(s: str) -> date:
    return date.fromisoformat(s)


def _br(d: date) -> str:
    return f"{d:%d/%m/%Y}"


def _n(v: float, c: int = 1, sinal: bool = False) -> str:
    s = f"{v:+.{c}f}" if sinal else f"{v:.{c}f}"
    return s.replace("-", "−").replace(".", ",")


def _pct(v: float | None, c: int = 1, sinal: bool = True) -> str:
    return "–" if v is None else _n(v * 100, c, sinal) + "%"


def _codigo(infl_sobe: bool, corte: bool) -> str:
    return next(k for k, v in REGIMES.items() if v == (infl_sobe, corte))


def calcular() -> dict | None:
    try:
        selic_l = [(_d(r["data"]), float(r["valor"])) for r in _csv(BCB / "selic_meta.csv") if r["valor"]]
        ltn = {_d(r["data"]): float(r["taxa"]) for r in _csv(RAIZ / "dados" / "tesouro" / "ltn_1ano.csv")}
        ibov = [(_d(r["data"]), float(r["fechamento"])) for r in _csv(RAIZ / "dados" / "mercado" / "ibovespa.csv")]
        ipca_l = [(_d(r["data"]), float(r["valor"])) for r in _csv(BCB / "ipca_mensal_calc.csv")]
        cdi_l = [(_d(r["data"]), float(r["valor"])) for r in _csv(BCB / "cdi_diario.csv")]
    except FileNotFoundError:
        return None
    ultimo_cdi = cdi_l[-1][0]
    grade = [(d, p) for d, p in ibov if INICIO <= d <= ultimo_cdi]

    # Selic meta vigente em cada dia (a série tem data futura até a próxima reunião do Copom)
    selic, i_s, atual = {}, 0, None
    for d, _ in grade:
        while i_s < len(selic_l) and selic_l[i_s][0] <= d:
            atual = selic_l[i_s][1]
            i_s += 1
        selic[d] = atual

    # IPCA: 12 meses e 36 meses anualizado de cada mês, e a data em que o mês passa a valer
    nivel = [1.0]
    for _, v in ipca_l:
        nivel.append(nivel[-1] * (1 + v / 100))
    meses = []  # (vale_desde, mês, ipca12, ipca36aa)
    for k in range(35, len(ipca_l)):
        m = ipca_l[k][0]
        prox = date(m.year + (m.month == 12), m.month % 12 + 1, DIA_IPCA)
        meses.append((prox, m, nivel[k + 1] / nivel[k - 11] - 1, (nivel[k + 1] / nivel[k - 35]) ** (1 / 3) - 1))
    ipca_mes = {(d.year, d.month): v / 100 for d, v in ipca_l}

    # estados diários
    dias = []
    est_j = None
    i_m, mes_atual = 0, None
    for d, p in grade:
        if d in ltn:
            sp = ltn[d] - selic[d]
            if sp <= -BANDA:
                est_j = True
            elif sp >= BANDA:
                est_j = False
        while i_m < len(meses) and meses[i_m][0] <= d:
            mes_atual = meses[i_m]
            i_m += 1
        inf = None if mes_atual is None else mes_atual[2] > mes_atual[3]
        reg = None if est_j is None or inf is None else _codigo(inf, est_j)
        dias.append({"d": d, "ibov": p, "selic": selic[d], "ltn": ltn.get(d), "corte": est_j, "sobe": inf, "reg": reg,
                     "i12": mes_atual and mes_atual[2], "i36": mes_atual and mes_atual[3], "mes": mes_atual and mes_atual[1]})

    # retorno entre pregões, atribuído ao regime do pregão anterior
    du_mes = {}
    for d, _ in cdi_l:
        du_mes[(d.year, d.month)] = du_mes.get((d.year, d.month), 0) + 1
    cdi_pos = {d: i for i, (d, _) in enumerate(cdi_l)}
    ultimo_ipca = ipca_l[-1][0]
    acum = {}  # chave -> [du, log ibov, log cdi, log ipca]
    for a, b in zip(dias, dias[1:]):
        if a["reg"] is None or a["d"] not in cdi_pos:
            continue
        fat_cdi = fat_ipca = 0.0
        du = 0
        i = cdi_pos[a["d"]]
        while i < len(cdi_l) and cdi_l[i][0] < b["d"]:
            k = (cdi_l[i][0].year, cdi_l[i][0].month)
            fat_cdi += math.log1p(cdi_l[i][1] / 100)
            fat_ipca += math.log1p(ipca_mes[k]) / du_mes[k] if k in ipca_mes else math.nan
            du += 1
            i += 1
        if not du or math.isnan(fat_ipca):
            continue
        fat_ibov = math.log(b["ibov"] / a["ibov"])
        for chave in (a["reg"], "J" + str(a["corte"]), "I" + str(a["sobe"]), "total"):
            x = acum.setdefault(chave, [0, 0.0, 0.0, 0.0])
            x[0] += du
            x[1] += fat_ibov
            x[2] += fat_cdi
            x[3] += fat_ipca
    total_du = acum["total"][0]

    def anual(chave):
        if chave not in acum:
            return None
        du, li, lc, lp = acum[chave]
        aa = lambda l: math.exp(l * 252 / du) - 1
        return {"du": du, "fracao": du / total_du, "ibov": aa(li), "cdi": aa(lc), "ipca": aa(lp),
                "ibov_real": aa(li - lp), "cdi_real": aa(lc - lp), "premio": aa(li - lc)}

    # episódios de cada regime e transições
    eps = []
    for x in dias:
        if x["reg"] is None:
            continue
        if not eps or eps[-1]["reg"] != x["reg"]:
            eps.append({"reg": x["reg"], "ini": x["d"], "fim": x["d"], "p0": x["ibov"], "p1": x["ibov"]})
        eps[-1]["fim"], eps[-1]["p1"] = x["d"], x["ibov"]
    cdi_ac = {}
    s = 0.0
    for d, v in cdi_l:
        cdi_ac[d] = s
        s += math.log1p(v / 100)
    for k, e in enumerate(eps):
        fim = eps[k + 1]["ini"] if k + 1 < len(eps) else dias[-1]["d"]
        e["fim_efetivo"] = fim
        e["corridos"] = (fim - e["ini"]).days
        e["aberto"] = k + 1 == len(eps)
        p1 = eps[k + 1]["p0"] if k + 1 < len(eps) else e["p1"]
        e["ibov_ac"] = p1 / e["p0"] - 1
        e["cdi_ac"] = math.exp(cdi_ac.get(fim, s) - cdi_ac.get(e["ini"], 0)) - 1 if e["ini"] in cdi_ac else None
    trans = {}
    for a, b in zip(eps, eps[1:]):
        trans[(a["reg"], b["reg"])] = trans.get((a["reg"], b["reg"]), 0) + 1

    # trocas de estado de cada sinal (para a contagem de ciclos e o "desde quando")
    def inicio_estado(campo):
        ini = None
        for a, b in zip(dias, dias[1:]):
            if b[campo] is not None and b[campo] != a[campo]:
                ini = b["d"]
        return ini

    ciclos = lambda campo: sum(1 for a, b in zip(dias, dias[1:]) if a[campo] is not None and b[campo] != a[campo]) + 1

    # sinal de juros sem a banda, só para mostrar por que ela existe
    bruto = [(x["d"], x["ltn"] < x["selic"]) for x in dias if x["ltn"] is not None]
    trocas = [i for i in range(1, len(bruto)) if bruto[i][1] != bruto[i - 1][1]]
    curtos = sum(1 for a, b in zip(trocas, trocas[1:]) if (bruto[b][0] - bruto[a][0]).days < 20)

    hoje = dias[-1]
    ultimo_ltn = next(x for x in reversed(dias) if x["ltn"] is not None)
    return {"dias": dias, "acum": {k: anual(k) for k in list(REGIMES) + ["JTrue", "JFalse", "ITrue", "IFalse", "total"]},
            "eps": eps, "trans": trans, "hoje": hoje, "ltn_ref": ultimo_ltn, "ini_juros": inicio_estado("corte"),
            "ini_infl": inicio_estado("sobe"), "ciclos_juros": ciclos("corte"), "ciclos_infl": ciclos("sobe"),
            "ultimo_ipca": ultimo_ipca, "sem_banda": (len(trocas), curtos), "primeiro": next(x["d"] for x in dias if x["reg"])}


def dados_grafico(r: dict) -> dict:
    """Uma amostra por semana (toda sexta ou o último pregão da semana) e o último dia."""
    sem = []
    for x in r["dias"]:
        if x["reg"] is None:
            continue
        if sem and sem[-1]["d"].isocalendar()[:2] == x["d"].isocalendar()[:2]:
            sem[-1] = x
        else:
            sem.append(x)
    arred = lambda v, c=2: None if v is None else round(v, c)
    ultimo_ltn = None
    ltn = []
    for x in sem:
        ultimo_ltn = x["ltn"] if x["ltn"] is not None else ultimo_ltn
        ltn.append(arred(ultimo_ltn))
    return {"d": [int(x["d"].strftime("%Y%m%d")) for x in sem], "selic": [x["selic"] for x in sem], "ltn": ltn,
            "i12": [arred(x["i12"] * 100) for x in sem], "i36": [arred(x["i36"] * 100) for x in sem],
            "ibov": [round(x["ibov"]) for x in sem], "reg": [x["reg"] for x in sem],
            "corte": [1 if x["corte"] else 0 for x in sem], "sobe": [1 if x["sobe"] else 0 for x in sem]}


# ------------------------------------------------------------------ classes de ativos por regime

CLASSES = [("cdi", "CDI"), ("prefixado", "Tesouro Prefixado, 2 anos"), ("ipca", "Tesouro IPCA+, 5 anos"),
           ("ibov", "Ibovespa"), ("smal", "Small caps (SMAL11)"), ("dolar", "Dólar (PTAX)")]

# lógica econômica de cada regime (o que se espera), separada do que a amostra mostrou
LOGICA = {
    "R1": "Juros nominais e reais em queda valorizam os ativos de prazo longo: prefixados e IPCA+ ganham com o fechamento da curva, e a bolsa ganha com a taxa de desconto e o custo da dívida das empresas menores.",
    "R2": "O mercado ainda precifica Selic maior: o pós-fixado paga juro real alto, e títulos longos sofrem enquanto a curva abre. A bolsa depende de quanto do aperto já está no preço; a virada para corte costuma vir deste regime.",
    "R3": "O juro real esperado cai com a inflação acima da tendência: títulos atrelados à inflação protegem o poder de compra e a bolsa reage ao afrouxamento, enquanto o prefixado perde se a inflação surpreender.",
    "R4": "Inflação e juros subindo juntos: o CDI acompanha a Selic e protege; prefixados e bolsa perdem com a taxa de desconto maior, e o dólar tende a funcionar como proteção em choques.",
}


def _serie_csv(caminho: Path, col: str) -> tuple[list, list]:
    linhas = [(_d(r["data"]), float(r[col])) for r in _csv(caminho) if r.get(col)]
    return [d for d, _ in linhas], [v for _, v in linhas]


def _no_dia(serie: tuple[list, list], d: date) -> float | None:
    import bisect
    i = bisect.bisect_right(serie[0], d) - 1
    return serie[1][i] if i >= 0 else None


def classes(r: dict) -> dict | None:
    """Retorno real anualizado e episódios acima do CDI, por classe e por regime."""
    try:
        cdi_l = [(_d(x["data"]), float(x["valor"])) for x in _csv(BCB / "cdi_diario.csv")]
        ipca_l = {(_d(x["data"]).year, _d(x["data"]).month): float(x["valor"]) / 100 for x in _csv(BCB / "ipca_mensal_calc.csv")}
        series = {"smal": _serie_csv(RAIZ / "dados" / "mercado" / "smal11.csv", "fechamento"),
                  "dolar": _serie_csv(BCB / "ptax_venda.csv", "valor"),
                  "prefixado": _serie_csv(RAIZ / "dados" / "tesouro" / "indices_td.csv", "prefixado"),
                  "ipca": _serie_csv(RAIZ / "dados" / "tesouro" / "indices_td.csv", "ipca")}
    except FileNotFoundError:
        return None
    # CDI e IPCA como número-índice no início de cada dia útil (o CDI do dia d rende de d ao dia útil seguinte)
    du_mes = {}
    for d, _ in cdi_l:
        du_mes[(d.year, d.month)] = du_mes.get((d.year, d.month), 0) + 1
    datas, n_cdi, n_ipca = [], [], []
    a, b = 1.0, 1.0
    for d, v in cdi_l:
        datas.append(d)
        n_cdi.append(a)
        n_ipca.append(b)
        a *= 1 + v / 100
        k = (d.year, d.month)
        b = b * (1 + ipca_l[k]) ** (1 / du_mes[k]) if k in ipca_l and b is not None else None
    series["cdi"] = (datas, n_cdi)
    series["_ipca"] = (datas, n_ipca)
    series["ibov"] = ([x["d"] for x in r["dias"]], [x["ibov"] for x in r["dias"]])
    pos_cdi = {d: i for i, d in enumerate(datas)}

    acum = {}  # (regime, classe) -> [du, log classe, log ipca, log cdi]
    for x, y in zip(r["dias"], r["dias"][1:]):
        if x["reg"] is None or x["d"] not in pos_cdi or y["d"] not in pos_cdi:
            continue
        p0, p1 = _no_dia(series["_ipca"], x["d"]), _no_dia(series["_ipca"], y["d"])
        if p0 is None or p1 is None:
            continue
        du = pos_cdi[y["d"]] - pos_cdi[x["d"]]
        c0, c1 = _no_dia(series["cdi"], x["d"]), _no_dia(series["cdi"], y["d"])
        for k, _ in CLASSES:
            v0, v1 = _no_dia(series[k], x["d"]), _no_dia(series[k], y["d"])
            if v0 is None or v1 is None or (k == "smal" and x["d"] < series["smal"][0][0]) or \
                    (k in ("prefixado", "ipca") and x["d"] < series[k][0][0]):
                continue
            s = acum.setdefault((x["reg"], k), [0, 0.0, 0.0, 0.0])
            s[0] += du
            s[1] += math.log(v1 / v0)
            s[2] += math.log(p1 / p0)
            s[3] += math.log(c1 / c0)
    out = {}
    for reg in REGIMES:
        out[reg] = {}
        feitos = [e for e in r["eps"] if e["reg"] == reg and not e["aberto"]]
        for k, nome in CLASSES:
            s = acum.get((reg, k))
            if not s or s[0] < 21:
                out[reg][k] = None
                continue
            aa = lambda l: math.exp(l * 252 / s[0]) - 1
            vence = n = 0
            for e in feitos:
                v0, v1 = _no_dia(series[k], e["ini"]), _no_dia(series[k], e["fim_efetivo"])
                c0, c1 = _no_dia(series["cdi"], e["ini"]), _no_dia(series["cdi"], e["fim_efetivo"])
                if None in (v0, v1, c0, c1) or e["ini"] < series[k][0][0]:
                    continue
                n += 1
                vence += v1 / v0 > c1 / c0
            out[reg][k] = {"real": aa(s[1] - s[2]), "sobre_cdi": aa(s[1] - s[3]), "vence": vence, "n": n, "du": s[0]}
    inicio = {k: series[k][0][0] for k, _ in CLASSES}
    return {"tab": out, "inicio": inicio}


# ------------------------------------------------------------------ índice de sentimento

COMPONENTES = [("abaixo_mm200", -1, "Ações abaixo da média de 200 dias", "%"),
               ("max_min_52s", 1, "Máximas menos mínimas de 52 semanas", "p.p."),
               ("mcclellan_vol", 1, "Oscilador de volume McClellan", ""),
               ("baixo_risco_3m", -1, "Fator baixo risco em 3 meses", "p.p.")]
JANELA_Z = 504
ZONAS = [(15, "Pessimismo extremo"), (35, "Pessimismo"), (65, "Neutro"), (85, "Otimismo"), (101, "Otimismo extremo")]


def _zona(v: float) -> str:
    return next(nome for lim, nome in ZONAS if v < lim)


def sentimento(r: dict) -> dict | None:
    arq = RAIZ / "dados" / "b3" / "sentimento_componentes.csv"
    if not arq.exists():
        return None
    linhas = _csv(arq)
    datas = [_d(x["data"]) for x in linhas]
    z = {}
    for col, sinal, _, _ in COMPONENTES:
        vals = [(i, float(x[col])) for i, x in enumerate(linhas) if x[col]]
        s1 = s2 = 0.0
        fila = []
        for i, v in vals:
            fila.append(v)
            s1 += v
            s2 += v * v
            if len(fila) > JANELA_Z:
                o = fila.pop(0)
                s1 -= o
                s2 -= o * o
            if len(fila) == JANELA_Z:
                m = s1 / JANELA_Z
                dp = math.sqrt(max(s2 / JANELA_Z - m * m, 1e-12))
                z.setdefault(i, {})[col] = (v - m) / dp
    serie = []
    for i, d in enumerate(datas):
        zs = z.get(i, {})
        if len(zs) < 3:
            continue
        comp = sum(s * zs[c] for c, s, _, _ in COMPONENTES if c in zs) / len(zs)
        serie.append((d, comp, min(100.0, max(0.0, (comp + 2) / 4 * 100)), i))
    if not serie:
        return None

    # Ibovespa 60 pregões depois de entrar numa zona extrema (eventos separados por 60 pregões)
    ibov = _csv(RAIZ / "dados" / "mercado" / "ibovespa.csv")
    ib_d = [_d(x["data"]) for x in ibov]
    ib_v = [float(x["fechamento"]) for x in ibov]
    pos = {d: i for i, d in enumerate(ib_d)}

    def depois(d, n=60):
        i = pos.get(d)
        return ib_v[i + n] / ib_v[i] - 1 if i is not None and i + n < len(ib_v) else None

    def eventos(cond):
        out, ultimo = [], -10 ** 9
        for k, (d, _, v, _) in enumerate(serie):
            if cond(v) and (k == 0 or not cond(serie[k - 1][2])) and k - ultimo >= 60:
                ultimo = k
                ret = depois(d)
                if ret is not None:
                    out.append(ret)
        return out

    todos = [x for x in (depois(d) for d, _, _, _ in serie) if x is not None]
    resumo = lambda xs: {"n": len(xs), "media": sum(xs) / len(xs) if xs else None,
                         "positivos": sum(x > 0 for x in xs) / len(xs) if xs else None}
    d, comp, v, i = serie[-1]
    atual = {"data": d, "z": comp, "valor": v, "zona": _zona(v), "comp": []}
    for col, sinal, nome, unid in COMPONENTES:
        bruto = linhas[i][col]
        zz = z.get(i, {}).get(col)
        atual["comp"].append({"nome": nome, "valor": float(bruto) if bruto else None, "unid": unid, "z": zz,
                              "contrib": None if zz is None else sinal * zz, "invertido": sinal < 0})
    reg_hoje = r["hoje"]["reg"]
    # semanal para o gráfico
    sem = []
    for d, _, v, _ in serie:
        if sem and sem[-1][0].isocalendar()[:2] == d.isocalendar()[:2]:
            sem[-1] = (d, v)
        else:
            sem.append((d, v))
    ib_sem = [_no_dia((ib_d, ib_v), d) for d, _ in sem]
    return {"atual": atual, "pess": resumo(eventos(lambda x: x <= 15)), "otim": resumo(eventos(lambda x: x >= 85)),
            "base": resumo(todos), "inicio": serie[0][0], "reg": reg_hoje,
            "graf": {"d": [int(d.strftime("%Y%m%d")) for d, _ in sem], "v": [round(v, 1) for _, v in sem],
                     "ibov": [round(x) for x in ib_sem]}}


# ------------------------------------------------------------------ empresas: qualidade contábil e crédito

def _spread(linha: dict) -> float | None:
    for c in ("spread_di_bps", "zspread_comparavel_bps"):
        if linha.get(c):
            return float(linha[c])
    return None


def empresas() -> dict | None:
    """Companhias abertas do painel de qualidade (beneish.alissonprata.io) com debênture no Grafo pelo CNPJ."""
    import urllib.request
    try:
        req = urllib.request.Request("https://beneish.alissonprata.io/dados.json", headers={"User-Agent": "alissonprata.io"})
        b = json.load(urllib.request.urlopen(req, timeout=60))
        g = json.loads((RAIZ / "site" / "public" / "grafo-credito" / "dados.json").read_text(encoding="utf-8"))
    except Exception as e:
        print(f"regimes: painel de empresas indisponível ({e})")
        return None
    arqs = sorted((RAIZ / "dados" / "derivados" / "precificacao").glob("????-??-??.csv"))
    hist = {}
    if len(arqs) > 21:
        ant = {x["codigo"]: _spread(x) for x in _csv(arqs[-22])}
        hoje = {x["codigo"]: _spread(x) for x in _csv(arqs[-1])}
        hist = {c: hoje[c] - ant[c] for c in hoje if hoje[c] is not None and ant.get(c) is not None}
    por_raiz = {}
    for a in g["ativos"].values():
        por_raiz.setdefault(a["cnpj"][:8], []).append(a)
    lista, valores = [], set()
    for e in b["empresas"]:
        debs = por_raiz.get(e["cnpj"][:8])
        if not debs or e.get("erro") or e.get("mscore") is None:
            continue
        zs = e.get("zscore") or {}
        item = {"t": e["ticker"], "n": e["nome"], "s": e.get("setor"), "m": e["mscore"], "al": e.get("alerta"),
                "ac": e.get("accrual"), "q": e.get("qualidade"), "z": zs.get("z"), "zz": zs.get("zona"),
                "deb": [{"c": a["codigo"], "ix": a["indexador"], "v": a["vencimento"], "g": a.get("garantia"),
                         "sp": a.get("spread"), "j": a.get("justo_pares"), "dv": a.get("desvio"), "dp": a.get("dp"),
                         "d21": hist.get(a["codigo"])} for a in sorted(debs, key=lambda a: a["vencimento"])]}
        if all(d["sp"] is None for d in item["deb"]):
            continue  # sem preço de mercado não há leitura de crédito
        valores |= {item["s"], item["al"], item["q"], item["zz"]} | {d["g"] for d in item["deb"]}
        lista.append(item)
    lista.sort(key=lambda x: x["n"])
    return {"lista": lista, "limiar": b.get("limiar", -1.78), "periodo": b.get("periodo", {}).get("fim"),
            "valores": sorted(v for v in valores if v), "datas_spread": [arqs[-22].stem, arqs[-1].stem] if hist else None}


# ------------------------------------------------------------------ página

def _diagrama(r: dict) -> str:
    """Quatro regimes em 2x2 (colunas: juros; linhas: inflação), com as transições entre vizinhos."""
    def circ(k):
        a = r["acum"][k]
        feitos = [e for e in r["eps"] if e["reg"] == k and not e["aberto"]]
        media = sum(e["corridos"] for e in feitos) / len(feitos) if feitos else 0
        n = sum(1 for e in r["eps"] if e["reg"] == k)
        atual = k == r["hoje"]["reg"]
        selo = '<div class="aqui">Estamos aqui</div>' if atual else ""
        return f"""<div class="circ{' atual' if atual else ''}" style="--c:var({COR[k]})">{selo}<div class="nome">{NOME[k]}</div>
<div class="grande">{_pct(a["ibov_real"], 1)}</div><div class="rot">Ibovespa real ao ano</div>
<div class="mini"><div><div class="rot">CDI real</div><b>{_pct(a["cdi_real"], 1)}</b></div><div><div class="rot">do tempo</div><b>{_pct(a["fracao"], 0, False)}</b></div></div>
<div class="linha">{n} episódios</div><div class="linha">duração média {media:.0f} dias</div></div>"""

    def seta(a, b, simbolo):
        ida, volta = r["trans"].get((a, b), 0), r["trans"].get((b, a), 0)
        return f'<div class="seta {simbolo}"><span>{simbolo == "h" and "→" or "↓"} {ida}</span><span>{simbolo == "h" and "←" or "↑"} {volta}</span></div>'

    diag1, diag2 = r["trans"].get(("R1", "R4"), 0) + r["trans"].get(("R4", "R1"), 0), r["trans"].get(("R2", "R3"), 0) + r["trans"].get(("R3", "R2"), 0)
    m = r["acum"]
    marg = lambda k, rot, c="": f'<div class="marg{c}"><div class="rot">{rot}</div><div class="v">{_pct(m[k]["ibov_real"], 1)}</div><div class="rot">Ibovespa real ao ano</div><div class="rot">{_pct(m[k]["fracao"], 0, False)}</div></div>'
    return f"""<div class="diagrama">
<div></div><div class="eixo-col">Juros em corte</div><div></div><div class="eixo-col">Juros em alta</div><div class="eixo-col so">Só a inflação</div>
<div class="eixo-lin">Inflação subindo</div>{circ("R3")}{seta("R3", "R4", "h")}{circ("R4")}{marg("ITrue", "Inflação subindo", " lin")}
<div></div>{seta("R3", "R1", "v")}<div class="centro">Na diagonal: {diag1 + diag2} trocas</div>{seta("R4", "R2", "v")}<div></div>
<div class="eixo-lin">Inflação caindo</div>{circ("R1")}{seta("R1", "R2", "h")}{circ("R2")}{marg("IFalse", "Inflação caindo", " lin")}
<div class="eixo-lin so">Só os juros</div>{marg("JTrue", "Juros em corte")}<div></div>{marg("JFalse", "Juros em alta")}{marg("total", "Período todo", " lin")}
</div>"""


def _tabela_classes(r: dict, c: dict) -> str:
    reg_h = r["hoje"]["reg"]
    cab = "".join(f'<th class="{"hoje-col" if k == reg_h else ""}"><span class="cor" style="background:var({COR[k]})"></span>{NOME[k]}</th>' for k in REGIMES)
    lin = ""
    for k, nome in CLASSES:
        cel = ""
        for reg in REGIMES:
            x = c["tab"][reg][k]
            if not x:
                cel += "<td>–</td>"
                continue
            intens = max(-1.0, min(1.0, x["real"] / 0.2))
            fundo = f"color-mix(in srgb,var({'--div-neg-2' if intens > 0 else '--div-pos-2'}) {abs(intens) * 38:.0f}%,transparent)"
            vence = f'<div class="pq">{x["vence"]} de {x["n"]} acima do CDI</div>' if k != "cdi" and x["n"] else '<div class="pq">referência</div>' if k == "cdi" else ""
            cel += f'<td class="{"hoje-col" if reg == reg_h else ""}" style="background:{fundo}"><div class="v">{_pct(x["real"])}</div>{vence}</td>'
        desde = "" if c["inicio"][k].year <= 2005 else f' <small>desde {c["inicio"][k].year}</small>'
        lin += f"<tr><td>{nome}{desde}</td>{cel}</tr>"
    return f'<div class="tabela-wrap"><table class="classes"><thead><tr><th>Retorno real ao ano</th>{cab}</tr></thead><tbody>{lin}</tbody></table></div>'


def _conclusao(r: dict, c: dict) -> str:
    reg = r["hoje"]["reg"]
    t = c["tab"][reg]
    ok = [(k, n, t[k]) for k, n in CLASSES if t[k]]
    ordem = sorted(ok, key=lambda x: -x[2]["real"])
    n_eps = len([e for e in r["eps"] if e["reg"] == reg and not e["aberto"]])
    melhor, segundo, pior = ordem[0], ordem[1], ordem[-1]
    acima = [n for k, n, x in ok if k != "cdi" and x["n"] and x["vence"] / x["n"] > 0.5]
    acima_li = "".join(f"<li>{n}</li>" for n in acima) or "<li>Nenhuma classe</li>"
    item = lambda rot, x: f'<div><dt>{rot}</dt><dd>{x[1]}</dd><dd class="v">{_pct(x[2]["real"])}</dd></div>'
    return f"""<div class="conclusao" style="--c:var({COR[reg]})">
<div class="kicker">No regime de hoje</div>
<h3>{NOME[reg]}</h3>
<p><b>O que a lógica econômica espera.</b> {LOGICA[reg]}</p>
<p><b>O que a amostra mostrou</b> nos dias deste regime desde 2005, em {n_eps} episódios encerrados (retorno real ao ano):</p>
<dl class="conc-dl">{item("Maior retorno", melhor)}{item("Segundo maior", segundo)}{item("Menor retorno", pior)}</dl>
<p>Ganharam do CDI na maioria dos episódios:</p><ul class="conc-ul">{acima_li}</ul>
<p class="nota">Quando a lógica e a amostra divergem, a amostra tem poucos episódios e um deles pode dominar a média. Isto descreve o passado e não é recomendação de alocação.</p>
</div>"""


def _sent_html(s: dict | None) -> tuple[str, str]:
    """(bloco do velocímetro para o topo, seção de detalhe)."""
    if not s:
        return "", ""
    a = s["atual"]
    resumo = lambda x: (f"{x['n']} vezes; Ibovespa em média {_pct(x['media'])} nos 60 pregões seguintes, positivo em {_pct(x['positivos'], 0, False)} delas"
                        if x["n"] else "sem ocorrência na amostra")
    topo = f"""<div class="painel termo">
<div class="termo-cab"><h3>Sentimento</h3><span class="sub">{_br(a["data"])}</span></div>
<div class="gauge" id="g-gauge" data-v="{a["valor"]:.1f}"></div>
<div class="gauge-leitura"><div class="v">{_n(a["valor"], 0)}</div><div class="zona">{a["zona"]}</div></div>
<p class="nota">Escala de 0 (pessimismo extremo) a 100 (otimismo extremo), com quatro componentes de preço da B3. O que veio depois dos extremos está na seção de sentimento, mais abaixo.</p>
</div>"""
    comp = ""
    for x in a["comp"]:
        contrib = x["contrib"] or 0
        larg = min(abs(contrib) / 2, 1) * 50
        lado = "pos" if contrib > 0 else "neg"
        val = "–" if x["valor"] is None else _n(x["valor"], 1) + (" " + x["unid"] if x["unid"] else "")
        comp += f"""<tr><td>{x["nome"]}{' <small>(invertido)</small>' if x["invertido"] else ''}</td><td>{val}</td><td>{"–" if x["z"] is None else _n(x["z"], 2, True)}</td>
<td class="barra-z"><span class="{lado}" style="width:{larg:.0f}%"></span></td></tr>"""
    det = f"""<section aria-labelledby="t-sent">
<h2 id="t-sent">Sentimento: o que cada componente diz</h2>
<p class="intro">O índice resume quatro medidas de comportamento das 100 ações mais negociadas de cada data. Cada uma vira um z-score contra os últimos {JANELA_Z} pregões (dois anos); as que sobem quando o mercado está defensivo entram com sinal trocado. A média vai para a escala de 0 a 100, cortada em ±2 desvios. Hoje o z-score médio é {_n(a["z"], 2, True)}.</p>
<div class="sinais">
<article class="painel"><h3>Componentes hoje</h3>
<div class="tabela-wrap"><table class="comp"><thead><tr><th>Componente</th><th>Valor</th><th>Z-score</th><th>Puxa para</th></tr></thead><tbody>{comp}</tbody></table></div>
<p class="nota">Barra azul puxa o índice para otimismo; vermelha, para pessimismo.</p>
<ul class="lista-comp">
<li><b>Ações abaixo da média de 200 dias.</b> Amplitude da tendência: quanto maior a fatia abaixo da média, mais disseminada a queda. Entra invertido.</li>
<li><b>Máximas menos mínimas de 52 semanas.</b> Força: fatia de ações no maior preço de um ano menos a fatia no menor.</li>
<li><b>Oscilador de volume McClellan.</b> Para onde vai o dinheiro: média exponencial de 19 menos a de 39 pregões do saldo entre o volume das ações que subiram e o das que caíram.</li>
<li><b>Fator baixo risco em 3 meses.</b> Retorno das ações menos voláteis menos o do universo em 63 pregões. Quando as defensivas ganham, o mercado está com medo; entra invertido.</li>
</ul></article>
<article class="painel"><h3>Índice desde {s["inicio"].year} e o Ibovespa</h3>
<div class="legenda"><span><span class="cor" style="background:var(--s7)"></span>Índice de sentimento</span><span><span class="cor" style="background:var(--ink)"></span>Ibovespa (escala log, à direita)</span></div>
<div class="grafico" id="g-sent"></div>
<p><b>Depois de pessimismo extremo</b> (entrada abaixo de 15): {resumo(s["pess"])}.</p>
<p><b>Depois de otimismo extremo</b> (entrada acima de 85): {resumo(s["otim"])}.</p>
<p><b>Referência</b>, qualquer dia: Ibovespa em média {_pct(s["base"]["media"])} em 60 pregões, positivo em {_pct(s["base"]["positivos"], 0, False)} das vezes.</p>
</article>
</div>
</section>"""
    return topo, det


def corpo(r: dict, c: dict | None = None, s: dict | None = None, emp: dict | None = None) -> str:
    h, ref = r["hoje"], r["ltn_ref"]
    reg = h["reg"]
    spread = ref["ltn"] - ref["selic"]
    gap = (h["i12"] - h["i36"]) * 100
    ep_atual = r["eps"][-1]
    if h["corte"]:
        vira_j = f"Volta para alta se a LTN passar de {_n(ref['selic'] + BANDA, 2)}%."
    else:
        vira_j = f"Passa para corte se a LTN cair abaixo de {_n(ref['selic'] - BANDA, 2)}%."
    s_topo, s_det = _sent_html(s)
    lin_eps = "".join(
        f'<tr><td><span class="cor" style="background:var({COR[e["reg"]]})"></span>{NOME[e["reg"]]}</td>'
        f'<td>{_br(e["ini"])}</td><td>{"em curso" if e["aberto"] else _br(e["fim_efetivo"])}</td><td>{e["corridos"]}</td>'
        f'<td>{_pct(e["ibov_ac"])}</td><td>{_pct(e["cdi_ac"])}</td></tr>' for e in reversed(r["eps"]))
    classes_html = f"""<section aria-labelledby="t-fav">
<h2 id="t-fav">A que cada regime foi favorável</h2>
<p class="intro">Retorno anualizado acima do IPCA de cada classe nos dias em que cada regime vigorou, e em quantos episódios encerrados a classe rendeu mais que o CDI. Azul é ganho real; vermelho, perda real. A coluna marcada é o regime de hoje.</p>
{_tabela_classes(r, c)}
{_conclusao(r, c)}
</section>""" if c else ""
    emp_html = f"""<section aria-labelledby="t-emp">
<h2 id="t-emp">Uma empresa: contabilidade e crédito</h2>
<p class="intro">Escolha uma das {len(emp["lista"])} companhias abertas que têm debêntures com spread no Grafo de Crédito. A ficha junta os indicadores de qualidade contábil do painel de lucros (balanços de 12 meses até {emp["periodo"] and date.fromisoformat(emp["periodo"]).strftime("%m/%Y")}) com o spread de cada debênture contra os pares e a variação em 21 pregões. Ferramenta de estudo: a lista está em ordem alfabética e não há ranking.</p>
<div class="painel empresa">
<label class="campo-emp"><span>Empresa</span><input id="e-busca" list="e-lista" placeholder="Digite o nome ou o código" autocomplete="off"><datalist id="e-lista"></datalist></label>
<div id="e-ficha"></div>
</div>
</section>""" if emp else ""
    return f"""<header class="reg-topo">
<div class="kicker">Macro · linha de estudo</div>
<h1>Regimes de juros e inflação</h1>
<p class="dek">Um modelo quantitativo em camadas, com regras fixas e dados públicos. O regime macro vem de dois sinais (a taxa prefixada de 1 ano contra a Selic e a inflação de 12 meses contra a tendência de 3 anos); o sentimento, de quatro medidas de comportamento das ações; a camada micro cruza a qualidade contábil de uma empresa com o spread das suas debêntures.</p>
<div class="aviso-estudo"><b>Estudo pessoal, não é recomendação.</b> A página descreve o passado com regras fixas e públicas. Ela não diz o que comprar ou vender, não considera objetivo, prazo ou perfil de ninguém e não prevê retorno. A amostra é pequena ({r['ciclos_juros']} ciclos de juros e {r['ciclos_infl']} de inflação desde 2005), e cada regime junta episódios muito diferentes entre si.</div>
</header>

<section aria-labelledby="t-onde">
<h2 id="t-onde">Onde estamos</h2>
<div class="onde">
<div class="painel termo">
<div class="termo-cab"><h3>Regime macro</h3><span class="sub">{_br(h['d'])}</span></div>
<div class="grafico mapa" id="g-mapa"></div>
<div class="termo-leitura" style="--c:var({COR[reg]})"><span class="cor grande" style="background:var({COR[reg]})"></span><div><div class="nome">{NOME[reg]}</div><div class="sub">desde {_br(ep_atual['ini'])} · {ep_atual['corridos']} dias</div></div></div>
<dl class="mini-tiles">
<div><dt>LTN 1 ano − Selic</dt><dd>{_n(spread, 2, True)} p.p.</dd><dd class="sub">{_n(ref['ltn'], 2)}% contra {_n(ref['selic'], 2)}%. {vira_j}</dd></div>
<div><dt>IPCA 12 meses − 3 anos</dt><dd>{_n(gap, 2, True)} p.p.</dd><dd class="sub">{_n(h['i12'] * 100, 2)}% contra {_n(h['i36'] * 100, 2)}% ao ano, até {h['mes']:%m/%Y}.</dd></div>
</dl>
<p class="nota">Cada ponto é uma semana desde 2005, na cor do regime em que ela estava; a linha liga as últimas 52 semanas até o ponto grande, que é hoje. Na faixa cinza (LTN a menos de 0,5 p.p. da Selic), o sinal de juros mantém o estado anterior, por isso um ponto pode estar no lado esquerdo e ainda contar como alta.</p>
</div>
{s_topo}
</div>
</section>

<section aria-labelledby="t-diag">
<h2 id="t-diag">Os quatro regimes</h2>
<p class="intro">Colunas pelo sinal de juros, linhas pelo de inflação. Em cada círculo, o Ibovespa e o CDI acima do IPCA nos dias daquele regime, de {_br(r['primeiro'])} até o último IPCA publicado ({r['ultimo_ipca']:%m/%Y}). As setas contam quantas vezes um regime virou o vizinho; nas margens, cada sinal sozinho.</p>
{_diagrama(r)}
<p class="nota">Retornos anualizados por 252 dias úteis, sem dividendos no Ibovespa (índice de preço). Os números mudam com poucos episódios.</p>
</section>

{classes_html}

{s_det}

{emp_html}

<section aria-labelledby="t-sinais">
<h2 id="t-sinais">Os dois sinais do regime</h2>
<div class="sinais">
<article class="painel">
<h3>Juros: LTN de 1 ano contra a Selic meta</h3>
<div class="legenda"><span><span class="cor" style="background:var(--ink)"></span>Selic meta</span><span><span class="cor" style="background:var(--s7)"></span>LTN de 1 ano</span><span><span class="faixa" style="background:var(--s3)"></span>Corte</span><span><span class="faixa" style="background:var(--s8)"></span>Alta</span></div>
<div class="grafico" id="g-juros"></div>
<p><b>O que mede.</b> A LTN é o título prefixado do Tesouro. A taxa de uma LTN de 1 ano embute a Selic média que o mercado espera para os próximos 12 meses, mais um prêmio de prazo. Quando ela fica abaixo da Selic de hoje, o mercado está pagando por cortes; acima, por altas.</p>
<p><b>Regra.</b> Corte quando a LTN fica 0,5 p.p. ou mais abaixo da Selic meta; alta quando fica 0,5 p.p. ou mais acima; entre as duas, o sinal mantém o estado anterior.</p>
<p><b>Por que a banda.</b> Sem ela, a regra trocaria de estado {r['sem_banda'][0]} vezes desde 2005, {r['sem_banda'][1]} delas por menos de 20 dias, quase sempre com a LTN colada na Selic. Com a banda, são {r['ciclos_juros']} ciclos. Meio ponto equivale a dois movimentos de 0,25 p.p. do Copom e cobre o prêmio da LTN sobre o swap de 1 ano, de 0,11 p.p. na mediana de 2005 a 2019.</p>
</article>
<article class="painel">
<h3>Inflação: IPCA de 12 meses contra o de 3 anos</h3>
<div class="legenda"><span><span class="cor" style="background:var(--ink)"></span>IPCA 12 meses</span><span><span class="cor" style="background:var(--s7)"></span>IPCA 3 anos, ao ano</span><span><span class="faixa" style="background:var(--s3)"></span>Caindo</span><span><span class="faixa" style="background:var(--s8)"></span>Subindo</span></div>
<div class="grafico" id="g-infl"></div>
<p><b>O que mede.</b> Se a inflação recente está acima ou abaixo da sua própria tendência. O IPCA de 3 anos anualizado é a tendência de médio prazo; o de 12 meses, o ritmo recente.</p>
<p><b>Regra.</b> Inflação subindo quando o IPCA de 12 meses é maior que o de 36 meses anualizado, (índice<sub>t</sub> / índice<sub>t−36</sub>)<sup>1/3</sup> − 1; caindo no caso contrário.</p>
<p><b>Quando muda.</b> Uma vez por mês, no dia {DIA_IPCA} do mês seguinte ao de referência, para não usar o IPCA antes da divulgação do IBGE. Este sinal não precisa de banda: são {r['ciclos_infl']} ciclos desde 2005, e só três duraram um ou dois meses.</p>
</article>
</div>
<article class="painel">
<h3>Ibovespa e os quatro regimes</h3>
<div class="legenda">{"".join(f'<span><span class="faixa" style="background:var({COR[k]})"></span>{NOME[k]}</span>' for k in REGIMES)}</div>
<div class="grafico" id="g-ibov"></div>
<p class="nota">Ibovespa em escala logarítmica, fechamento semanal. Cada faixa é o regime vigente naquela semana.</p>
</article>
</section>

<details class="painel episodios">
<summary>Todos os episódios ({len(r['eps'])})</summary>
<div class="tabela-wrap"><table><thead><tr><th>Regime</th><th>Início</th><th>Fim</th><th>Dias corridos</th><th>Ibovespa no período</th><th>CDI no período</th></tr></thead><tbody>{lin_eps}</tbody></table></div>
<p class="nota">Retornos nominais acumulados do início do episódio ao início do seguinte.</p>
</details>

<section class="painel metodo-reg" aria-labelledby="t-metodo">
<h2 id="t-metodo">Metodologia</h2>
<h3>Camada 1: regime macro</h3>
<ol>
<li><b>Dias.</b> Pregões do Ibovespa desde {_br(r['primeiro'])}, primeiro dia com os dois sinais definidos.</li>
<li><b>Sinal de juros.</b> Taxa de 1 ano da LTN (Tesouro Prefixado) no Tesouro Direto: taxa de recompra da manhã, interpolada pelos dias corridos entre a LTN que vence antes de 360 dias e a que vence depois. Comparada com a Selic meta vigente no dia. Corte quando LTN ≤ Selic − 0,5 p.p.; alta quando LTN ≥ Selic + 0,5 p.p.; entre os dois limites, mantém o estado. Em dia sem taxa do Tesouro, mantém o estado anterior.</li>
<li><b>Sinal de inflação.</b> IPCA mensal encadeado em número-índice. Subindo quando a variação de 12 meses supera a de 36 meses anualizada. O mês de referência passa a valer no dia {DIA_IPCA} do mês seguinte.</li>
<li><b>Regime.</b> A combinação dos dois estados, em quatro quadros. Não há nota nem peso: o regime é uma classificação.</li>
<li><b>Retorno por regime.</b> O retorno entre dois pregões vai para o regime do pregão anterior, o último conhecido no fechamento. O IPCA de cada mês é distribuído igualmente pelos dias úteis do mês. Anualização por 252 dias úteis sobre a soma dos dias de cada regime. O cálculo para no último mês com IPCA publicado.</li>
<li><b>Classes.</b> CDI (série 12 do Banco Central); Tesouro Prefixado e Tesouro IPCA+ (sem cupom) como índices de prazo constante, de cerca de 2 e 5 anos, montados com o PU base diário do Tesouro Direto, sempre com o título de vencimento mais próximo do prazo-alvo; Ibovespa; SMAL11 (iShares, reinveste dividendos) desde 2008; dólar pela PTAX de venda.</li>
</ol>
<h3>Camada 2: sentimento</h3>
<ol>
<li><b>Universo.</b> Em cada pregão, as 100 ações de maior volume financeiro médio nos 63 pregões anteriores, com pelo menos 316 pregões de histórico, a partir do arquivo de cotações históricas da B3 (COTAHIST). O universo muda com o tempo, sem viés de sobrevivência.</li>
<li><b>Componentes.</b> Ações abaixo da média de 200 pregões; máximas menos mínimas de 252 pregões; McClellan de volume, EMA(19) − EMA(39) do saldo (volume das que subiram − das que caíram) / (soma); fator baixo risco, retorno de 63 pregões do quinto de menor volatilidade de 252 pregões (medida no início do período) menos o retorno médio do universo.</li>
<li><b>Índice.</b> Z-score de cada componente contra os últimos {JANELA_Z} pregões, com o sinal trocado nos que sobem com medo; média dos disponíveis (mínimo de três); escala 0 a 100 = (z + 2) / 4, cortada nas pontas. Zonas: abaixo de 15, pessimismo extremo; 15 a 35, pessimismo; 35 a 65, neutro; 65 a 85, otimismo; acima de 85, otimismo extremo.</li>
<li><b>Depois dos extremos.</b> Conta cada entrada numa zona extrema, com pelo menos 60 pregões entre duas contagens, e mede o Ibovespa nos 60 pregões seguintes.</li>
</ol>
<h3>Camada 3: empresa</h3>
<ol>
<li><b>Contabilidade.</b> M-Score de Beneish (alerta acima de {_n(emp["limiar"] if emp else -1.78, 2)}), accrual ratio e Z-Score de Altman, do painel de qualidade dos lucros (beneish.alissonprata.io).</li>
<li><b>Crédito.</b> Debêntures da própria empresa (mesma raiz de CNPJ) no Grafo de Crédito: spread sobre a curva, spread justo pelos pares de setor, prazo e indexador, desvio em pontos-base e em desvios-padrão, e variação do spread em 21 pregões. Leitura: desvio de até 1 desvio-padrão é "em linha com os pares"; variação acima de 15 pontos em 21 pregões é abertura, acima de 40 é abertura forte.</li>
</ol>
<h3>Limites</h3>
<ul>
<li>A amostra macro começa em 2005 porque o histórico de taxas do Tesouro Direto começa em 31/12/2004; o índice de sentimento começa dois anos depois do primeiro dado de 2003, por causa da janela do z-score. Os quadros reúnem poucos episódios cada, e um episódio longo pesa mais que vários curtos.</li>
<li>O swap pré-DI de 360 dias deixou de ser publicado pelo Banco Central em setembro de 2019. De 2005 a 2019, o sinal de juros pela LTN concordou com o sinal pelo swap em 95% dos dias, sem banda. A taxa de recompra do Tesouro Direto inclui a margem do Tesouro; a banda absorve essa diferença.</li>
<li>O COTAHIST não ajusta proventos. Saltos de mais de 10 vezes num pregão (grupamentos da época da cotação por lote de mil) são ajustados pela razão exata; entre 1,8 e 10 vezes, só quando ficam a menos de 5% de 2, 3, 4, 5, 6, 8 ou 10. Dividendos não são ajustados.</li>
<li>O índice de sentimento usa quatro dos seis componentes da especificação: fluxo estrangeiro e aluguel de ações ainda não entram.</li>
<li>O Ibovespa é índice de preço e não inclui dividendos. Os regimes descrevem o ambiente, não o explicam: crises externas, eleições e choques de commodities aparecem dentro dos quadros sem distinção.</li>
</ul>
<h3>Fontes</h3>
<ul>
<li>Selic meta (série 432), IPCA (433), CDI (12) e PTAX (1): Sistema Gerenciador de Séries do Banco Central.</li>
<li>LTN, Tesouro Prefixado e Tesouro IPCA+: Preços e taxas dos títulos públicos do Tesouro Direto, Tesouro Transparente.</li>
<li>Cotações das ações: arquivo de cotações históricas da B3 (COTAHIST).</li>
<li>Ibovespa e SMAL11: Yahoo Finance, o Ibovespa conferido contra a série 7 do Banco Central de 2002 a 2019 (diferença mediana zero).</li>
<li>Empresas: painel de qualidade dos lucros (CVM) e Grafo de Crédito (ANBIMA, SND, CVM).</li>
</ul>
<p>A ideia de cruzar o ciclo de juros com o de inflação e de medir o sentimento pelo comportamento das ações aparece em relatórios de estratégia de mercado; as regras, os dados e os números desta página são próprios. Atualizada todo dia útil às 20h. <a href="https://github.com/alissondpoliveira/grafo-credito/blob/main/site/regimes.py">Código</a></p>
</section>"""


CSS = """
.reg{max-width:1200px}
.reg nav{flex-wrap:wrap;gap:6px 16px}.reg nav .nav-dir a{margin:0 1.1rem 0 0;color:var(--ink-2);font-weight:400}.reg nav .nav-dir a:last-child{margin-right:0}
:root{--s1:#257de0;--s3:#00b894;--s4:#f2a600;--s7:#6a4ce2;--s8:#ec4647;--sombra:0 1px 2px rgba(16,16,15,.04),0 4px 16px rgba(16,16,15,.05)}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])){--s1:#338ced;--s3:#00a888;--s4:#d28e05;--s7:#9887ef;--s8:#eb6263;--sombra:0 1px 2px rgba(0,0,0,.3)}}
:root[data-theme="dark"]{--s1:#338ced;--s3:#00a888;--s4:#d28e05;--s7:#9887ef;--s8:#eb6263;--sombra:0 1px 2px rgba(0,0,0,.3)}
.reg section,.reg details{margin:0 0 32px}
.reg-topo{margin-bottom:22px}.reg-topo h1{margin-bottom:.4rem}
.aviso-estudo{background:var(--surface-2);border-left:3px solid var(--accent);border-radius:10px;padding:12px 14px;font-size:.88rem;color:var(--ink-2);margin-top:14px}
.aviso-estudo b{color:var(--ink)}
.painel{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:20px;box-shadow:var(--sombra)}
.reg h2{font-size:1.3rem;margin:0 0 .8rem}
.painel h2,.painel h3{font-family:Inter,system-ui,sans-serif;letter-spacing:0}
.painel h3{font-size:1rem;font-weight:600;margin:0 0 .7rem}
.painel p{font-size:.9rem;color:var(--ink-2);margin:.55rem 0 0}.painel p b{color:var(--ink)}
.intro{font-size:.92rem;color:var(--ink-2);margin:0 0 14px;max-width:860px}
.nota{font-size:.8rem;color:var(--ink-3);margin:.7rem 0 0}.painel p.nota{font-size:.8rem;color:var(--ink-3)}
.cor{width:10px;height:10px;border-radius:50%;flex:none;display:inline-block;margin-right:8px;vertical-align:middle}
.cor.grande{width:16px;height:16px;margin:3px 0 0}
.faixa{width:14px;height:10px;border-radius:3px;display:inline-block;opacity:.35}
.onde{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:16px}
.termo{display:flex;flex-direction:column}
.termo-cab{display:flex;justify-content:space-between;align-items:baseline}.termo-cab .sub{font-size:.78rem;color:var(--ink-3)}
.grafico.mapa{height:330px}
.termo-leitura{display:flex;gap:10px;align-items:flex-start;margin-top:10px;padding:10px 12px;border-radius:12px;background:color-mix(in srgb,var(--c) 12%,transparent)}
.termo-leitura .nome{font-size:1.1rem;font-weight:600}.termo-leitura .sub{font-size:.8rem;color:var(--ink-3)}
.mini-tiles{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:10px 0 0}
.mini-tiles div{background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin:0}
.mini-tiles dt{font-size:.72rem;color:var(--ink-3)}.mini-tiles dd{margin:0;font-size:1.2rem;font-weight:600;font-variant-numeric:tabular-nums}
.mini-tiles dd.sub{font-size:.74rem;font-weight:400;color:var(--ink-3);margin-top:2px}
.gauge{height:200px;margin-top:6px}.gauge svg{width:100%;height:100%;display:block}
.gauge-leitura{text-align:center;margin-top:-6px}.gauge-leitura .v{font-size:2.2rem;font-weight:600;font-variant-numeric:tabular-nums;line-height:1.1}
.gauge-leitura .zona{font-size:1rem;font-weight:600;color:var(--ink-2)}
.diagrama{display:grid;grid-template-columns:auto minmax(0,1fr) 64px minmax(0,1fr) minmax(0,.8fr);gap:8px;align-items:center}
.eixo-col{text-align:center;font-size:.74rem;font-weight:600;letter-spacing:.05em;text-transform:uppercase;color:var(--ink-3)}
.eixo-lin{writing-mode:vertical-rl;transform:rotate(180deg);text-align:center;font-size:.74rem;font-weight:600;letter-spacing:.05em;text-transform:uppercase;color:var(--ink-3)}
.so{color:var(--ink-3);font-weight:500}
.circ{position:relative;aspect-ratio:1;max-width:260px;width:100%;margin:0 auto;border-radius:50%;border:2px solid var(--c);background:color-mix(in srgb,var(--c) 10%,var(--surface));display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:14px}
.circ.atual{box-shadow:0 0 0 5px color-mix(in srgb,var(--c) 30%,transparent);background:color-mix(in srgb,var(--c) 22%,var(--surface))}
.circ .nome{font-size:.88rem;font-weight:600;line-height:1.25;max-width:85%}.circ .linha b{font-weight:600}
.circ .grande{font-size:1.6rem;font-weight:600;font-variant-numeric:tabular-nums;margin-top:6px}
.circ .rot{font-size:.7rem;color:var(--ink-3)}
.circ .linha{font-size:.72rem;color:var(--ink-2);margin-top:2px}
.circ .mini{display:flex;gap:14px;margin:6px 0 4px}.circ .mini b{font-size:.9rem;font-weight:600;font-variant-numeric:tabular-nums}
.aqui{position:absolute;top:-10px;left:50%;transform:translateX(-50%);background:var(--ink);color:var(--surface);font-size:.68rem;font-weight:600;border-radius:999px;padding:3px 10px;white-space:nowrap}
.seta{display:flex;flex-direction:column;align-items:center;gap:2px;font-size:.78rem;color:var(--ink-2);font-variant-numeric:tabular-nums}
.seta.v{flex-direction:row;justify-content:center;gap:12px}
.seta span{background:var(--surface-2);border-radius:999px;padding:2px 8px}
.centro{text-align:center;font-size:.72rem;color:var(--ink-3)}
.marg{border:1px dashed var(--line-2);border-radius:12px;padding:8px 10px;text-align:center;display:flex;flex-direction:column;gap:1px}
.marg .v{font-size:1.05rem;font-weight:600;font-variant-numeric:tabular-nums}.marg .rot{font-size:.7rem;color:var(--ink-3)}
.classes td{vertical-align:top}.classes td .v{font-weight:600}.classes td .pq{font-size:.68rem;color:var(--ink-2)}.classes td small{display:block;font-size:.68rem}
.classes td:first-child small{color:var(--ink-3)}
.classes th.hoje-col{color:var(--ink)}.classes td.hoje-col{box-shadow:inset 2px 0 0 var(--ink),inset -2px 0 0 var(--ink)}
.conclusao{margin-top:14px;border:1px solid var(--line);border-left:4px solid var(--c);border-radius:12px;padding:14px 16px;background:var(--surface)}
.conclusao h3{margin:0 0 .4rem;font-size:1rem;font-family:Inter,system-ui,sans-serif}
.conclusao p{font-size:.9rem;color:var(--ink-2);margin:.45rem 0 0}.conclusao p b{color:var(--ink)}
.conc-dl{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 0}.conc-dl div{background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:6px 10px;margin:0}
.conc-dl dt{font-size:.7rem;color:var(--ink-3)}.conc-dl dd{margin:0;font-size:.86rem}.conc-dl dd.v{font-weight:600;font-variant-numeric:tabular-nums}
.conc-ul{display:flex;flex-wrap:wrap;gap:6px;list-style:none;padding:0;margin:6px 0 0}.conc-ul li{background:var(--surface-2);border-radius:999px;padding:2px 10px;font-size:.82rem}
.sinais{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(460px,100%),1fr));gap:16px;margin-bottom:16px}
.legenda{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:.8rem;color:var(--ink-2);margin:0 0 8px}
.legenda>span{display:inline-flex;align-items:center;gap:6px}.legenda .cor{margin:0}
.grafico{position:relative;height:240px}
.grafico svg{width:100%;height:100%;display:block;overflow:visible}
.grafico .eixo text,.gauge text{fill:var(--ink-3);font-size:11px;font-family:Inter,system-ui,sans-serif}
.grafico .grade{stroke:var(--line);stroke-width:1}
.grafico .linha{fill:none;stroke-width:1.8;stroke-linejoin:round;stroke-linecap:round}
.grafico .mira{stroke:var(--ink-3);stroke-width:1;stroke-dasharray:3 3}
.grafico .quad{font-size:11px;font-weight:600;font-family:Inter,system-ui,sans-serif}
.dica{position:absolute;pointer-events:none;background:var(--surface);border:1px solid var(--line-2);border-radius:10px;padding:8px 10px;font-size:.78rem;box-shadow:0 4px 16px rgba(0,0,0,.12);min-width:180px;z-index:5}
.dica b{display:block;margin-bottom:4px;font-weight:600}
.dica div{display:flex;justify-content:space-between;gap:12px;font-variant-numeric:tabular-nums}
.tabela-wrap{overflow-x:auto}
.reg table{border-collapse:collapse;width:100%;font-size:.84rem;font-variant-numeric:tabular-nums}
.reg th{font-size:.68rem;letter-spacing:.03em;text-transform:uppercase;color:var(--ink-3);font-weight:600;text-align:right;padding:8px 6px;border-bottom:1px solid var(--line-2);vertical-align:bottom;line-height:1.3}
.reg td{text-align:right;padding:9px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
.reg tbody tr:last-child td{border-bottom:0}
.reg th:first-child,.reg td:first-child{text-align:left}
.comp td:first-child{white-space:normal}.comp small{color:var(--ink-3)}
.barra-z{width:34%;position:relative}
.barra-z::before{content:"";position:absolute;left:50%;top:6px;bottom:6px;width:1px;background:var(--line-2)}
.barra-z span{position:absolute;top:10px;height:10px;border-radius:3px}
.barra-z .pos{left:50%;background:var(--div-neg-2)}.barra-z .neg{right:50%;background:var(--div-pos-2)}
.lista-comp{font-size:.84rem;color:var(--ink-2);padding-left:1.1rem;margin:.8rem 0 0}.lista-comp li{margin:.35rem 0}.lista-comp b{color:var(--ink)}
.campo-emp{display:flex;flex-direction:column;gap:6px;font-size:.78rem;color:var(--ink-3);max-width:460px}
.campo-emp input{font:inherit;font-size:.95rem;color:var(--ink);background:var(--bg);border:1px solid var(--line-2);border-radius:10px;padding:8px 10px;min-height:40px}
.ficha-cab{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline;margin:16px 0 10px}
.ficha-cab h3{margin:0;font-size:1.15rem}.ficha-cab span{font-size:.82rem;color:var(--ink-3)}
.ficha-ind{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(190px,100%),1fr));gap:10px;margin:0 0 14px}
.ficha-ind div{background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin:0}
.ficha-ind dt{font-size:.72rem;color:var(--ink-3)}.ficha-ind dd{margin:0;font-size:1.2rem;font-weight:600;font-variant-numeric:tabular-nums}
.ficha-ind dd.sub{font-size:.74rem;font-weight:400;color:var(--ink-2)}
.alerta{color:var(--div-pos-2)}.ok{color:var(--div-neg-2)}
.leitura-emp{margin-top:14px;border-left:4px solid var(--accent);background:var(--surface-2);border-radius:10px;padding:12px 14px}
.leitura-emp p{margin:.35rem 0 0;font-size:.88rem;color:var(--ink-2)}.leitura-emp p:first-child{margin-top:0}.leitura-emp b{color:var(--ink)}
.episodios summary{cursor:pointer;font-weight:600;font-size:1.05rem}
.episodios .tabela-wrap{margin-top:12px;max-height:520px;overflow-y:auto}
.metodo-reg ol,.metodo-reg ul{font-size:.88rem;color:var(--ink-2);padding-left:1.2rem;margin:.4rem 0 0}.metodo-reg li{margin:.4rem 0}
.metodo-reg li b{color:var(--ink)}.metodo-reg h3{margin-top:1.1rem}
@media (max-width:900px){.onde{grid-template-columns:1fr}}
@media (max-width:700px){
 .diagrama{grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px 8px}
 .diagrama>div:empty,.diagrama .so,.diagrama .eixo-lin,.diagrama .seta,.diagrama .centro,.diagrama .marg.lin{display:none}
 .circ{padding:10px}.circ .nome{font-size:.72rem}.circ .grande{font-size:1.2rem;margin-top:2px}.circ .linha{font-size:.62rem}.circ .rot{font-size:.58rem}
 .circ .linha{display:none}.circ .mini{gap:8px;margin:4px 0 0}.circ .mini b{font-size:.75rem}
 .classes td{white-space:normal;min-width:78px}.aqui{font-size:.6rem;padding:2px 8px}
 .marg .v{font-size:.95rem}.mini-tiles{grid-template-columns:1fr}
}
"""

JS = r"""
const DADOS = __DADOS__;
const SENT = __SENT__;
let EMP = null;
const TXT = {selic: 'Selic meta', ltn: 'LTN 1 ano', i12: 'IPCA 12 meses', i36: 'IPCA 3 anos, ao ano', ibov: 'Ibovespa', sent: 'Sentimento',
  corte: 'Juros em corte', alta: 'Juros em alta', caindo: 'Inflação caindo', subindo: 'Inflação subindo',
  R1: 'Inflação caindo, juros em corte', R2: 'Inflação caindo, juros em alta', R3: 'Inflação subindo, juros em corte', R4: 'Inflação subindo, juros em alta',
  eixoX: 'LTN 1 ano − Selic (p.p.)', eixoY: 'IPCA 12 meses − 3 anos (p.p.)', hoje: 'Hoje', mil: 'mil',
  pessimismo: 'Pessimismo', otimismo: 'Otimismo', neutro: 'Neutro'};
const VAL = __VALORES__;
const CORES = {R1: '--s3', R2: '--s1', R3: '--s4', R4: '--s8'};
const NS = 'http://www.w3.org/2000/svg';
const EN = document.documentElement.lang.startsWith('en');
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const dataTxt = d => EN
  ? new Date(Math.floor(d / 10000), Math.floor(d / 100) % 100 - 1, d % 100).toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric'})
  : String(d % 100).padStart(2, '0') + '/' + String(Math.floor(d / 100) % 100).padStart(2, '0') + '/' + Math.floor(d / 10000);
const fmt = (v, c, sinal) => v == null ? '–' : (sinal && v > 0 ? '+' : '') + v.toLocaleString(EN ? 'en-US' : 'pt-BR', {minimumFractionDigits: c, maximumFractionDigits: c});
const el = (tag, at) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); return e; };
const texto = (tag, at, t) => { const e = el(tag, at); e.textContent = t; return e; };

function faixas(D) {
  const out = [];
  D.forEach((v, i) => { if (!out.length || out[out.length - 1].v !== v) out.push({v, i0: i, i1: i}); else out[out.length - 1].i1 = i; });
  return out;
}

function dica(box) { const d = document.createElement('div'); d.className = 'dica'; d.hidden = true; box.appendChild(d); return d; }
function linhaDica(d, a, b) { const l = document.createElement('div'), x = document.createElement('span'), y = document.createElement('span'); x.textContent = a; y.textContent = b; l.append(x, y); d.appendChild(l); }

function desenhar(id, D, series, faixaV, corFaixa, log, rotFaixa) {
  const box = document.getElementById(id); if (!box) return; box.textContent = '';
  const W = box.clientWidth, H = box.clientHeight, m = {l: log ? 52 : 36, r: 8, t: 8, b: 22};
  const n = D.d.length, x = i => m.l + (W - m.l - m.r) * i / (n - 1);
  const tr = log ? Math.log : v => v;
  let lo = Infinity, hi = -Infinity;
  series.forEach(s => D[s.k].forEach(v => { if (v != null) { lo = Math.min(lo, tr(v)); hi = Math.max(hi, tr(v)); } }));
  const folga = (hi - lo) * 0.05; lo -= folga; hi += folga;
  const y = v => m.t + (H - m.t - m.b) * (1 - (tr(v) - lo) / (hi - lo));
  const svg = el('svg', {width: W, height: H, role: 'img'});
  faixas(faixaV).forEach(f => {
    const x0 = x(f.i0), x1 = f.i1 + 1 < n ? x(f.i1 + 1) : x(f.i1);
    svg.appendChild(el('rect', {x: x0, y: m.t, width: Math.max(x1 - x0, 1), height: H - m.t - m.b, fill: css(corFaixa(f.v)), opacity: 0.18}));
  });
  const eixo = el('g', {class: 'eixo'});
  const ticks = [];
  if (log) [10000, 20000, 50000, 100000, 200000].forEach(p => { if (tr(p) > lo && tr(p) < hi) ticks.push(p); });
  else { const st = hi - lo > 12 ? 5 : 2; for (let v = Math.ceil(lo / st) * st; v < hi; v += st) ticks.push(v); }
  ticks.forEach(v => {
    eixo.appendChild(el('line', {class: 'grade', x1: m.l, x2: W - m.r, y1: y(v), y2: y(v)}));
    eixo.appendChild(texto('text', {x: m.l - 6, y: y(v) + 4, 'text-anchor': 'end'}, log ? fmt(v / 1000, 0) + ' ' + TXT.mil : fmt(v, 0) + '%'));
  });
  eixoAnos(eixo, D.d, x, H, W);
  svg.appendChild(eixo);
  series.forEach(s => {
    let d = ''; D[s.k].forEach((v, i) => { if (v != null) d += (d ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(v).toFixed(1); });
    svg.appendChild(el('path', {d, class: 'linha', stroke: css(s.cor)}));
  });
  const mira = el('line', {class: 'mira', y1: m.t, y2: H - m.b, visibility: 'hidden'}); svg.appendChild(mira);
  box.appendChild(svg);
  const dc = dica(box);
  const mover = ev => {
    const r = box.getBoundingClientRect(), px = (ev.touches ? ev.touches[0].clientX : ev.clientX) - r.left;
    const i = Math.max(0, Math.min(n - 1, Math.round((px - m.l) / (W - m.l - m.r) * (n - 1))));
    mira.setAttribute('x1', x(i)); mira.setAttribute('x2', x(i)); mira.setAttribute('visibility', 'visible');
    dc.textContent = ''; const b = document.createElement('b'); b.textContent = dataTxt(D.d[i]); dc.appendChild(b);
    series.forEach(s => linhaDica(dc, TXT[s.k], s.k === 'ibov' ? fmt(D.ibov[i], 0) : fmt(D[s.k][i], 2) + '%'));
    const f = document.createElement('div'); f.textContent = rotFaixa(faixaV[i]); dc.appendChild(f);
    dc.hidden = false; dc.style.left = Math.max(0, x(i) + 12 + 200 > W ? x(i) - 12 - dc.offsetWidth : x(i) + 12) + 'px'; dc.style.top = '8px';
  };
  const sair = () => { dc.hidden = true; mira.setAttribute('visibility', 'hidden'); };
  svg.addEventListener('mousemove', mover); svg.addEventListener('touchmove', mover, {passive: true});
  svg.addEventListener('mouseleave', sair); svg.addEventListener('touchend', sair);
}

function eixoAnos(g, ds, x, H, W) {
  const n = ds.length, ini = Math.floor(ds[0] / 10000) + 1, fim = Math.floor(ds[n - 1] / 10000), passo = W < 600 ? 5 : 2;
  for (let a = ini; a <= fim; a++) { if (a % passo) continue; const i = ds.findIndex(d => d >= a * 10000); if (i >= 0) g.appendChild(texto('text', {x: x(i), y: H - 6, 'text-anchor': 'middle'}, a)); }
}

function mapa() {
  const box = document.getElementById('g-mapa'); if (!box) return; box.textContent = '';
  const W = box.clientWidth, H = box.clientHeight, m = {l: 40, r: 10, t: 10, b: 34};
  const pts = DADOS.d.map((d, i) => ({d, x: DADOS.ltn[i] == null ? null : DADOS.ltn[i] - DADOS.selic[i], y: DADOS.i12[i] - DADOS.i36[i], r: DADOS.reg[i]})).filter(p => p.x != null);
  const lim = (a, q) => { const s = a.map(Math.abs).sort((u, v) => u - v); return Math.max(1, s[Math.floor(s.length * q)]) * 1.08; };
  const lx = lim(pts.map(p => p.x), 0.98), ly = lim(pts.map(p => p.y), 0.98);
  const x = v => m.l + (W - m.l - m.r) * (Math.max(-lx, Math.min(lx, v)) + lx) / (2 * lx);
  const y = v => m.t + (H - m.t - m.b) * (1 - (Math.max(-ly, Math.min(ly, v)) + ly) / (2 * ly));
  const svg = el('svg', {width: W, height: H, role: 'img'});
  const cw = (W - m.l - m.r) / 2, ch = (H - m.t - m.b) / 2;
  [['R3', m.l, m.t], ['R4', m.l + cw, m.t], ['R1', m.l, m.t + ch], ['R2', m.l + cw, m.t + ch]].forEach(([k, x0, y0]) => {
    svg.appendChild(el('rect', {x: x0, y: y0, width: cw, height: ch, fill: css(CORES[k]), opacity: 0.08}));
    const esq = k === 'R3' || k === 'R1', cima = k === 'R3' || k === 'R4';
    svg.appendChild(texto('text', {x: esq ? x0 + 8 : x0 + cw - 8, y: cima ? y0 + 16 : y0 + ch - 8, 'text-anchor': esq ? 'start' : 'end', class: 'quad', fill: css(CORES[k])}, TXT[k]));
  });
  svg.appendChild(el('rect', {x: x(-0.5), y: m.t, width: x(0.5) - x(-0.5), height: H - m.t - m.b, fill: css('--ink-3'), opacity: 0.1}));
  const g = el('g', {class: 'eixo'});
  g.appendChild(el('line', {class: 'grade', x1: x(0), x2: x(0), y1: m.t, y2: H - m.b}));
  g.appendChild(el('line', {class: 'grade', x1: m.l, x2: W - m.r, y1: y(0), y2: y(0)}));
  [-Math.floor(lx), 0, Math.floor(lx)].forEach(v => g.appendChild(texto('text', {x: x(v), y: H - m.b + 14, 'text-anchor': 'middle'}, fmt(v, 0, true))));
  [-Math.floor(ly), 0, Math.floor(ly)].forEach(v => g.appendChild(texto('text', {x: m.l - 6, y: y(v) + 4, 'text-anchor': 'end'}, fmt(v, 0, true))));
  g.appendChild(texto('text', {x: (m.l + W - m.r) / 2, y: H - 4, 'text-anchor': 'middle'}, TXT.eixoX));
  g.appendChild(texto('text', {x: 12, y: (m.t + H - m.b) / 2, 'text-anchor': 'middle', transform: `rotate(-90 12 ${(m.t + H - m.b) / 2})`}, TXT.eixoY));
  svg.appendChild(g);
  pts.forEach(p => svg.appendChild(el('circle', {cx: x(p.x), cy: y(p.y), r: 2.2, fill: css(CORES[p.r]), opacity: 0.28})));
  const rast = pts.slice(-52);
  let d = ''; rast.forEach((p, i) => d += (i ? 'L' : 'M') + x(p.x).toFixed(1) + ',' + y(p.y).toFixed(1));
  svg.appendChild(el('path', {d, class: 'linha', stroke: css('--ink'), 'stroke-width': 1.4, opacity: 0.7}));
  rast.forEach((p, i) => svg.appendChild(el('circle', {cx: x(p.x), cy: y(p.y), r: 2.6, fill: css('--ink'), opacity: 0.25 + 0.6 * i / rast.length})));
  const h = pts[pts.length - 1];
  svg.appendChild(el('circle', {cx: x(h.x), cy: y(h.y), r: 9, fill: css(CORES[h.r]), stroke: css('--surface'), 'stroke-width': 3}));
  svg.appendChild(texto('text', {x: x(h.x), y: y(h.y) - 14, 'text-anchor': 'middle', class: 'quad', fill: css('--ink')}, TXT.hoje));
  box.appendChild(svg);
  const dc = dica(box);
  svg.addEventListener('mousemove', ev => {
    const r = box.getBoundingClientRect(), px = ev.clientX - r.left, py = ev.clientY - r.top;
    let mel = null, dist = 400; pts.forEach(p => { const q = (x(p.x) - px) ** 2 + (y(p.y) - py) ** 2; if (q < dist) { dist = q; mel = p; } });
    if (!mel) { dc.hidden = true; return; }
    dc.textContent = ''; const b = document.createElement('b'); b.textContent = dataTxt(mel.d); dc.appendChild(b);
    linhaDica(dc, TXT.eixoX, fmt(mel.x, 2, true)); linhaDica(dc, TXT.eixoY, fmt(mel.y, 2, true));
    const f = document.createElement('div'); f.textContent = TXT[mel.r]; dc.appendChild(f);
    dc.hidden = false; dc.style.left = Math.max(0, Math.min(W - 200, px + 12)) + 'px'; dc.style.top = Math.max(0, py - 90) + 'px';
  });
  svg.addEventListener('mouseleave', () => { dc.hidden = true; });
}

function gauge() {
  const box = document.getElementById('g-gauge'); if (!box) return; box.textContent = '';
  const v = +box.dataset.v, W = box.clientWidth, H = box.clientHeight;
  const cx = W / 2, cy = H - 14, R = Math.min(W / 2 - 16, H - 30), r0 = R * 0.66;
  const ang = p => Math.PI * (1 - p / 100);
  const pt = (p, rr) => [cx + rr * Math.cos(ang(p)), cy - rr * Math.sin(ang(p))];
  const arco = (a, b, cor, op) => {
    const [x1, y1] = pt(a, R), [x2, y2] = pt(b, R), [x3, y3] = pt(b, r0), [x4, y4] = pt(a, r0);
    return el('path', {d: `M${x1},${y1} A${R},${R} 0 0 1 ${x2},${y2} L${x3},${y3} A${r0},${r0} 0 0 0 ${x4},${y4} Z`, fill: css(cor), opacity: op});
  };
  const svg = el('svg', {width: W, height: H});
  [[0, 15, '--div-pos-2', 0.9], [15, 35, '--div-pos-1', 0.8], [35, 65, '--div-0', 0.8], [65, 85, '--div-neg-1', 0.8], [85, 100, '--div-neg-2', 0.9]]
    .forEach(([a, b, c, o]) => svg.appendChild(arco(a + 0.4, b - 0.4, c, o)));
  const g = el('g', {class: 'eixo'});
  [0, 15, 35, 65, 85, 100].forEach(p => { const [tx, ty] = pt(p, R + 10); g.appendChild(texto('text', {x: tx, y: ty + 4, 'text-anchor': p < 50 ? 'end' : p > 50 ? 'start' : 'middle'}, p)); });
  const [px, py] = pt(5, r0 - 14), [qx, qy] = pt(95, r0 - 14);
  g.appendChild(texto('text', {x: px + 6, y: py, 'text-anchor': 'start'}, TXT.pessimismo));
  g.appendChild(texto('text', {x: qx - 6, y: qy, 'text-anchor': 'end'}, TXT.otimismo));
  svg.appendChild(g);
  const [nx, ny] = pt(v, R - 6);
  svg.appendChild(el('line', {x1: cx, y1: cy, x2: nx, y2: ny, stroke: css('--ink'), 'stroke-width': 3, 'stroke-linecap': 'round'}));
  svg.appendChild(el('circle', {cx, cy, r: 7, fill: css('--ink')}));
  box.appendChild(svg);
}

function grafSent() {
  const box = document.getElementById('g-sent'); if (!box || !SENT) return; box.textContent = '';
  const D = SENT, W = box.clientWidth, H = box.clientHeight, m = {l: 30, r: 52, t: 8, b: 22}, n = D.d.length;
  const x = i => m.l + (W - m.l - m.r) * i / (n - 1), y = v => m.t + (H - m.t - m.b) * (1 - v / 100);
  const li = D.ibov.map(Math.log), lo = Math.min(...li), hi = Math.max(...li), yi = v => m.t + (H - m.t - m.b) * (1 - (Math.log(v) - lo) / (hi - lo));
  const svg = el('svg', {width: W, height: H});
  svg.appendChild(el('rect', {x: m.l, y: y(15), width: W - m.l - m.r, height: y(0) - y(15), fill: css('--div-pos-2'), opacity: 0.1}));
  svg.appendChild(el('rect', {x: m.l, y: y(100), width: W - m.l - m.r, height: y(85) - y(100), fill: css('--div-neg-2'), opacity: 0.1}));
  const g = el('g', {class: 'eixo'});
  [0, 15, 50, 85, 100].forEach(v => { g.appendChild(el('line', {class: 'grade', x1: m.l, x2: W - m.r, y1: y(v), y2: y(v)})); g.appendChild(texto('text', {x: m.l - 6, y: y(v) + 4, 'text-anchor': 'end'}, v)); });
  [20000, 50000, 100000, 200000].forEach(p => { if (Math.log(p) > lo && Math.log(p) < hi) g.appendChild(texto('text', {x: W - m.r + 6, y: yi(p) + 4, 'text-anchor': 'start'}, fmt(p / 1000, 0) + ' ' + TXT.mil)); });
  eixoAnos(g, D.d, x, H, W);
  svg.appendChild(g);
  let a = '', b = '';
  D.v.forEach((v, i) => a += (i ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(v).toFixed(1));
  D.ibov.forEach((v, i) => b += (i ? 'L' : 'M') + x(i).toFixed(1) + ',' + yi(v).toFixed(1));
  svg.appendChild(el('path', {d: b, class: 'linha', stroke: css('--ink'), opacity: 0.55}));
  svg.appendChild(el('path', {d: a, class: 'linha', stroke: css('--s7')}));
  const mira = el('line', {class: 'mira', y1: m.t, y2: H - m.b, visibility: 'hidden'}); svg.appendChild(mira);
  box.appendChild(svg);
  const dc = dica(box);
  svg.addEventListener('mousemove', ev => {
    const r = box.getBoundingClientRect(), i = Math.max(0, Math.min(n - 1, Math.round((ev.clientX - r.left - m.l) / (W - m.l - m.r) * (n - 1))));
    mira.setAttribute('x1', x(i)); mira.setAttribute('x2', x(i)); mira.setAttribute('visibility', 'visible');
    dc.textContent = ''; const bb = document.createElement('b'); bb.textContent = dataTxt(D.d[i]); dc.appendChild(bb);
    linhaDica(dc, TXT.sent, fmt(D.v[i], 0)); linhaDica(dc, TXT.ibov, fmt(D.ibov[i], 0));
    dc.hidden = false; dc.style.left = Math.max(0, x(i) + 12 + 200 > W ? x(i) - 12 - dc.offsetWidth : x(i) + 12) + 'px'; dc.style.top = '8px';
  });
  svg.addEventListener('mouseleave', () => { dc.hidden = true; mira.setAttribute('visibility', 'hidden'); });
}

const LEIT = {
  spAcima: 'paga acima dos pares: o mercado cobra um prêmio por um risco que o grupo comparável não tem.',
  spLinha: 'paga em linha com os pares de setor, prazo e indexador.',
  spAbaixo: 'paga abaixo dos pares: o mercado vê este crédito como mais seguro que o do grupo comparável.',
  abreForte: 'O spread abriu mais de 40 pontos em 21 pregões, movimento que costuma acompanhar notícia ou estresse.',
  abre: 'O spread abriu entre 15 e 40 pontos em 21 pregões.',
  fecha: 'O spread fechou mais de 15 pontos em 21 pregões.',
  estavel: 'O spread ficou estável em 21 pregões (menos de 15 pontos).',
  semHist: 'Sem histórico de 21 pregões para medir a variação.',
  semPreco: 'As debêntures desta empresa não têm spread calculado no Grafo de Crédito hoje.',
  contAlerta: 'A contabilidade acende alerta',
  contOk: 'A contabilidade não acende alerta',
  ambosOk: 'Os dois lados contam a mesma história: balanço sem alerta e crédito sem prêmio fora do normal.',
  soCont: 'O alerta está só na contabilidade: o mercado de crédito não cobra prêmio extra. Ou o sinal contábil é ruído (aquisição, mudança de critério), ou o crédito ainda não precificou.',
  soCred: 'O alerta está só no crédito: o balanço não mostra problema, mas o mercado cobra prêmio ou abriu o spread. Vale procurar o que o balanço ainda não mostra (liquidez, evento, governança, notícia).',
  ambos: 'Os dois lados acendem alerta ao mesmo tempo, a combinação que mais pede atenção no estudo.',
  mscore: 'M-Score', limiar: 'limiar', accrual: 'Accrual ratio', altman: 'Z-Score de Altman', debs: 'Debêntures',
  codigo: 'Código', indexador: 'Indexador', venc: 'Vencimento', garantia: 'Garantia', spread: 'Spread (bps)', justo: 'Justo pelos pares',
  desvio: 'Desvio (bps)', dp: 'Em desvios', d21: 'Variação 21 pregões', credito: 'Crédito.', contab: 'Contabilidade.', junto: 'Juntos.',
  mediana: 'Na mediana das debêntures, a empresa', acimaLim: 'acima do limiar, padrão associado a lucro manipulado', abaixoLim: 'abaixo do limiar',
  zonaTxt: 'Zona de Altman:', qualTxt: 'Qualidade dos lucros:'};

function ficha(e) {
  const f = document.getElementById('e-ficha'); f.textContent = '';
  if (!e) return;
  const cab = document.createElement('div'); cab.className = 'ficha-cab';
  const h = document.createElement('h3'); h.textContent = e.n; const s = document.createElement('span'); s.textContent = e.t + ' · ' + (VAL[e.s] || e.s || '');
  cab.append(h, s); f.appendChild(cab);
  const ind = document.createElement('dl'); ind.className = 'ficha-ind';
  const alertaM = e.m > EMP.limiar, alertaZ = e.zz && /risco|estresse|distress/i.test(e.zz);
  const tile = (rot, val, sub, cls) => { const d = document.createElement('div'), dt = document.createElement('dt'), dd = document.createElement('dd'), ds = document.createElement('dd');
    dt.textContent = rot; dd.textContent = val; if (cls) dd.className = cls; ds.className = 'sub'; ds.textContent = sub; d.append(dt, dd, ds); ind.appendChild(d); };
  tile(LEIT.mscore, fmt(e.m, 2), (alertaM ? LEIT.acimaLim : LEIT.abaixoLim) + ' (' + fmt(EMP.limiar, 2) + ')' + (e.al ? ' · ' + (VAL[e.al] || e.al) : ''), alertaM ? 'alerta' : 'ok');
  tile(LEIT.accrual, e.ac == null ? '–' : fmt(e.ac * 100, 1) + '%', LEIT.qualTxt + ' ' + (VAL[e.q] || e.q || '–'), '');
  tile(LEIT.altman, fmt(e.z, 2), LEIT.zonaTxt + ' ' + (VAL[e.zz] || e.zz || '–'), alertaZ ? 'alerta' : '');
  f.appendChild(ind);
  const w = document.createElement('div'); w.className = 'tabela-wrap';
  const t = document.createElement('table'), th = t.createTHead().insertRow();
  [LEIT.codigo, LEIT.indexador, LEIT.venc, LEIT.garantia, LEIT.spread, LEIT.justo, LEIT.desvio, LEIT.dp, LEIT.d21].forEach(c => { const x = document.createElement('th'); x.textContent = c; th.appendChild(x); });
  const tb = t.createTBody();
  e.deb.forEach(d => { const r = tb.insertRow();
    [d.c, d.ix, dataTxt(+d.v.replaceAll('-', '')), VAL[d.g] || d.g || '–', fmt(d.sp, 0), fmt(d.j, 0), fmt(d.dv, 0, true), fmt(d.dp, 2, true), d.d21 == null ? '–' : fmt(d.d21, 0, true)]
      .forEach(v => { r.insertCell().textContent = v; }); });
  w.appendChild(t); f.appendChild(w);
  const dps = e.deb.map(d => d.dp).filter(v => v != null).sort((a, b) => a - b), med = dps.length ? dps[Math.floor(dps.length / 2)] : null;
  const d21 = e.deb.map(d => d.d21).filter(v => v != null), maxD = d21.length ? Math.max(...d21) : null, minD = d21.length ? Math.min(...d21) : null;
  const cred = med == null ? LEIT.semPreco : LEIT.mediana + ' ' + (med >= 1 ? LEIT.spAcima : med <= -1 ? LEIT.spAbaixo : LEIT.spLinha);
  const mov = maxD == null ? LEIT.semHist : maxD > 40 ? LEIT.abreForte : maxD > 15 ? LEIT.abre : minD < -15 ? LEIT.fecha : LEIT.estavel;
  const alCont = alertaM || alertaZ, alCred = (med != null && med >= 1) || (maxD != null && maxD > 40);
  const junto = alCont && alCred ? LEIT.ambos : alCont ? LEIT.soCont : alCred ? LEIT.soCred : LEIT.ambosOk;
  const L = document.createElement('div'); L.className = 'leitura-emp';
  const par = (rot, txt) => { const p = document.createElement('p'), b = document.createElement('b'); b.textContent = rot + ' '; p.append(b, txt); L.appendChild(p); };
  par(LEIT.credito, cred + ' ' + mov);
  par(LEIT.contab, (alCont ? LEIT.contAlerta : LEIT.contOk) + ': M-Score ' + fmt(e.m, 2) + ', Altman ' + fmt(e.z, 2) + '.');
  par(LEIT.junto, junto);
  f.appendChild(L);
}

function iniciarEmp() {
  const inp = document.getElementById('e-busca'); if (!inp) return;
  fetch('/regimes/empresas.json').then(r => r.json()).then(d => { EMP = d; montarEmp(inp); }).catch(() => {});
}

function montarEmp(inp) {
  const dl = document.getElementById('e-lista'), rot = e => e.n + ' (' + e.t + ')';
  EMP.lista.forEach(e => { const o = document.createElement('option'); o.value = rot(e); dl.appendChild(o); });
  const achar = () => { const v = inp.value.trim().toLowerCase(); return EMP.lista.find(e => rot(e).toLowerCase() === v) || EMP.lista.find(e => e.t.toLowerCase() === v); };
  inp.addEventListener('change', () => { const e = achar(); if (e) ficha(e); });
  inp.addEventListener('input', () => { const e = achar(); if (e) ficha(e); });
  inp.value = rot(EMP.lista[0]); ficha(EMP.lista[0]);
}

function tudo() {
  mapa(); gauge(); grafSent();
  desenhar('g-juros', DADOS, [{k: 'selic', cor: '--ink'}, {k: 'ltn', cor: '--s7'}], DADOS.corte, v => v ? '--s3' : '--s8', false, v => v ? TXT.corte : TXT.alta);
  desenhar('g-infl', DADOS, [{k: 'i12', cor: '--ink'}, {k: 'i36', cor: '--s7'}], DADOS.sobe, v => v ? '--s8' : '--s3', false, v => v ? TXT.subindo : TXT.caindo);
  desenhar('g-ibov', DADOS, [{k: 'ibov', cor: '--ink'}], DADOS.reg, v => CORES[v], true, v => TXT[v]);
}
tudo(); iniciarEmp();
let espera; window.addEventListener('resize', () => { clearTimeout(espera); espera = setTimeout(tudo, 150); });
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', tudo);
"""


def json_empresas(emp: dict) -> str:
    """Arquivo à parte (regimes/empresas.json): nomes e códigos não passam pela tradução do JavaScript."""
    return json.dumps({k: emp[k] for k in ("lista", "limiar")}, ensure_ascii=False, separators=(",", ":"))


def js(r: dict, s: dict | None = None, emp: dict | None = None) -> str:
    valores = {v: v for v in (emp or {}).get("valores", [])}
    return (JS.replace("__DADOS__", json.dumps(dados_grafico(r), separators=(",", ":")))
              .replace("__SENT__", json.dumps(s["graf"] if s else None, separators=(",", ":")))
              .replace("__VALORES__", "{" + ", ".join(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}" for k, v in valores.items()) + "}"))
