"""Regimes de juros e inflação (www.alissonprata.io/regimes), linha de estudo do Alisson, 02/12/2026.

Cada dia útil desde 2005 cai em um de quatro regimes, cruzando dois sinais públicos:
- Juros: LTN de 1 ano (coletor/tesouro_ltn.py) menos 0,11 p.p. (prêmio da LTN sobre o swap pré-DI de 360 dias,
  mediana de 2005 a 2019) contra a Selic meta (SGS 432). Corte quando essa taxa fica 0,3 p.p. ou mais abaixo da Selic;
  alta quando fica 0,3 p.p. ou mais acima; entre as duas, mantém o estado anterior.
- Inflação: IPCA de 12 meses contra o IPCA de 36 meses anualizado (SGS 433). Subindo quando o de 12 meses é maior.
  O IPCA de um mês entra no dia 10 do mês seguinte, a data típica da divulgação do IBGE.

Retorno por regime: o retorno do Ibovespa (coletor/ibovespa.py) e do CDI entre dois pregões vai para o regime do
pregão anterior, o último conhecido no momento da decisão. Retorno real descontado pelo IPCA do mês, distribuído
pelos dias úteis do mês; o cálculo para no último mês com IPCA publicado.

Decisões do Alisson em 02/12/2026: página descritiva, sem recomendação; metodologia própria e publicada inteira;
LTN de 1 ano no lugar do swap de 360 dias (descontinuado no SGS em 2019); banda de 0,5 p.p. no sinal de juros.
Decisões do Alisson em 02/12/2026 (segunda rodada): classes pelos índices de mercado (IMA da ANBIMA, IDIV e IFIX da
B3, ouro e S&P 500 em reais) com a leitura "enquanto durou" ao lado de janelas de 3, 6 e 12 meses depois da entrada,
e a tabela por ano civil. IHFA e IDA ficaram de fora: sem fonte acessível pelo coletor.
11/12/2026 (pedido do Alisson): o IHFA entra, pela planilha pública do histórico no ANBIMA Data, como grupo próprio
(multimercados).
11/12/2026 (pedido do Alisson): IDA-DI e IDA-IPCA (debêntures), também do ANBIMA Data, cada um no grupo do seu
indexador (caixa e pós-fixado; inflação).
11/12/2026 (pedido do Alisson): aproximar um modelo quantitativo de regimes de mercado que não publica a metodologia
e não é citado no site. Primeira rodada: banda de 0,25 p.p. (era 0,5) e IPCA valendo no dia 10 (era 15).
11/12/2026, segunda rodada, contra a lista de episódios de "inflação subindo, juros em corte" de 2008 a 2020 de um
relatório de jun/2025, que compara o swap de 360 dias com a Selic: a LTN passa a entrar descontada do prêmio sobre o
swap (0,11 p.p.) e a banda vai a 0,3 p.p. Sobreposição dos dias desse regime com a lista: 0,69 para 0,74; concordância
com o sinal pelo swap de 2005 a 2019: 96% para 99%; virada para corte em 2025 no dia seguinte ao do relatório (era
13 dias depois). Testados também médias móveis do spread (3 a 21 pregões), Selic do dia seguinte ao Copom e outras
regras de inflação (12x24, 12x60, tendência de 1 a 6 meses, 3 e 6 meses anualizados contra 12): 12x36 segue a melhor,
e os fins de episódio da lista caem nas datas de divulgação do IPCA, como aqui.
"""

import bisect
import aviso
import csv
import json
import math
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BCB = RAIZ / "dados" / "bcb"
PREMIO_LTN = 0.11  # LTN de 1 ano menos swap pré-DI de 360 dias, mediana de 2005 a 2019
BANDA = 0.3
DIA_IPCA = 10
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
            sp = ltn[d] - PREMIO_LTN - selic[d]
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
    bruto = [(x["d"], x["ltn"] - PREMIO_LTN < x["selic"]) for x in dias if x["ltn"] is not None]
    trocas = [i for i in range(1, len(bruto)) if bruto[i][1] != bruto[i - 1][1]]
    curtos = sum(1 for a, b in zip(trocas, trocas[1:]) if (bruto[b][0] - bruto[a][0]).days < 20)

    hoje = dias[-1]
    ultimo_ltn = next(x for x in reversed(dias) if x["ltn"] is not None)
    return {"dias": dias, "acum": {k: anual(k) for k in list(REGIMES) + ["JTrue", "JFalse", "ITrue", "IFalse", "total"]},
            "eps": eps, "trans": trans, "hoje": hoje, "ltn_ref": ultimo_ltn, "ini_juros": inicio_estado("corte"),
            "ini_infl": inicio_estado("sobe"), "ciclos_juros": ciclos("corte"), "ciclos_infl": ciclos("sobe"),
            "ultimo_ipca": ultimo_ipca, "sem_banda": (len(trocas), curtos),
            "dur_media": round(sum(e["corridos"] for e in eps if not e["aberto"]) / max(1, sum(1 for e in eps if not e["aberto"]))), "primeiro": next(x["d"] for x in dias if x["reg"])}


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

CLASSES = [("cdi", "CDI"), ("imas", "IMA-S (títulos pós-fixados)"), ("irfm", "IRF-M (prefixados)"),
           ("imab5", "IMA-B 5 (IPCA+ até 5 anos)"), ("imab", "IMA-B (IPCA+)"), ("imab5p", "IMA-B 5+ (IPCA+ acima de 5 anos)"),
           ("idadi", "IDA-DI (debêntures em CDI)"), ("idaipca", "IDA-IPCA (debêntures em IPCA+)"),
           ("ihfa", "IHFA (multimercados)"), ("ibov", "Ibovespa"), ("smal", "Small caps (SMAL11)"), ("idiv", "IDIV (dividendos)"), ("ifix", "IFIX (fundos imobiliários)"),
           ("dolar", "Dólar (PTAX)"), ("ouro", "Ouro em reais"), ("sp500", "S&amp;P 500 em reais")]
CURTO = {"ipca45": "IPCA+4,5%", "dolar5": "Dólar+5%", "poup": "Poupança", "cdi": "CDI", "imas": "IMA-S", "irfm": "IRF-M", "imab5": "IMA-B 5", "imab": "IMA-B", "imab5p": "IMA-B 5+", "idadi": "IDA-DI", "idaipca": "IDA-IPCA", "ihfa": "IHFA", "ibov": "Ibovespa",
         "smal": "SMAL11", "idiv": "IDIV", "ifix": "IFIX", "dolar": "Dólar", "ouro": "Ouro", "sp500": "S&amp;P 500", "ipca": "IPCA"}
# classes da tabela por ano, na ordem da legenda: os índices que o mercado costuma usar nesse tipo de tabela
ANO_CLASSES = ["cdi", "poup", "irfm", "imab", "ihfa", "ibov", "smal", "idiv", "ifix", "dolar", "ouro", "sp500"]
ACUM_ANOS = (10, 20)  # colunas de retorno acumulado no fim da tabela
JANELAS = [(63, "3 meses"), (126, "6 meses"), (252, "12 meses")]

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


def _poupanca() -> tuple[list, list]:
    """Número-índice da poupança nos fins de mês. Cada mês rende a taxa do dia 1 (séries 25 e 195 do SGS, regra antiga
    até 03/05/2012 e a nova depois), aproximando o aniversário mensal por um único dia."""
    ant, nov = _csv(BCB / "poupanca_antiga.csv"), _csv(BCB / "poupanca_nova.csv")
    mudanca = _d(nov[0]["data"])
    taxa = {}
    for x in [y for y in ant if _d(y["data"]) < mudanca] + nov:
        d = _d(x["data"])
        taxa.setdefault((d.year, d.month), float(x["valor"]) / 100)
    datas, vals, nivel = [], [], 1.0
    for (a, m), t in sorted(taxa.items()):
        nivel *= 1 + t
        datas.append((date(a + (m == 12), m % 12 + 1, 1)) - timedelta(days=1))
        vals.append(nivel)
    return datas, vals


def _no_dia(serie: tuple[list, list], d: date) -> float | None:
    i = bisect.bisect_right(serie[0], d) - 1
    return serie[1][i] if i >= 0 else None


def classes(r: dict) -> dict | None:
    """Retorno real anualizado e episódios acima do CDI, por classe e por regime."""
    try:
        cdi_l = [(_d(x["data"]), float(x["valor"])) for x in _csv(BCB / "cdi_diario.csv")]
        ipca_l = {(_d(x["data"]).year, _d(x["data"]).month): float(x["valor"]) / 100 for x in _csv(BCB / "ipca_mensal_calc.csv")}
        merc = RAIZ / "dados" / "mercado"
        ptax = _serie_csv(BCB / "ptax_venda.csv", "valor")
        series = {"smal": _serie_csv(merc / "smal11.csv", "fechamento"), "dolar": ptax,
                  "ouro": _em_reais(_serie_csv(merc / "ouro_usd.csv", "fechamento"), ptax),
                  "sp500": _em_reais(_serie_csv(merc / "sp500tr_usd.csv", "fechamento"), ptax)}
        for k, col in (("imas", "IMA-S"), ("irfm", "IRF-M"), ("imab5", "IMA-B 5"), ("imab", "IMA-B"), ("imab5p", "IMA-B 5+")):
            series[k] = _serie_csv(merc / "ima.csv", col)
        series["ihfa"] = _serie_csv(merc / "ihfa.csv", "IHFA")
        for k, col in (("idadi", "IDA-DI"), ("idaipca", "IDA-IPCA")):
            series[k] = _serie_csv(merc / "ida.csv", col)
        for k, col in (("idiv", "IDIV"), ("ifix", "IFIX")):
            series[k] = _serie_csv(merc / "indices_b3.csv", col)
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
    series["poup"] = _poupanca()
    series["ibov"] = _serie_csv(RAIZ / "dados" / "mercado" / "ibovespa.csv", "fechamento")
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
            if v0 is None or v1 is None or x["d"] < series[k][0][0]:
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
            out[reg][k] = {"real": aa(s[1] - s[2]), "sobre_cdi": aa(s[1] - s[3]), "vence": vence, "n": n, "du": s[0],
                           "jan": _janelas(r, reg, series, series[k], datas)}
    inicio = {k: series[k][0][0] for k, _ in CLASSES}
    anos = _por_ano(r, series, ipca_l)
    return {"tab": out, "inicio": inicio, "anos": anos, "acum": _acumulado(anos)}


def _em_reais(usd: tuple[list, list], ptax: tuple[list, list]) -> tuple[list, list]:
    par = [(d, v * p) for d, v in zip(*usd) if (p := _no_dia(ptax, d))]
    return [d for d, _ in par], [v for _, v in par]


def _janelas(r: dict, reg: str, series: dict, serie: tuple, datas: list) -> dict:
    """Retorno acima da inflação acumulado 3, 6 e 12 meses depois da entrada no regime, mesmo que ele mude no meio.
    Só entram episódios com a janela inteira observada (IPCA publicado até o fim)."""
    out = {}
    for du, _ in JANELAS:
        reais, vence = [], 0
        for e in r["eps"]:
            i = bisect.bisect_left(datas, e["ini"])
            if e["reg"] != reg or i + du >= len(datas) or e["ini"] < serie[0][0]:
                continue
            fim = datas[i + du]
            v = [_no_dia(x, d) for x in (serie, series["_ipca"], series["cdi"]) for d in (e["ini"], fim)]
            if None in v:
                continue
            reais.append(v[1] / v[0] / (v[3] / v[2]) - 1)
            vence += v[1] / v[0] > v[5] / v[4]
        reais.sort()
        n = len(reais)
        out[du] = {"med": (reais[(n - 1) // 2] + reais[n // 2]) / 2 if n else None, "n": n, "vence": vence}
    return out


def _por_ano(r: dict, series: dict, ipca_l: dict) -> list:
    """Retorno nominal de cada classe por ano civil e o regime em que o ano mais ficou (tabela por ano)."""
    ult = r["dias"][-1]["d"]
    out = []
    for ano in range(2005, ult.year + 1):
        ini, fim = date(ano - 1, 12, 31), min(date(ano, 12, 31), ult)
        ret = {}
        for k in ANO_CLASSES:
            if series[k][0][0] > ini:
                continue
            v0, v1 = _no_dia(series[k], ini), _no_dia(series[k], fim)
            if v0 and v1:
                ret[k] = v1 / v0 - 1
        meses = [ipca_l[(ano, m)] for m in range(1, 13) if (ano, m) in ipca_l]
        ret["ipca"] = math.prod(1 + x for x in meses) - 1 if meses else None
        # meta de retorno: IPCA + 4,5% ao ano, proporcional aos dias no ano em curso
        frac = (fim - ini).days / (date(ano, 12, 31) - ini).days
        ret["ipca45"] = (1 + ret["ipca"]) * 1.045 ** frac - 1 if ret["ipca"] is not None else None
        ret["dolar5"] = (1 + ret["dolar"]) * 1.05 ** frac - 1 if ret.get("dolar") is not None else None
        regs = [x["reg"] for x in r["dias"] if x["d"].year == ano and x["reg"]]
        dom = max(REGIMES, key=regs.count) if regs else None
        out.append({"ano": ano, "ret": ret, "reg": dom, "fr": regs.count(dom) / len(regs) if regs else None,
                    "parcial": fim < date(ano, 12, 31), "meses_ipca": len(meses), "ate": fim})
    return out


def _acumulado(anos: list) -> list:
    """Retorno acumulado nos últimos N anos da tabela (compondo os anos), só das classes com todos os N anos."""
    out = []
    for n in ACUM_ANOS:
        ult = anos[-n:]
        if len(ult) < n:
            continue
        ret = {}
        for k in ANO_CLASSES + ["ipca", "ipca45", "dolar5"]:
            vs = [a["ret"].get(k) for a in ult]
            if any(v is None for v in vs):
                continue
            ac = math.prod(1 + v for v in vs) - 1
            ret[k] = (ac, (1 + ac) ** (1 / n) - 1)
        out.append({"n": n, "de": ult[0]["ano"], "ate": ult[-1]["ano"], "parcial": ult[-1]["parcial"], "ret": ret})
    return out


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
    z, mdp = {}, {}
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
                mdp.setdefault(i, {})[col] = m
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
                              "contrib": None if zz is None else sinal * zz, "invertido": sinal < 0,
                              "media": mdp.get(i, {}).get(col)})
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

# bancos S1/S2 com ações na B3 (decisão do Alisson em 02/12/2026): código do conglomerado no IF.data -> (nome, raiz do CNPJ da companhia listada)
BANCOS_LISTADOS = {"1000080099": ("Itaú Unibanco", "60872504"), "1000080329": ("Banco do Brasil", "00000000"),
                   "1000080075": ("Bradesco", "60746948"), "1000080185": ("Santander Brasil", "90400888"),
                   "1000080336": ("BTG Pactual", "30306294"), "1000080154": ("Banrisul", "92702067"),
                   "1000081593": ("Banco do Nordeste", "07237373")}


def _spread(linha: dict) -> float | None:
    for c in ("spread_di_bps", "zspread_comparavel_bps"):
        if linha.get(c):
            return float(linha[c])
    return None


def _baixar_json(url: str):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "alissonprata.io"})
    return json.load(urllib.request.urlopen(req, timeout=60))


def empresas() -> dict | None:
    """Empresas do painel de qualidade dos lucros com debênture no Grafo, financeiras do Grafo e bancos S1/S2 (CAMELS)."""
    try:
        b = _baixar_json("https://beneish.alissonprata.io/dados.json")
        g = json.loads((RAIZ / "site" / "public" / "grafo-credito" / "dados.json").read_text(encoding="utf-8"))
    except Exception as e:
        print(f"regimes: painel de empresas indisponível ({e})")
        return None
    try:
        bc = _baixar_json("https://beneish.alissonprata.io/bancos.json")
    except Exception as e:
        print(f"regimes: painel de bancos indisponível ({e})")
        bc = None
    arqs = sorted((RAIZ / "dados" / "derivados" / "precificacao").glob("????-??-??.csv"))
    hist = {}
    if len(arqs) > 21:
        ant = {x["codigo"]: _spread(x) for x in _csv(arqs[-22])}
        hoje = {x["codigo"]: _spread(x) for x in _csv(arqs[-1])}
        hist = {c: hoje[c] - ant[c] for c in hoje if hoje[c] is not None and ant.get(c) is not None}
    # só empresas com ações negociadas na B3 no último mês (coletor/b3_sentimento.py, FCA da CVM x COTAHIST)
    tickers = {}
    for x in _csv(RAIZ / "dados" / "b3" / "empresas_listadas.csv"):
        tickers.setdefault(x["cnpj"][:8], []).append(x["ticker"])
    tk = lambda raiz: " / ".join(sorted(tickers[raiz]))
    por_raiz = {}
    for a in g["ativos"].values():
        por_raiz.setdefault(a["cnpj"][:8], []).append(a)

    def debs(lista):
        return [{"c": a["codigo"], "ix": a["indexador"], "v": a["vencimento"], "sp": a.get("spread"), "j": a.get("justo_pares"),
                 "dv": a.get("desvio"), "dp": a.get("dp"), "d21": hist.get(a["codigo"])} for a in sorted(lista, key=lambda a: a["vencimento"])]

    inst = {x["codigo"]: x for x in (bc or {}).get("instituicoes", [])}
    pares = (bc or {}).get("pares", {})

    def camels(x):
        return {"al": x.get("alerta"), "si": x.get("sinais", []), "tipo": x["tipo"], "seg": x["segmento"], "i": x["ind"],
                "i1": x["ind_t1"], "pb": pares.get(x["tipo"], {}).get("basileia"), "mot": x.get("motivo")}

    lista, valores, vistos = [], set(), set()
    for e in b["empresas"]:
        ds = por_raiz.get(e["cnpj"][:8])
        if not ds or e.get("erro") or e.get("mscore") is None or e["cnpj"][:8] not in tickers:
            continue
        item = {"k": "emp", "t": tk(e["cnpj"][:8]), "n": e["nome"], "s": e.get("setor"), "deb": debs(ds),
                "m": e["mscore"], "al": e.get("alerta"), "ac": e.get("accrual"), "q": e.get("qualidade"),
                "z": (e.get("zscore") or {}).get("z"), "zz": (e.get("zscore") or {}).get("zona")}
        if all(d["sp"] is None for d in item["deb"]):
            continue  # sem preço de mercado não há leitura de crédito
        vistos.add(e["cnpj"][:8])
        valores |= {item["s"], item["al"], item["q"], item["zz"]}
        lista.append(item)
    # financeiras do Grafo fora do painel de lucros (o M-Score não se aplica a elas)
    for raiz, ds in por_raiz.items():
        if raiz in vistos or raiz not in tickers or ds[0].get("segmento") != "financeiro" or all(a.get("spread") is None for a in ds):
            continue
        item = {"k": "fin", "t": tk(raiz), "n": ds[0]["emissor"], "s": "Financeiro", "deb": debs(ds)}
        lista.append(item)
    # bancos S1 e S2 listados: não emitem debêntures (captam por LF e CDB), só a leitura CAMELS
    for x in inst.values():
        nome, raiz = BANCOS_LISTADOS.get(x["codigo"], (None, None))
        if raiz in tickers and x["segmento"] in ("S1", "S2") and x.get("consolidacao") == "Conglomerado":
            lista.append({"k": "banco", "t": tk(raiz), "n": nome, "s": "Banco", "deb": [], "cm": camels(x)})
    for item in lista:
        if item.get("cm"):
            valores |= {item["cm"]["al"], item["cm"]["tipo"], item["s"], item["cm"]["mot"]}
    lista.sort(key=lambda x: x["n"].lower())
    db = str((bc or {}).get("data_base") or "")
    return {"lista": lista, "limiar": b.get("limiar", -1.78), "periodo": b.get("periodo", {}).get("fim"),
            "valores": sorted(v for v in valores if v), "datas_spread": [arqs[-22].stem, arqs[-1].stem] if hist else None,
            "data_base": f"{db[4:]}/{db[:4]}" if db else None, "anterior": (bc or {}).get("anterior"),
            "n_emp": sum(1 for x in lista if x["k"] == "emp"), "n_fin": sum(1 for x in lista if x["k"] == "fin"),
            "n_banco": sum(1 for x in lista if x["k"] == "banco")}



# ------------------------------------------------------------------ página

def _diagrama(r: dict) -> str:
    """Quatro regimes em 2x2 (colunas: juros; linhas: inflação) e o quadro do episódio atual."""
    reg_h = r["hoje"]["reg"]

    def circ(k):
        a = r["acum"][k]
        n = sum(1 for e in r["eps"] if e["reg"] == k)
        atual = k == reg_h
        selo = '<div class="aqui">Estamos aqui</div>' if atual else ""
        return f"""<div class="circ{' atual' if atual else ''}" style="--c:var({COR[k]})">{selo}<div class="nome">{NOME[k]}</div>
<div class="rot-ibov">Ibovespa</div><div class="grande">{_pct(a["ibov_real"], 1)}</div><div class="rot">ao ano, acima da inflação</div>
<div class="linha">{n} episódios · {_pct(a["fracao"], 0, False)} do tempo</div></div>"""

    ep = r["eps"][-1]
    saidas = sorted(((n, b) for (a, b), n in r["trans"].items() if a == reg_h), reverse=True)
    total = sum(n for n, _ in saidas)
    li = "".join(f'<li><span class="cor" style="background:var({COR[b]})"></span><div class="destino">{NOME[b]}</div><div class="v">{n} de {total}</div></li>' for n, b in saidas)
    feitos = sorted(e["corridos"] for e in r["eps"] if e["reg"] == reg_h and not e["aberto"])
    med = feitos[len(feitos) // 2] if feitos else None
    lado = f"""<aside class="painel ep-atual" style="--c:var({COR[reg_h]})">
<div class="kicker">Episódio atual</div>
<h3>{NOME[reg_h]}</h3>
<div class="sub">desde {_br(ep["ini"])} · {ep["corridos"]} dias</div>
<dl class="ep-nums"><div><dt>Ibovespa no episódio</dt><dd>{_pct(ep["ibov_ac"])}</dd></div><div><dt>CDI no episódio</dt><dd>{_pct(ep["cdi_ac"])}</dd></div></dl>
<p class="nota">Retornos nominais acumulados desde o início do episódio.</p>
{f'<h4>Duração</h4><p>Os episódios encerrados deste regime duraram {med} dias corridos na mediana.</p>' if med else ''}
<h4>Para onde este regime foi depois</h4>
<ul class="destinos">{li}</ul>
</aside>"""
    return f"""<div class="diag-wrap">
<div class="diagrama">
<div></div><div class="eixo-col">Juros em corte</div><div class="eixo-col">Juros em alta</div>
<div class="eixo-lin">Inflação subindo</div>{circ("R3")}{circ("R4")}
<div class="eixo-lin">Inflação caindo</div>{circ("R1")}{circ("R2")}
</div>
{lado}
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
            vence = f'<div class="pq">{x["vence"]} de {x["n"]} acima do CDI</div>' if k != "cdi" and x["n"] else '<div class="pq">referência</div>' if k == "cdi" else ""
            cel += f'<td class="{"hoje-col" if reg == reg_h else ""}"><div class="v">{_pct(x["real"])}</div>{vence}</td>'
        desde = "" if c["inicio"][k].year <= 2005 else f' <small>desde {c["inicio"][k].year}</small>'
        lin += f"<tr><td>{nome}{desde}</td>{cel}</tr>"
    return f'<div class="tabela-wrap"><table class="classes"><thead><tr><th>Retorno real ao ano</th>{cab}</tr></thead><tbody>{lin}</tbody></table></div>'


def _conclusao(r: dict, c: dict, reg: str) -> str:
    t = c["tab"][reg]
    ok = [(k, n, t[k]) for k, n in CLASSES if t[k]]
    ordem = sorted(ok, key=lambda x: -x[2]["real"])
    n_eps = len([e for e in r["eps"] if e["reg"] == reg and not e["aberto"]])
    acima = [n for k, n, x in ok if k != "cdi" and x["n"] and x["vence"] / x["n"] > 0.5]
    acima_li = "".join(f"<li>{n}</li>" for n in acima) or "<li>Nenhuma classe</li>"
    return f"""<div class="conclusao" style="--c:var({COR[reg]})">
<p><b>O que a lógica econômica espera.</b> {LOGICA[reg]}</p>
<p><b>O que a amostra mostrou</b> em {n_eps} episódios encerrados:</p>
<dl class="conc-dl"><div><dt>Maior retorno real</dt><dd>{ordem[0][1]}</dd></div><div><dt>Menor retorno real</dt><dd>{ordem[-1][1]}</dd></div></dl>
<p>Ganharam do CDI na maioria dos episódios:</p><ul class="conc-ul">{acima_li}</ul>
</div>"""


def _ano_a_ano(r: dict, c: dict) -> str:
    """Tabela por ano civil: classes da maior para a menor rentabilidade nominal, com o regime dominante do ano.
    Os anos rolam na horizontal; as colunas de 10 e 20 anos ficam fixas à direita, no mesmo quadro."""
    nomes = dict(CLASSES, ipca="IPCA (inflação)", poup="Poupança", ipca45="IPCA + 4,5% ao ano (meta de retorno)",
                 dolar5="Dólar + 5% ao ano (meta de retorno)")
    anos = ""
    for a in c["anos"]:
        cel = ""
        for k, v in sorted(((k, v) for k, v in a["ret"].items() if v is not None), key=lambda kv: -kv[1]):
            cel += (f'<li class="pt c-{k}" data-k="{k}" title="{nomes[k]}"><div class="pt-n">{CURTO[k]}</div>'
                    f'<div class="pt-v">{_pct(v)}</div></li>')
        ano = f'{a["ano"]}*' if a["parcial"] else str(a["ano"])
        reg = (f'<div class="pt-reg" style="--c:var({COR[a["reg"]]})" title="{NOME[a["reg"]]}, {_pct(a["fr"], 0, False)} do ano">'
               f'<span class="cor" style="background:var({COR[a["reg"]]})"></span>{_pct(a["fr"], 0, False)}</div>') if a["reg"] else '<div class="pt-reg"></div>'
        anos += f'<div class="pt-col"><div class="pt-ano">{ano}</div>{reg}<ol>{cel}</ol></div>'
    acum = ""
    for ac in c["acum"]:
        cel = ""
        for k, (v, aa) in sorted(ac["ret"].items(), key=lambda kv: -kv[1][0]):
            cel += (f'<li class="pt c-{k}" data-k="{k}" title="{nomes[k]}"><div class="pt-n">{CURTO[k]}</div>'
                    f'<div class="pt-lin"><span class="pt-v">{_pct(v, 0)}</span><span class="pt-aa">{_pct(aa)} a.a.</span></div></li>')
        fim_ac = f'{ac["ate"]}*' if ac["parcial"] else str(ac["ate"])
        acum += (f'<div class="pt-col"><div class="pt-ano">{ac["n"]} anos</div>'
                 f'<div class="pt-reg pt-per">{ac["de"]} a {fim_ac}</div><ol>{cel}</ol></div>')
    ult = c["anos"][-1]
    leg_c = "".join(f'<li><span class="pt-amostra c-{k}"></span>{CURTO[k]}</li>' for k in ANO_CLASSES) + \
        '<li><span class="pt-amostra c-ipca"></span>IPCA (inflação do ano)</li><li><span class="pt-amostra c-ipca45"></span>IPCA+4,5% (meta de retorno)</li><li><span class="pt-amostra c-dolar5"></span>Dólar+5% (meta de retorno)</li>'
    leg_r = "".join(f'<li><span class="cor" style="background:var({COR[k]})"></span>{NOME[k]}</li>' for k in REGIMES)
    parcial = (f'<p class="nota">* {ult["ano"]} até {_br(ult["ate"])}; o IPCA do ano soma os {ult["meses_ipca"]} meses já publicados.</p>'
               if ult["parcial"] else "")
    return f"""<div class="pt-legendas"><ul class="pt-leg">{leg_c}</ul><ul class="pt-leg">{leg_r}</ul></div>
<div class="pt-wrap" id="pt-grade"><div class="pt-rolar">{anos}</div><div class="pt-fixo">{acum}</div></div>
{parcial}
<p class="nota">Retorno nominal no ano civil, do último pregão do ano anterior ao último do ano. Abaixo de cada ano, o regime em que ele mais ficou e a fração do ano. Passe o mouse ou toque numa classe para seguir a posição dela nos outros anos. Uma classe só entra a partir do primeiro ano completo da série. As duas últimas colunas somam os últimos 10 e 20 anos da tabela (os retornos anuais compostos, com o ano em curso até a data), com a taxa ao ano embaixo; só entram as classes com a série inteira, por isso o IHFA, o SMAL11 e o IFIX ficam fora dos 20 anos. Poupança: regra oficial do Banco Central, creditada pela taxa do dia 1 de cada mês. IPCA+4,5% é uma meta de retorno, não um ativo: a inflação do ano mais 4,5% ao ano, proporcional aos dias no ano em curso. Dólar+5% segue a mesma lógica, sobre a variação da PTAX no ano.</p>"""


def _depois(c: dict, reg: str) -> str:
    t = c["tab"][reg]
    cab = "".join(f"<th>{nome}</th>" for _, nome in JANELAS)
    lin = ""
    for k, nome in CLASSES:
        if not t[k]:
            continue
        cel = ""
        for du, _ in JANELAS:
            j = t[k]["jan"][du]
            if j["med"] is None:
                cel += "<td>–</td>"
                continue
            sub = "referência" if k == "cdi" else f"{j['vence']} de {j['n']} acima do CDI"
            cel += f'<td><div class="v {"pos" if j["med"] >= 0 else "neg"}">{_pct(j["med"])}</div><div class="pq">{sub}</div></td>'
        lin += f'<tr class="{"ref" if k == "cdi" else ""}"><td>{nome}</td>{cel}</tr>'
    return f'<div class="tabela-wrap"><table class="depois"><thead><tr><th>Classe</th>{cab}</tr></thead><tbody>{lin}</tbody></table></div>'


def _favoravel(r: dict, c: dict) -> str:
    reg_h = r["hoje"]["reg"]
    escala = max(abs(x["real"]) for reg in REGIMES for x in c["tab"][reg].values() if x) or 0.1
    abas = "".join(f'<button type="button" role="tab" data-reg="{k}" aria-selected="{"true" if k == reg_h else "false"}" style="--c:var({COR[k]})">'
                   f'<span class="cor" style="background:var({COR[k]})"></span><span>{NOME[k]}</span>{"<em>hoje</em>" if k == reg_h else ""}</button>' for k in REGIMES)
    paineis = ""
    for reg in REGIMES:
        t = c["tab"][reg]
        linhas = ""
        cdi = t["cdi"]["real"] if t["cdi"] else None
        ref = f'<span class="b-ref" style="left:{50 + cdi / escala * 50:.1f}%"></span>' if cdi is not None else ""
        for k, nome in sorted(((k, n) for k, n in CLASSES if t[k]), key=lambda kn: -t[kn[0]]["real"]):
            x = t[k]
            w = abs(x["real"]) / escala * 50
            pos = f"left:50%;width:{w:.1f}%" if x["real"] >= 0 else f"left:{50 - w:.1f}%;width:{w:.1f}%"
            lado = "pos" if x["real"] >= 0 else "neg"
            vence = "referência" if k == "cdi" else (f"{x['vence']} de {x['n']} acima do CDI" if x["n"] else "–")
            desde = f'<div class="pq">desde {c["inicio"][k].year}</div>' if c["inicio"][k].year > 2005 else ""
            linhas += f"""<div class="b-lin{' ref' if k == 'cdi' else ''}"><div class="b-nome"><div>{nome}</div>{desde}</div>
<div class="b-trilho"><span class="b-zero"></span>{ref}<span class="b-val {lado}" style="{pos}"></span></div><div class="b-v">{_pct(x["real"])}</div><div class="b-cdi">{vence}</div></div>"""
        paineis += f"""<div class="fav-painel" role="tabpanel" data-reg="{reg}"{'' if reg == reg_h else ' hidden'}>
<h3 class="fav-h">Enquanto o regime durou</h3>
<div class="barras"><div class="b-cab"><div></div><div class="b-legenda">Retorno acima da inflação, ao ano</div><div></div><div>Episódios acima do CDI</div></div>{linhas}</div>
<h3 class="fav-h">Depois de entrar no regime</h3>
<p class="nota">Retorno acima da inflação acumulado desde o primeiro dia do regime, mesmo que ele tenha mudado no meio da janela. Mediana dos episódios com a janela completa; abaixo, em quantos a classe ganhou do CDI.</p>
{_depois(c, reg)}
{_conclusao(r, c, reg)}
</div>"""
    return f"""<div class="abas-reg" role="tablist">{abas}</div>
{paineis}
<p class="nota">A linha tracejada marca o CDI do regime. Isto descreve o passado e não é recomendação de alocação; quando a lógica e a amostra divergem, a amostra tem poucos episódios e um deles pode dominar a média.</p>
<details class="fav-tabela"><summary>Tabela com os quatro regimes</summary>{_tabela_classes(r, c)}</details>"""


SENT_EXPL = {"abaixo_mm200": "Mais ações abaixo da média puxa para pessimismo.",
             "max_min_52s": "Mais ações na máxima de um ano do que na mínima puxa para otimismo.",
             "mcclellan_vol": "Volume entrando nas ações que sobem puxa para otimismo.",
             "baixo_risco_3m": "Ações defensivas ganhando do mercado indicam medo e puxam para pessimismo."}


def _sent_html(s: dict | None) -> tuple[str, str]:
    """(painel do termômetro com a conta, seção de histórico)."""
    if not s:
        return "", ""
    a = s["atual"]
    resumo = lambda x: (f"{x['n']} vezes; Ibovespa em média {_pct(x['media'])} nos 60 pregões seguintes, positivo em {_pct(x['positivos'], 0, False)} delas"
                        if x["n"] else "sem ocorrência na amostra")
    lin = ""
    for x, (col, _, _, _) in zip(a["comp"], COMPONENTES):
        contrib = x["contrib"]
        u = (" " + x["unid"]) if x["unid"] else ""
        val = "–" if x["valor"] is None else _n(x["valor"], 1) + u
        med = "–" if x.get("media") is None else _n(x["media"], 1) + u
        w = 0 if contrib is None else min(abs(contrib) / 2, 1) * 50
        lado = "pos" if (contrib or 0) > 0 else "neg"
        lin += f"""<div class="conta-lin"><div class="conta-nome"><div class="nome">{x["nome"]}</div><div class="o-que">{SENT_EXPL[col]}</div></div>
<div class="conta-num"><div class="rot">Hoje</div><div class="v">{val}</div></div>
<div class="conta-num"><div class="rot">Média de 2 anos</div><div class="v">{med}</div></div>
<div class="conta-efeito"><div class="rot">Efeito no índice</div><div class="barra-z"><span class="{lado}" style="width:{w:.0f}%"></span></div><div class="v">{"–" if contrib is None else _n(contrib, 2, True)}</div></div></div>"""
    topo = f"""<div class="painel sent-painel">
<div class="termo-cab"><h3>Sentimento das ações</h3><span class="sub">{_br(a["data"])}</span></div>
<div class="sent-grid">
<div class="sent-gauge"><div class="gauge" id="g-gauge" data-v="{a["valor"]:.1f}"></div>
<div class="gauge-leitura"><div class="v">{_n(a["valor"], 0)}</div><div class="zona">{a["zona"]}</div></div>
<p class="nota">De 0 (pessimismo extremo) a 100 (otimismo extremo). 50 é o comportamento médio dos últimos dois anos.</p></div>
<div class="sent-conta">
<h4>Como o índice chega a {_n(a["valor"], 0)}</h4>
<p class="nota">Cada componente é comparado com a própria média dos últimos dois anos. A distância, em desvios-padrão, é o efeito no índice: positivo puxa para otimismo, negativo para pessimismo.</p>
{lin}
<div class="conta-total">
<div class="passo"><div class="rot">Média dos quatro efeitos</div><div class="v">{_n(a["z"], 2, True)}</div></div><div class="op">→</div>
<div class="passo"><div class="rot">(média + 2) ÷ 4 × 100</div><div class="v">{_n(a["valor"], 0)}</div></div><div class="op">→</div>
<div class="passo"><div class="rot">Zona</div><div class="v">{a["zona"]}</div></div>
</div>
</div>
</div>
</div>"""
    det = f"""<section aria-labelledby="t-sent">
<h2 id="t-sent">Sentimento: histórico e o que veio depois dos extremos</h2>
<article class="painel"><h3>Índice desde {s["inicio"].year} e o Ibovespa</h3>
<div class="legenda"><span><span class="cor" style="background:var(--s7)"></span>Índice de sentimento</span><span><span class="cor" style="background:var(--ink)"></span>Ibovespa (escala log, à direita)</span></div>
<div class="grafico" id="g-sent"></div>
<p><b>Depois de pessimismo extremo</b> (entrada abaixo de 15): {resumo(s["pess"])}.</p>
<p><b>Depois de otimismo extremo</b> (entrada acima de 85): {resumo(s["otim"])}.</p>
<p><b>Referência</b>, qualquer dia: Ibovespa em média {_pct(s["base"]["media"])} em 60 pregões, positivo em {_pct(s["base"]["positivos"], 0, False)} das vezes.</p>
</article>
</section>"""
    return topo, det


def corpo(r: dict, c: dict | None = None, s: dict | None = None, emp: dict | None = None) -> str:
    h, ref = r["hoje"], r["ltn_ref"]
    reg = h["reg"]
    spread = ref["ltn"] - ref["selic"]
    gap = (h["i12"] - h["i36"]) * 100
    ep_atual = r["eps"][-1]
    if h["corte"]:
        vira_j = f"Volta para alta se a LTN passar de {_n(ref['selic'] + PREMIO_LTN + BANDA, 2)}%."
    else:
        vira_j = f"Passa para corte se a LTN cair abaixo de {_n(ref['selic'] + PREMIO_LTN - BANDA, 2)}%."
    s_topo, s_det = _sent_html(s)
    lin_eps = "".join(
        f'<tr><td><span class="cor" style="background:var({COR[e["reg"]]})"></span>{NOME[e["reg"]]}</td>'
        f'<td>{_br(e["ini"])}</td><td>{"em curso" if e["aberto"] else _br(e["fim_efetivo"])}</td><td>{e["corridos"]}</td>'
        f'<td>{_pct(e["ibov_ac"])}</td><td>{_pct(e["cdi_ac"])}</td></tr>' for e in reversed(r["eps"]))
    classes_html = f"""<section aria-labelledby="t-fav">
<h2 id="t-fav">A que cada regime foi favorável</h2>
<p class="intro">Escolha um regime. As barras mostram quanto cada classe rendeu acima da inflação, por ano, somando todos os dias em que o regime vigorou desde 2005; à direita, em quantos episódios encerrados a classe ganhou do CDI. Azul é ganho real; vermelho, perda real.</p>
{_favoravel(r, c)}
</section>""" if c else ""
    anos_html = f"""<section aria-labelledby="t-anos">
<h2 id="t-anos">Ano a ano: a tabela das classes</h2>
<p class="intro">Cada coluna é um ano, com as classes da maior para a menor rentabilidade. Cada classe tem sempre a mesma cor e o nome vai escrito em cada quadro; o IPCA aparece como referência, então tudo que fica acima dele ganhou da inflação naquele ano.</p>
{_ano_a_ano(r, c)}
</section>""" if c else ""
    emp_html = f"""<section aria-labelledby="t-emp">
<h2 id="t-emp">Uma empresa: crédito e contabilidade</h2>
<p class="intro">Só entram empresas com ações negociadas na B3 no último mês. Escolha uma empresa ou um banco. A informação principal é o spread das debêntures contra os pares: acima dos pares, o mercado cobra mais risco do que cobra do grupo comparável; abaixo, menos. Ao lado, a contabilidade: M-Score, accrual e Altman para as {emp["n_emp"]} companhias não financeiras (balanços de 12 meses até {emp["periodo"] and date.fromisoformat(emp["periodo"]).strftime("%m/%Y")}); sinais CAMELS para os {emp["n_banco"]} bancos listados dos segmentos S1 e S2 (IF.data de {emp["data_base"]}); e as {emp["n_fin"]} financeiras com debêntures no Grafo. A lista está em ordem alfabética e não há ranking.</p>
<div class="painel empresa">
<label class="campo-emp"><span>Empresa</span><input id="e-busca" list="e-lista" placeholder="Digite o nome, o código ou o banco" autocomplete="off"><datalist id="e-lista"></datalist></label>
<div id="e-ficha"></div>
</div>
</section>""" if emp else ""
    ciclos_j, ciclos_i = r["ciclos_juros"], r["ciclos_infl"]
    aviso_estudo = aviso.aviso("<b>Estudo pessoal, não é recomendação.</b> A página descreve o passado e não prevê retorno.",
        f"<p>A página descreve o passado com regras fixas e públicas. Ela não diz o que comprar ou vender, não considera objetivo, prazo ou perfil de ninguém e não prevê retorno. A amostra é pequena ({ciclos_j} ciclos de juros e {ciclos_i} de inflação desde 2005), e cada regime junta episódios muito diferentes entre si.</p>")
    return f"""<header class="reg-topo">
<div class="kicker">Macro · linha de estudo</div>
<h1>Regimes de juros e inflação</h1>
<p class="dek">Um modelo quantitativo em camadas, com regras fixas e dados públicos. O regime macro vem de dois sinais (a taxa prefixada de 1 ano contra a Selic e a inflação de 12 meses contra a tendência de 3 anos); o sentimento, de quatro medidas de comportamento das ações; a camada micro cruza a qualidade contábil de uma empresa com o spread das suas debêntures.</p>
{aviso_estudo}
</header>

<section aria-labelledby="t-onde">
<h2 id="t-onde">Onde estamos</h2>
<div class="onde">
<div class="painel">
<div class="termo-cab"><h3>Regime macro</h3><span class="sub">{_br(h['d'])}</span></div>
<div class="onde-reg">
<div class="grafico mapa" id="g-mapa"></div>
<div class="onde-info">
<div class="termo-leitura" style="--c:var({COR[reg]})"><span class="cor grande" style="background:var({COR[reg]})"></span><div><div class="nome">{NOME[reg]}</div><div class="sub">desde {_br(ep_atual['ini'])} · {ep_atual['corridos']} dias</div></div></div>
<dl class="mini-tiles">
<div><dt>Juros: LTN 1 ano − Selic</dt><dd>{_n(spread, 2, True)} p.p.</dd><dd class="sub">{_n(ref['ltn'], 2)}% contra {_n(ref['selic'], 2)}%. {vira_j}</dd></div>
<div><dt>Inflação: IPCA 12 meses − 3 anos</dt><dd>{_n(gap, 2, True)} p.p.</dd><dd class="sub">{_n(h['i12'] * 100, 2)}% contra {_n(h['i36'] * 100, 2)}% ao ano, até {h['mes']:%m/%Y}.</dd></div>
</dl>
<p class="nota">Como ler: o eixo horizontal é o sinal de juros (à esquerda, o mercado espera cortes; à direita, altas); o vertical, o de inflação (acima, a inflação de 12 meses passa da tendência de 3 anos). Pontos coloridos são semanas desde 2005; a linha preta é o último ano, do círculo vazio até hoje. Na faixa cinza o sinal de juros mantém o estado anterior.</p>
</div>
</div>
</div>
{s_topo}
</div>
</section>

<section aria-labelledby="t-diag">
<h2 id="t-diag">Os quatro regimes</h2>
<p class="intro"><strong>O número de cada regime é o retorno do Ibovespa</strong>, acima da inflação e ao ano, nos dias em que o regime vigorou; não é o retorno de uma carteira nem a média das classes de ativos, que aparecem uma a uma mais abaixo. Colunas pelo sinal de juros, linhas pelo de inflação. Cada círculo resume todos os dias em que aquele regime vigorou de {_br(r['primeiro'])} até o último IPCA publicado ({r['ultimo_ipca']:%m/%Y}), somando os vários episódios, não só o último. O quadro ao lado é o episódio de hoje.</p>
{_diagrama(r)}
<p class="nota">Retornos anualizados por 252 dias úteis, sem dividendos no Ibovespa (índice de preço). A tabela de todos os episódios está mais abaixo.</p>
</section>

{classes_html}
{anos_html}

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
<p><b>Regra.</b> Primeiro, tira da LTN 0,11 p.p., o quanto ela costuma pagar acima do swap pré-DI de 1 ano, a taxa de referência do mercado para os próximos 12 meses. Corte quando essa taxa fica 0,3 p.p. ou mais abaixo da Selic meta; alta quando fica 0,3 p.p. ou mais acima; entre as duas, o sinal mantém o estado anterior.</p>
<p><b>Por que a banda.</b> Sem ela, a regra trocaria de estado {r['sem_banda'][0]} vezes desde 2005, {r['sem_banda'][1]} delas por menos de 20 dias, quase sempre com a LTN colada na Selic. Com a banda, são {r['ciclos_juros']} ciclos. A largura de 0,3 p.p., pouco mais que um movimento de um quarto de ponto do Copom, foi calibrada contra episódios publicados (veja a metodologia).</p>
</article>
<article class="painel">
<h3>Inflação: IPCA de 12 meses contra o de 3 anos</h3>
<div class="legenda"><span><span class="cor" style="background:var(--ink)"></span>IPCA 12 meses</span><span><span class="cor" style="background:var(--s7)"></span>IPCA 3 anos, ao ano</span><span><span class="faixa" style="background:var(--s3)"></span>Caindo</span><span><span class="faixa" style="background:var(--s8)"></span>Subindo</span></div>
<div class="grafico" id="g-infl"></div>
<p><b>O que mede.</b> Se a inflação recente está acima ou abaixo da sua própria tendência. O IPCA de 3 anos anualizado é a tendência de médio prazo; o de 12 meses, o ritmo recente.</p>
<p><b>Regra.</b> Inflação subindo quando o IPCA de 12 meses é maior que o de 36 meses anualizado, (índice<sub>t</sub> / índice<sub>t−36</sub>)<sup>1/3</sup> − 1; caindo no caso contrário.</p>
<p><b>Quando muda.</b> Uma vez por mês, no dia {DIA_IPCA} do mês seguinte ao de referência, a data típica da divulgação do IBGE. Este sinal não precisa de banda: são {r['ciclos_infl']} ciclos desde 2005, e só três duraram um ou dois meses.</p>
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
<li><b>Sinal de juros.</b> Taxa de 1 ano da LTN (Tesouro Prefixado) no Tesouro Direto: taxa de recompra da manhã, interpolada pelos dias corridos entre a LTN que vence antes de 360 dias e a que vence depois. Menos 0,11 p.p., a mediana da diferença entre essa taxa e o swap pré-DI de 360 dias de 2005 a 2019, e comparada com a Selic meta vigente no dia. Corte quando LTN − 0,11 ≤ Selic − 0,3 p.p.; alta quando LTN − 0,11 ≥ Selic + 0,3 p.p.; entre os dois limites, mantém o estado. Em dia sem taxa do Tesouro, mantém o estado anterior.</li>
<li><b>Sinal de inflação.</b> IPCA mensal encadeado em número-índice. Subindo quando a variação de 12 meses supera a de 36 meses anualizada. O mês de referência passa a valer no dia {DIA_IPCA} do mês seguinte.</li>
<li><b>Regime.</b> A combinação dos dois estados, em quatro quadros. Não há nota nem peso: o regime é uma classificação.</li>
<li><b>Retorno por regime.</b> O retorno entre dois pregões vai para o regime do pregão anterior, o último conhecido no fechamento. O IPCA de cada mês é distribuído igualmente pelos dias úteis do mês. Anualização por 252 dias úteis sobre a soma dos dias de cada regime. O cálculo para no último mês com IPCA publicado.</li>
<li><b>Classes.</b> CDI (série 12 do Banco Central); IMA-S, IRF-M, IMA-B 5, IMA-B e IMA-B 5+ da ANBIMA; IDA-DI e IDA-IPCA, os índices de debêntures da ANBIMA, desde 2009; IHFA, o índice de fundos multimercados da ANBIMA, desde o fim de 2007, com 3 dias úteis de defasagem; Ibovespa (só preço); SMAL11 (iShares, reinveste dividendos) desde 2008; IDIV desde 2006 e IFIX desde o fim de 2010, da B3, ambos índices de retorno total; dólar pela PTAX de venda; ouro (contrato futuro na Comex, em US$ por onça) e S&amp;P 500 com dividendos, convertidos pela PTAX. Cada classe entra a partir do primeiro dia da sua série.</li>
<li><b>Depois de entrar no regime.</b> Para cada episódio, o retorno acima do IPCA de 63, 126 e 252 dias úteis a partir do primeiro dia do regime, mesmo que ele mude no meio da janela; mostra a mediana dos episódios com a janela inteira e o IPCA publicado, e em quantos a classe ganhou do CDI na mesma janela.</li>
<li><b>Calibração.</b> O desconto de 0,11 p.p., a banda de 0,3 p.p. e o IPCA valendo no dia 10 foram escolhidos para reproduzir uma lista publicada de episódios de inflação subindo com juros em corte, de 2008 a 2020, feita com o swap de 360 dias: os dias nesse regime aqui e na lista coincidem em 74%, e a virada para juros em corte de maio de 2025 cai aqui em 08/05, um dia depois da lista. Foram testadas médias móveis do spread e outras regras de inflação, que não melhoraram o ajuste. Os episódios duram {r['dur_media']} dias na média.</li>
<li><b>Ano a ano.</b> Retorno nominal de cada classe no ano civil, do último pregão do ano anterior ao último do ano; o IPCA do ano como referência; o regime do ano é o que vigorou em mais pregões. Os índices são os que o mercado costuma usar nesse tipo de tabela; as demais classes da página (IMA-S, IMA-B 5 e 5+ e IDA) ficam só nas tabelas por regime. Duas colunas finais acumulam os últimos 10 e 20 anos.</li>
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
<li><b>Universo.</b> Só empresas com ações negociadas na B3: o CNPJ é ligado ao código de negociação pelo formulário cadastral da CVM (FCA), e a ação precisa ter negócio no COTAHIST nos últimos 21 pregões. Emissores de debêntures sem ações em bolsa, como subsidiárias e companhias fechadas, ficam de fora.</li>
<li><b>Contabilidade.</b> M-Score de Beneish (alerta acima de {_n(emp["limiar"] if emp else -1.78, 2)}), accrual ratio e Z-Score de Altman, do painel <a href="/qualidade/">Qualidade dos Lucros</a>.</li>
<li><b>Bancos.</b> Sinais inspirados no CAMELS do painel de bancos (IF.data do Banco Central), para os conglomerados prudenciais dos segmentos S1 e S2: Basileia, capital principal, ativos problemáticos, inadimplência, cobertura, custo do risco, ROE, resultado não recorrente, liquidez e crédito sobre depósitos, no período contra o mesmo período do ano anterior, com o alerta e os sinais do painel. Bancos não emitem debêntures (captam por letra financeira e CDB), por isso não têm leitura de spread. Entram só os bancos com ações na B3; bancos públicos sem ações, cooperativas e bancos fechados ficam de fora. As financeiras com debêntures no Grafo que não são bancos aparecem só com o spread.</li>
<li><b>Crédito.</b> Debêntures da própria empresa (mesma raiz de CNPJ) no Grafo de Crédito: spread sobre a curva, spread justo pelos pares de setor, prazo e indexador, desvio em pontos-base e em desvios-padrão, e variação do spread em 21 pregões. Leitura: desvio de até 1 desvio-padrão é "em linha com os pares"; variação acima de 15 pontos em 21 pregões é abertura, acima de 40 é abertura forte.</li>
</ol>
<h3>Limites</h3>
<ul>
<li>A amostra macro começa em 2005 porque o histórico de taxas do Tesouro Direto começa em 31/12/2004; o índice de sentimento começa dois anos depois do primeiro dado de 2003, por causa da janela do z-score. Os quadros reúnem poucos episódios cada, e um episódio longo pesa mais que vários curtos.</li>
<li>O swap pré-DI de 360 dias deixou de ser publicado pelo Banco Central em setembro de 2019. De 2005 a 2019, com o desconto de 0,11 p.p. e a mesma banda, o sinal de juros pela LTN concordou com o sinal pelo swap em 99% dos dias. A taxa de recompra do Tesouro Direto inclui a margem do Tesouro; o desconto tira essa diferença.</li>
<li>O COTAHIST não ajusta proventos. Saltos de mais de 10 vezes num pregão (grupamentos da época da cotação por lote de mil) são ajustados pela razão exata; entre 1,8 e 10 vezes, só quando ficam a menos de 5% de 2, 3, 4, 5, 6, 8 ou 10. Dividendos não são ajustados.</li>
<li>O índice de sentimento usa quatro dos seis componentes da especificação: fluxo estrangeiro e aluguel de ações ainda não entram.</li>
<li>O Ibovespa é índice de preço e não inclui dividendos. Os regimes descrevem o ambiente, não o explicam: crises externas, eleições e choques de commodities aparecem dentro dos quadros sem distinção.</li>
</ul>
<h3>Fontes</h3>
<ul>
<li>Selic meta (série 432), IPCA (433), CDI (12) e PTAX (1): Sistema Gerenciador de Séries do Banco Central.</li>
<li>LTN: Preços e taxas dos títulos públicos do Tesouro Direto, Tesouro Transparente.</li>
<li>IMA-S, IRF-M, IMA-B 5, IMA-B e IMA-B 5+: série histórica do IMA, ANBIMA. IHFA, IDA-DI e IDA-IPCA: histórico dos índices no ANBIMA Data. IDIV e IFIX: estatísticas históricas dos índices, B3.</li>
<li>Cotações das ações: arquivo de cotações históricas da B3 (COTAHIST).</li>
<li>Ibovespa, SMAL11, ouro (GC=F) e S&amp;P 500 com dividendos (^SP500TR): Yahoo Finance, o Ibovespa conferido contra a série 7 do Banco Central de 2002 a 2019 (diferença mediana zero).</li>
<li>Empresas: painel de qualidade dos lucros (CVM) e Grafo de Crédito (ANBIMA, SND, CVM); ações listadas pelo formulário cadastral da CVM (FCA, valores mobiliários) e pelo COTAHIST.</li>
</ul>
<p>A ideia de cruzar o ciclo de juros com o de inflação e de medir o sentimento pelo comportamento das ações aparece em relatórios de estratégia de mercado; as regras, os dados e os números desta página são próprios. Atualizada todo dia útil às 20h. <a href="https://github.com/alissondpoliveira/grafo-credito/blob/main/site/regimes.py">Código</a></p>
</section>"""


# CSS e JS da tabela por ano, compartilhados com a calculadora (site/calculadora.py, 07/12/2026)
CSS_ANOS = """
.pt-legendas{display:flex;flex-direction:column;gap:8px;margin:0 0 14px}
.pt-leg{list-style:none;padding:0;margin:0;display:flex;flex-wrap:wrap;gap:6px 16px;font-size:.86rem;color:var(--ink-2)}
.pt-leg li{display:flex;align-items:center;gap:7px}
.pt-amostra{width:16px;height:16px;border-radius:4px;background:var(--cc)}
.pt-wrap{display:flex;align-items:flex-start;background:color-mix(in srgb,var(--ink) 6%,var(--surface));border:1px solid var(--line-2);border-radius:14px;padding:14px 12px 8px}
.pt-rolar{flex:1 1 0;min-width:0;display:flex;gap:6px;overflow-x:auto;padding-bottom:10px}
.pt-fixo{flex:none;display:flex;gap:6px;margin-left:10px;padding:0 0 10px 12px;border-left:2px solid var(--line-2)}
.pt-col{flex:0 0 98px}
.pt-fixo .pt-col{flex-basis:140px}
.pt-ano{font-weight:800;text-align:center;font-size:1.05rem;line-height:1.3;font-variant-numeric:tabular-nums}
.pt-reg{box-sizing:border-box;height:24px;display:flex;align-items:center;justify-content:center;gap:5px;font-size:.74rem;font-weight:600;color:var(--ink-2);border-top:3px solid var(--c,var(--line-2));margin:3px 0 6px}
.pt-col ol{list-style:none;margin:0;padding:0;display:grid;gap:4px}
.pt{box-sizing:border-box;min-height:50px;border-radius:7px;padding:7px 9px;line-height:1.25;cursor:pointer;background:var(--cc);color:#fff;transition:opacity .15s}
.pt-n{display:block;font-size:.8rem;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pt-v{font-size:.95rem;font-weight:800;font-variant-numeric:tabular-nums}
.pt-lin{display:flex;justify-content:space-between;align-items:baseline;gap:6px}
.pt-aa{font-size:.7rem;font-weight:600;opacity:.92;font-variant-numeric:tabular-nums;white-space:nowrap}
.c-cdi{--cc:#546E7A}.c-poup{--cc:#00796B}.c-irfm{--cc:#3F51B5}.c-imab{--cc:#1565C0}.c-ihfa{--cc:#7B1FA2}.c-ibov{--cc:#2E7D32}
.c-smal{--cc:#9CCC65}.c-idiv{--cc:#FFA726}.c-ifix{--cc:#C2185B}.c-dolar{--cc:#D84315}.c-ouro{--cc:#FBC02D}.c-sp500{--cc:#00838F}
.c-smal,.c-idiv,.c-ouro{color:#1b1b1b}
.pt.c-ipca,.pt-amostra.c-ipca,.pt.c-ipca45,.pt-amostra.c-ipca45{background:var(--surface);color:var(--ink);outline:2px dashed var(--ink);outline-offset:-2px}
.pt.c-dolar5,.pt-amostra.c-dolar5{background:var(--surface);color:var(--ink);outline:3px dashed #D84315;outline-offset:-3px}
.pt-wrap.foco .pt{opacity:.2}.pt-wrap.foco .pt.on{opacity:1;box-shadow:0 0 0 3px var(--ink)}
"""

JS_ANOS = r"""
function anos() {
  const g = document.getElementById('pt-grade'); if (!g) return;
  const rol = g.querySelector('.pt-rolar'); rol.scrollLeft = rol.scrollWidth;  // abre nos anos recentes quando a grade não cabe
  const foco = ev => { const t = ev.target.closest('.pt'); if (!t) return; g.classList.add('foco');
    g.querySelectorAll('.pt').forEach(e => e.classList.toggle('on', e.dataset.k === t.dataset.k)); };
  g.addEventListener('mouseover', foco); g.addEventListener('click', foco);
  g.addEventListener('mouseleave', () => g.classList.remove('foco'));
}
"""

CSS = """
.reg{max-width:1200px}
.reg nav{flex-wrap:wrap;gap:6px 16px}.reg nav .nav-dir a{margin:0 1.1rem 0 0;color:var(--ink-2);font-weight:400}.reg nav .nav-dir a:last-child{margin-right:0}
:root{--s1:#257de0;--s2:#f47230;--s5:#ee7fac;--s6:#008a17;--s3:#00b894;--s4:#f2a600;--s7:#6a4ce2;--s8:#ec4647;--sombra:0 1px 2px rgba(16,16,15,.04),0 4px 16px rgba(16,16,15,.05)}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])){--s1:#338ced;--s2:#e76624;--s5:#e24d8b;--s6:#0aac23;--s3:#00a888;--s4:#d28e05;--s7:#9887ef;--s8:#eb6263;--sombra:0 1px 2px rgba(0,0,0,.3)}}
:root[data-theme="dark"]{--s1:#338ced;--s2:#e76624;--s5:#e24d8b;--s6:#0aac23;--s3:#00a888;--s4:#d28e05;--s7:#9887ef;--s8:#eb6263;--sombra:0 1px 2px rgba(0,0,0,.3)}
.reg section,.reg details{margin:0 0 32px}
.reg-topo{margin-bottom:22px}.reg-topo h1{margin-bottom:.4rem}
.painel{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:20px;box-shadow:var(--sombra)}
.reg h2{font-size:1.3rem;margin:0 0 .8rem}
.painel h2,.painel h3{font-family:Inter,system-ui,sans-serif;letter-spacing:0}
.painel h3{font-size:1rem;font-weight:600;margin:0 0 .7rem}
.painel p{font-size:.9rem;color:var(--ink-2);margin:.55rem 0 0}.painel p b{color:var(--ink)}
.intro{font-size:.92rem;color:var(--ink-2);margin:0 0 14px;max-width:860px}
.nota{font-size:.8rem;color:var(--ink-3);margin:.7rem 0 0}.painel p.nota{font-size:.8rem;color:var(--ink-3)}
.cor{width:10px;height:10px;border-radius:50%;flex:none;display:inline-block;margin-right:8px;vertical-align:middle}
.cor.grande{width:16px;height:16px;margin:3px 0 0}
.faixa{width:14px;height:10px;border-radius:3px;display:inline-block;opacity:.35}
.onde{display:grid;gap:16px}
.termo{display:flex;flex-direction:column}
.termo-cab{display:flex;justify-content:space-between;align-items:baseline}.termo-cab .sub{font-size:.78rem;color:var(--ink-3)}
.grafico.mapa{height:440px}
.termo-leitura{display:flex;gap:10px;align-items:flex-start;margin-top:10px;padding:10px 12px;border-radius:12px;background:color-mix(in srgb,var(--c) 12%,transparent)}
.termo-leitura .nome{font-size:1.1rem;font-weight:600}.termo-leitura .sub{font-size:.8rem;color:var(--ink-3)}
.mini-tiles{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:10px 0 0}
.mini-tiles div{background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin:0}
.mini-tiles dt{font-size:.72rem;color:var(--ink-3)}.mini-tiles dd{margin:0;font-size:1.2rem;font-weight:600;font-variant-numeric:tabular-nums}
.mini-tiles dd.sub{font-size:.74rem;font-weight:400;color:var(--ink-3);margin-top:2px}
.gauge{height:200px;margin-top:6px}.gauge svg{width:100%;height:100%;display:block}
.gauge-leitura{text-align:center;margin-top:-6px}.gauge-leitura .v{font-size:2.2rem;font-weight:600;font-variant-numeric:tabular-nums;line-height:1.1}
.gauge-leitura .zona{font-size:1rem;font-weight:600;color:var(--ink-2)}
.diagrama{display:grid;grid-template-columns:auto minmax(0,1fr) minmax(0,1fr);gap:14px 18px;align-items:center}
.eixo-col{text-align:center;font-size:.74rem;font-weight:600;letter-spacing:.05em;text-transform:uppercase;color:var(--ink-3)}
.eixo-lin{writing-mode:vertical-rl;transform:rotate(180deg);text-align:center;font-size:.74rem;font-weight:600;letter-spacing:.05em;text-transform:uppercase;color:var(--ink-3)}
.so{color:var(--ink-3);font-weight:500}
.circ{position:relative;aspect-ratio:1;max-width:260px;width:100%;margin:0 auto;border-radius:50%;border:2px solid var(--c);background:color-mix(in srgb,var(--c) 10%,var(--surface));display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:14px}
.circ.atual{box-shadow:0 0 0 5px color-mix(in srgb,var(--c) 30%,transparent);background:color-mix(in srgb,var(--c) 22%,var(--surface))}
.circ .nome{font-size:.88rem;font-weight:600;line-height:1.25;max-width:85%}.circ .linha b{font-weight:600}
.circ .grande{font-size:1.6rem;font-weight:600;font-variant-numeric:tabular-nums;margin-top:6px}
.circ .rot{font-size:.7rem;color:var(--ink-3)}.circ .rot-ibov{font-size:.7rem;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--ink-2);margin-top:6px}.circ .rot-ibov+.grande{margin-top:0}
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
.tabela-wrap th:first-child,.tabela-wrap td:first-child{position:sticky;left:0;z-index:1;background:var(--surface);box-shadow:1px 0 0 var(--line)}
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
.onde-reg{display:grid;grid-template-columns:minmax(0,1.75fr) minmax(0,1fr);gap:22px;align-items:start;margin-top:4px}
.onde-info .termo-leitura{margin-top:0}
.grafico .quad-g{font-size:12px;font-weight:700;font-family:Inter,system-ui,sans-serif}.grafico .quad-g.pq{font-size:9.5px}
.grafico .hoje-mapa{font-size:13px;font-weight:700;font-family:Inter,system-ui,sans-serif}
.grafico .rot-mapa{font-size:11px;font-family:Inter,system-ui,sans-serif}
.sent-grid{display:grid;grid-template-columns:minmax(0,.8fr) minmax(0,1.8fr);gap:28px;align-items:start}
.sent-conta h4,.ep-atual h4,.bloco h4{font-family:Inter,system-ui,sans-serif;font-size:.95rem;font-weight:600;margin:0 0 .3rem}
.sent-conta>.nota{margin:0 0 8px}
.conta-lin{display:grid;grid-template-columns:minmax(0,1.7fr) 72px 96px minmax(0,1.2fr);gap:6px 14px;align-items:center;padding:10px 0;border-bottom:1px solid var(--line)}
.conta-nome .nome{font-size:.88rem;font-weight:600}.conta-nome .o-que{font-size:.76rem;color:var(--ink-3)}
.conta-num .rot,.conta-efeito .rot,.passo .rot{font-size:.68rem;color:var(--ink-3)}
.conta-num .v{font-size:.95rem;font-variant-numeric:tabular-nums}
.conta-efeito .v{font-size:.95rem;font-weight:600;font-variant-numeric:tabular-nums}
.conta-efeito .barra-z{width:100%;height:16px;margin:2px 0}
.conta-efeito .barra-z::before{top:0;bottom:0}.conta-efeito .barra-z span{top:3px}
.conta-total{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin-top:12px;padding:10px 12px;background:var(--surface-2);border-radius:12px}
.passo .v{font-size:1.15rem;font-weight:600;font-variant-numeric:tabular-nums}.op{color:var(--ink-3);font-size:1.1rem}
.diag-wrap{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:22px;align-items:start}
.diagrama .circ{max-width:230px}
.ep-atual{border-top:4px solid var(--c)}
.ep-atual .kicker{margin-bottom:2px}.ep-atual h3{margin:0}.ep-atual .sub{font-size:.8rem;color:var(--ink-3)}
.ep-atual h4{margin-top:14px}
.ep-nums{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:12px 0 0}
.ep-nums div{background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:8px 10px;margin:0}
.ep-nums dt{font-size:.72rem;color:var(--ink-3)}.ep-nums dd{margin:0;font-size:1.2rem;font-weight:600;font-variant-numeric:tabular-nums}
.destinos{list-style:none;padding:0;margin:6px 0 0}
.destinos li{display:flex;align-items:center;gap:8px;padding:6px 0;border-bottom:1px solid var(--line);font-size:.86rem}
.destinos li:last-child{border-bottom:0}.destinos .destino{flex:1}.destinos .v{font-weight:600;font-variant-numeric:tabular-nums}
.abas-reg{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px}
.abas-reg button{font:inherit;font-size:.84rem;display:inline-flex;align-items:center;gap:2px;cursor:pointer;border:1px solid var(--line-2);background:var(--surface);color:var(--ink-2);border-radius:999px;padding:6px 12px;min-height:36px}
.abas-reg button[aria-selected="true"]{border-color:var(--c);background:color-mix(in srgb,var(--c) 16%,var(--surface));color:var(--ink);font-weight:600}
.abas-reg em{font-style:normal;font-size:.68rem;font-weight:600;background:var(--ink);color:var(--surface);border-radius:999px;padding:1px 7px;margin-left:6px}
.barras{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 18px;box-shadow:var(--sombra)}
.b-cab,.b-lin{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,2.2fr) 64px minmax(0,1fr);gap:4px 14px;align-items:center}
.b-cab{font-size:.68rem;letter-spacing:.03em;text-transform:uppercase;color:var(--ink-3);font-weight:600;padding-bottom:6px;border-bottom:1px solid var(--line-2)}
.b-cab .b-legenda{text-align:center}
.b-lin{padding:8px 0;border-bottom:1px solid var(--line)}.b-lin:last-child{border-bottom:0}
.b-nome{font-size:.88rem}.b-nome .pq{font-size:.7rem;color:var(--ink-3)}
.b-lin.ref .b-nome{color:var(--ink-3)}
.b-trilho{position:relative;height:22px}
.b-zero{position:absolute;left:50%;top:0;bottom:0;width:1px;background:var(--line-2)}
.b-ref{position:absolute;top:-4px;bottom:-4px;border-left:1.5px dashed var(--ink-3)}
.b-val{position:absolute;top:4px;height:14px;border-radius:3px}
.b-val.pos{background:var(--div-neg-2)}.b-val.neg{background:var(--div-pos-2)}
.b-lin.ref .b-val{opacity:.45}
.b-v{text-align:right;font-weight:600;font-variant-numeric:tabular-nums;font-size:.9rem}
.b-cdi{font-size:.78rem;color:var(--ink-2)}
.fav-h{font-family:Inter,system-ui,sans-serif;font-size:1rem;font-weight:600;margin:18px 0 8px}
table.depois td{vertical-align:top}table.depois .v{font-weight:600;font-variant-numeric:tabular-nums}
table.depois .v.pos{color:var(--div-neg-2)}table.depois .v.neg{color:var(--div-pos-2)}table.depois tr.ref td{color:var(--ink-3)}table.depois .pq{font-size:.7rem;color:var(--ink-3)}
__ANOS_CSS__
.fav-tabela{margin-top:12px}.fav-tabela summary{cursor:pointer;font-size:.88rem;color:var(--ink-2)}
.fav-tabela .tabela-wrap{margin-top:10px}
.conc-dl{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 0}
.ficha-grade{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:16px;align-items:start}.ficha-grade.um{grid-template-columns:1fr}
.bloco{border:1px solid var(--line);border-radius:14px;padding:14px 16px;background:var(--bg)}
.bloco>p{font-size:.86rem;color:var(--ink-2);margin:.6rem 0 0}
.veredito{border-left:4px solid var(--line-2);border-radius:10px;background:var(--surface);padding:10px 12px;margin:8px 0 10px}
.veredito .v{font-size:1.2rem;font-weight:700}
.veredito p{font-size:.86rem;color:var(--ink-2);margin:.3rem 0 0}.veredito p.nota{font-size:.76rem;color:var(--ink-3)}
.veredito.acima{border-left-color:var(--div-pos-2)}.veredito.acima .v{color:var(--div-pos-2)}
.veredito.abaixo{border-left-color:var(--div-neg-2)}.veredito.abaixo .v{color:var(--div-neg-2)}
.veredito.linha{border-left-color:var(--ink-3)}
.debs td{vertical-align:middle}.debs .cod{font-weight:600}.debs .pq{font-size:.68rem;color:var(--ink-3)}
.trilho-cel{min-width:90px;width:22%}.debs td,.debs th{padding-left:5px;padding-right:5px}
.sp-trilho{position:relative;height:16px;background:linear-gradient(var(--line),var(--line)) 0 50%/100% 1px no-repeat}
.sp-seg{position:absolute;top:7px;height:3px;border-radius:2px}
.sp-seg.acima{background:var(--div-pos-2)}.sp-seg.abaixo{background:var(--div-neg-2)}
.sp-pt{position:absolute;top:3px;width:10px;height:10px;border-radius:50%;background:var(--ink);transform:translateX(-50%)}
.sp-par{position:absolute;top:3px;width:9px;height:9px;border:2px solid var(--ink-2);background:var(--surface);transform:translateX(-50%) rotate(45deg)}
.legenda-sp{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.legenda-sp .mini{position:static;transform:none;display:inline-block}.legenda-sp .sp-par.mini{transform:rotate(45deg)}
.selo-sp{display:inline-block;font-size:.72rem;font-weight:600;border-radius:999px;padding:2px 8px;white-space:nowrap}
.selo-sp.acima{background:color-mix(in srgb,var(--div-pos-2) 18%,transparent);color:var(--div-pos-2)}
.selo-sp.abaixo{background:color-mix(in srgb,var(--div-neg-2) 18%,transparent);color:var(--div-neg-2)}
.selo-sp.linha{background:var(--surface-2);color:var(--ink-2)}
.camels{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(150px,100%),1fr));gap:8px;margin-top:8px}
.cm{position:relative;background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:8px 10px}
.cm .letra{position:absolute;top:8px;right:10px;font-size:.66rem;font-weight:700;color:var(--ink-3)}
.cm .rot{font-size:.72rem;color:var(--ink-3);padding-right:14px}.cm .v{font-size:1.05rem;font-weight:600;font-variant-numeric:tabular-nums}
.cm .sub{font-size:.7rem;color:var(--ink-3)}
.cm .v.ok{color:var(--div-neg-2)}.cm .v.alerta{color:var(--div-pos-2)}
@media (max-width:900px){.onde-reg,.sent-grid,.diag-wrap,.ficha-grade{grid-template-columns:1fr}}

@media (max-width:700px){
 .diagrama{grid-template-columns:auto minmax(0,1fr) minmax(0,1fr);gap:10px 8px}
 .circ{padding:10px}.circ .nome{font-size:.72rem}.circ .grande{font-size:1.25rem;margin-top:2px}.circ .rot{font-size:.58rem}.circ .rot-ibov{font-size:.58rem;margin-top:2px}.circ .linha{font-size:.6rem}
 .aqui{font-size:.6rem;padding:2px 8px}.mini-tiles{grid-template-columns:1fr}.grafico.mapa{height:340px}
 .circ .linha{display:none}.trilho-cel,.debs th:nth-child(4),.debs td:nth-child(6),.debs th:nth-child(6){display:none}.selo-sp,.debs td,.debs th{white-space:normal}table.depois td,table.depois th{white-space:normal;padding:6px 4px}table.depois{font-size:.76rem}.selo-sp{border-radius:6px}.debs td,.debs th{padding-left:4px;padding-right:4px}
 .conta-lin{grid-template-columns:1fr 1fr}.conta-nome,.conta-efeito{grid-column:1 / -1}
 .b-lin,.b-cab{grid-template-columns:minmax(0,1fr) 62px;row-gap:2px}.b-trilho{grid-column:1 / -1;grid-row:2}.b-cdi,.b-cab>div:last-child,.b-cab>div:first-child{display:none}
 .b-cab .b-legenda{grid-column:1 / -1}
}
"""
CSS = CSS.replace("__ANOS_CSS__", CSS_ANOS.strip("\n"))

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
  const W = box.clientWidth, H = box.clientHeight, m = {l: 46, r: 14, t: 14, b: 42};
  const pts = DADOS.d.map((d, i) => ({d, x: DADOS.ltn[i] == null ? null : DADOS.ltn[i] - DADOS.selic[i], y: DADOS.i12[i] - DADOS.i36[i], r: DADOS.reg[i]})).filter(p => p.x != null);
  const lim = (a, q) => { const s = a.map(Math.abs).sort((u, v) => u - v); return Math.max(1.5, s[Math.floor(s.length * q)]) * 1.1; };
  const lx = lim(pts.map(p => p.x), 0.97), ly = lim(pts.map(p => p.y), 0.97);
  const x = v => m.l + (W - m.l - m.r) * (Math.max(-lx, Math.min(lx, v)) + lx) / (2 * lx);
  const y = v => m.t + (H - m.t - m.b) * (1 - (Math.max(-ly, Math.min(ly, v)) + ly) / (2 * ly));
  const svg = el('svg', {width: W, height: H, role: 'img'});
  const cw = (W - m.l - m.r) / 2, ch = (H - m.t - m.b) / 2, pequeno = W < 560;
  [['R3', m.l, m.t], ['R4', m.l + cw, m.t], ['R1', m.l, m.t + ch], ['R2', m.l + cw, m.t + ch]].forEach(([k, x0, y0]) => {
    svg.appendChild(el('rect', {x: x0, y: y0, width: cw, height: ch, fill: css(CORES[k]), opacity: 0.14}));
    const esq = k === 'R3' || k === 'R1', cima = k === 'R3' || k === 'R4';
    const t1 = texto('text', {x: esq ? x0 + 10 : x0 + cw - 10, y: cima ? y0 + 20 : y0 + ch - 24, 'text-anchor': esq ? 'start' : 'end', class: 'quad-g' + (pequeno ? ' pq' : ''), fill: css(CORES[k])}, k === 'R3' || k === 'R4' ? TXT.subindo : TXT.caindo);
    const t2 = texto('text', {x: esq ? x0 + 10 : x0 + cw - 10, y: cima ? y0 + (pequeno ? 32 : 36) : y0 + ch - 8, 'text-anchor': esq ? 'start' : 'end', class: 'quad-g' + (pequeno ? ' pq' : ''), fill: css(CORES[k])}, esq ? TXT.corte : TXT.alta);
    svg.append(t1, t2);
  });
  svg.appendChild(el('rect', {x: x(-0.5), y: m.t, width: x(0.5) - x(-0.5), height: H - m.t - m.b, fill: css('--ink-3'), opacity: 0.12}));
  const g = el('g', {class: 'eixo'});
  g.appendChild(el('line', {x1: x(0), x2: x(0), y1: m.t, y2: H - m.b, stroke: css('--ink-3'), 'stroke-width': 1.2}));
  g.appendChild(el('line', {x1: m.l, x2: W - m.r, y1: y(0), y2: y(0), stroke: css('--ink-3'), 'stroke-width': 1.2}));
  for (let v = -Math.floor(lx); v <= Math.floor(lx); v++) g.appendChild(texto('text', {x: x(v), y: H - m.b + 16, 'text-anchor': 'middle'}, fmt(v, 0, true)));
  for (let v = -Math.floor(ly); v <= Math.floor(ly); v++) g.appendChild(texto('text', {x: m.l - 8, y: y(v) + 4, 'text-anchor': 'end'}, fmt(v, 0, true)));
  g.appendChild(texto('text', {x: (m.l + W - m.r) / 2, y: H - 6, 'text-anchor': 'middle'}, TXT.eixoX));
  g.appendChild(texto('text', {x: 12, y: (m.t + H - m.b) / 2, 'text-anchor': 'middle', transform: `rotate(-90 12 ${(m.t + H - m.b) / 2})`}, TXT.eixoY));
  svg.appendChild(g);
  const hist = pts.slice(0, -52);
  hist.forEach((p, i) => { if (i % 2 === 0) svg.appendChild(el('circle', {cx: x(p.x), cy: y(p.y), r: pequeno ? 2 : 2.6, fill: css(CORES[p.r]), opacity: 0.45})); });
  const rast = pts.slice(-52);
  let d = ''; rast.forEach((p, i) => d += (i ? 'L' : 'M') + x(p.x).toFixed(1) + ',' + y(p.y).toFixed(1));
  svg.appendChild(el('path', {d, fill: 'none', stroke: css('--ink'), 'stroke-width': 2.2, 'stroke-linejoin': 'round', opacity: 0.85}));
  rast.forEach(p => svg.appendChild(el('circle', {cx: x(p.x), cy: y(p.y), r: 3, fill: css('--ink')})));
  const p0 = rast[0];
  svg.appendChild(el('circle', {cx: x(p0.x), cy: y(p0.y), r: 5, fill: css('--surface'), stroke: css('--ink'), 'stroke-width': 2}));
  svg.appendChild(texto('text', {x: x(p0.x), y: y(p0.y) - 10, 'text-anchor': 'middle', class: 'rot-mapa', fill: css('--ink-2')}, dataTxt(p0.d)));
  const h = pts[pts.length - 1];
  svg.appendChild(el('circle', {cx: x(h.x), cy: y(h.y), r: 17, fill: css(CORES[h.r]), opacity: 0.25}));
  svg.appendChild(el('circle', {cx: x(h.x), cy: y(h.y), r: 9, fill: css(CORES[h.r]), stroke: css('--surface'), 'stroke-width': 3}));
  const tx = x(h.x) > W - 120 ? x(h.x) - 22 : x(h.x) + 22;
  svg.appendChild(texto('text', {x: tx, y: y(h.y) - 14, 'text-anchor': x(h.x) > W - 120 ? 'end' : 'start', class: 'hoje-mapa', fill: css('--ink')}, TXT.hoje));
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
  const cx = W / 2, cy = H - 14, R = Math.min(W / 2 - 34, H - 30), r0 = R * 0.66;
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
  credTit: 'Crédito: spread contra os pares', contTit: 'Contabilidade', camTit: 'CAMELS: o período atual contra o mesmo período um ano antes',
  acima: 'Acima dos pares', linha: 'Em linha com os pares', abaixo: 'Abaixo dos pares',
  spAcima: 'Na mediana das debêntures, a empresa paga mais que os pares de setor, prazo e indexador: o mercado cobra um prêmio por um risco que o grupo comparável não tem.',
  spLinha: 'Na mediana das debêntures, a empresa paga o mesmo que os pares de setor, prazo e indexador: o mercado vê o risco como o do grupo.',
  spAbaixo: 'Na mediana das debêntures, a empresa paga menos que os pares de setor, prazo e indexador: o mercado vê este crédito como mais seguro que o do grupo.',
  regra: 'Acima ou abaixo quando a diferença passa de 1 desvio-padrão dos pares.',
  abreForte: 'O spread abriu mais de 40 pontos em 21 pregões, movimento que costuma acompanhar notícia ou estresse.',
  abre: 'O spread abriu entre 15 e 40 pontos em 21 pregões.',
  fecha: 'O spread fechou mais de 15 pontos em 21 pregões.',
  estavel: 'O spread ficou estável em 21 pregões (menos de 15 pontos).',
  semHist: 'Sem histórico de 21 pregões para medir a variação.',
  semPreco: 'As debêntures desta empresa não têm spread calculado no Grafo de Crédito hoje.',
  semDeb: 'Bancos não emitem debêntures: captam por letra financeira e CDB, que não estão no Grafo de Crédito. Sem leitura de spread.',
  semCont: 'Sem indicador contábil nesta página: o M-Score não se aplica a financeiras, e esta empresa não está no IF.data do Banco Central.',
  contAlerta: 'A contabilidade acende alerta.', contOk: 'A contabilidade não acende alerta.',
  ambosOk: 'Os dois lados contam a mesma história: balanço sem alerta e crédito sem prêmio fora do normal.',
  soCont: 'O alerta está só na contabilidade: o mercado de crédito não cobra prêmio extra. Ou o sinal contábil é ruído (aquisição, mudança de critério), ou o crédito ainda não precificou.',
  soCred: 'O alerta está só no crédito: o balanço não mostra problema, mas o mercado cobra prêmio ou abriu o spread. Vale procurar o que o balanço ainda não mostra (liquidez, evento, governança, notícia).',
  ambos: 'Os dois lados acendem alerta ao mesmo tempo, a combinação que mais pede atenção no estudo.',
  junto: 'Juntos.',
  mscore: 'M-Score', accrual: 'Accrual ratio', altman: 'Z-Score de Altman',
  codigo: 'Código', vence: 'vence em', spread: 'Spread', pares: 'Pares', dpSigla: 'desvios', leitura: 'Leitura', d21: '21 pregões', bps: 'bps',
  acimaLim: 'acima do limiar de Beneish, padrão associado a lucro manipulado', abaixoLim: 'abaixo do limiar de Beneish',
  zonaTxt: 'Zona de Altman:', qualTxt: 'Qualidade dos lucros:', alertaPainel: 'Alerta do painel:',
  hoje: 'Período atual', antes: 'Um ano antes', medPares: 'Mediana do tipo:', sinais: 'Sinais acesos', nenhum: 'Nenhum sinal aceso.',
  motivo: 'Sem avaliação completa no painel de bancos:', segmento: 'Segmento'};
const SINAL = {ipr: 'Provisão caiu sem queda do risco', ico: 'Cobertura das perdas caiu', iap: 'Ativos problemáticos subindo',
  icc: 'Carteira crescendo rápido', vrn: 'Lucro mais dependente de resultado não recorrente', ica: 'Capital caindo perto do mínimo',
  bpm: 'Basileia perto do mínimo', bas: 'Capital abaixo do mínimo'};
// [campo, rótulo, letra do CAMELS, maior é melhor, formato]
const CAMELS = [['basileia', 'Índice de Basileia', 'C', 1, 'p'], ['capital_principal', 'Capital principal', 'C', 1, 'p'],
  ['problematicos', 'Ativos problemáticos / carteira', 'A', -1, 'p'], ['inadimplencia', 'Inadimplência / carteira', 'A', -1, 'p'],
  ['cobertura', 'Cobertura das perdas', 'A', 1, 'x'], ['custo_risco', 'Custo do risco', 'A', -1, 'p'],
  ['roe', 'ROE', 'E', 1, 'p'], ['nao_recorrente', 'Não recorrente / receita', 'E', -1, 'p'],
  ['liquidez', 'Liquidez', 'L', 1, 'p'], ['credito_depositos', 'Crédito / depósitos', 'L', -1, 'x']];

const novo = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
const mediana = xs => { const s = xs.filter(v => v != null).sort((a, b) => a - b); return s.length ? s[Math.floor(s.length / 2)] : null; };

function blocoCredito(e) {
  const B = novo('div', 'bloco');
  B.appendChild(novo('h4', '', LEIT.credTit));
  if (!e.deb.length) { B.appendChild(novo('p', 'nota', LEIT.semDeb)); return [B, null]; }
  const med = mediana(e.deb.map(d => d.dp));
  if (med == null) { B.appendChild(novo('p', 'nota', LEIT.semPreco)); return [B, null]; }
  const cls = med >= 1 ? 'acima' : med <= -1 ? 'abaixo' : 'linha';
  const ver = novo('div', 'veredito ' + cls);
  ver.append(novo('div', 'v', LEIT[cls]), novo('p', '', med >= 1 ? LEIT.spAcima : med <= -1 ? LEIT.spAbaixo : LEIT.spLinha), novo('p', 'nota', LEIT.regra));
  B.appendChild(ver);
  const vals = e.deb.flatMap(d => [d.sp, d.j]).filter(v => v != null), lo = Math.min(0, ...vals), hi = Math.max(...vals) * 1.08 || 1;
  const pos = v => ((v - lo) / (hi - lo) * 100).toFixed(1) + '%';
  const w = novo('div', 'tabela-wrap'), t = novo('table', 'debs'), th = t.createTHead().insertRow();
  [LEIT.codigo, LEIT.spread, LEIT.pares, '', LEIT.leitura, LEIT.d21].forEach(c => th.appendChild(novo('th', '', c)));
  const tb = t.createTBody();
  e.deb.forEach(d => {
    const r = tb.insertRow(), c0 = r.insertCell();
    c0.append(novo('div', 'cod', d.c), novo('div', 'pq', d.ix + ' · ' + LEIT.vence + ' ' + d.v.slice(0, 4)));
    r.insertCell().textContent = d.sp == null ? '–' : fmt(d.sp, 0);
    r.insertCell().textContent = d.j == null ? '–' : fmt(d.j, 0);
    const cb = r.insertCell(); cb.className = 'trilho-cel';
    if (d.sp != null && d.j != null) {
      const tr = novo('div', 'sp-trilho'), a = Math.min(d.sp, d.j), b = Math.max(d.sp, d.j);
      const seg = novo('span', 'sp-seg ' + (d.sp > d.j ? 'acima' : 'abaixo')); seg.style.left = pos(a); seg.style.width = ((b - a) / (hi - lo) * 100).toFixed(1) + '%';
      const pj = novo('span', 'sp-par'); pj.style.left = pos(d.j);
      const ps = novo('span', 'sp-pt'); ps.style.left = pos(d.sp);
      tr.append(seg, pj, ps); cb.appendChild(tr);
    }
    const cl = r.insertCell();
    if (d.dp != null) { const k = d.dp >= 1 ? 'acima' : d.dp <= -1 ? 'abaixo' : 'linha'; cl.appendChild(novo('span', 'selo-sp ' + k, LEIT[k])); cl.appendChild(novo('div', 'pq', (d.dv == null ? '' : fmt(d.dv, 0, true) + ' ' + LEIT.bps + ' · ') + fmt(d.dp, 1, true) + ' ' + LEIT.dpSigla)); }
    else cl.textContent = '–';
    r.insertCell().textContent = d.d21 == null ? '–' : fmt(d.d21, 0, true);
  });
  w.appendChild(t); B.appendChild(w);
  B.appendChild(novo('p', 'nota legenda-sp', ''));
  const lg = B.lastChild; const l1 = novo('span', 'sp-pt mini'), l2 = novo('span', 'sp-par mini');
  lg.append(l1, novo('span', '', LEIT.spread + ' · '), l2, novo('span', '', LEIT.pares + ' · ' + LEIT.bps));
  const d21 = e.deb.map(d => d.d21).filter(v => v != null), maxD = d21.length ? Math.max(...d21) : null, minD = d21.length ? Math.min(...d21) : null;
  B.appendChild(novo('p', '', maxD == null ? LEIT.semHist : maxD > 40 ? LEIT.abreForte : maxD > 15 ? LEIT.abre : minD < -15 ? LEIT.fecha : LEIT.estavel));
  return [B, med >= 1 || (maxD != null && maxD > 40)];
}

function blocoEmpresa(e) {
  const B = novo('div', 'bloco'); B.appendChild(novo('h4', '', LEIT.contTit));
  const ind = novo('dl', 'ficha-ind');
  const alertaM = e.m > EMP.limiar, alertaZ = e.zz && /risco|estresse|distress/i.test(e.zz);
  const tile = (rot, val, sub, cls) => { const d = novo('div'); d.append(novo('dt', '', rot), novo('dd', cls || '', val), novo('dd', 'sub', sub)); ind.appendChild(d); };
  tile(LEIT.mscore, fmt(e.m, 2), (alertaM ? LEIT.acimaLim : LEIT.abaixoLim) + ' (' + fmt(EMP.limiar, 2) + ')', alertaM ? 'alerta' : 'ok');
  tile(LEIT.accrual, e.ac == null ? '–' : fmt(e.ac * 100, 1) + '%', LEIT.qualTxt + ' ' + (VAL[e.q] || e.q || '–'));
  tile(LEIT.altman, fmt(e.z, 2), LEIT.zonaTxt + ' ' + (VAL[e.zz] || e.zz || '–'), alertaZ ? 'alerta' : '');
  B.appendChild(ind);
  if (e.al) B.appendChild(novo('p', 'nota', LEIT.alertaPainel + ' ' + (VAL[e.al] || e.al)));
  return [B, alertaM || alertaZ];
}

function blocoCamels(e) {
  const c = e.cm, B = novo('div', 'bloco');
  B.appendChild(novo('h4', '', LEIT.camTit));
  const cab = novo('p', 'nota', (VAL[c.tipo] || c.tipo) + ' · ' + LEIT.segmento + ' ' + c.seg + ' · ' + EMP.data_base);
  B.appendChild(cab);
  const al = novo('div', 'veredito ' + (c.al === 'Normal' ? 'linha' : c.al ? 'acima' : ''));
  if (c.al) {
    al.appendChild(novo('div', 'v', VAL[c.al] || c.al));
    al.appendChild(novo('p', '', c.si.length ? LEIT.sinais + ': ' + c.si.map(s => SINAL[s] || s).join('; ') + '.' : LEIT.nenhum));
    B.appendChild(al);
  } else if (c.mot) B.appendChild(novo('p', 'nota', LEIT.motivo + ' ' + c.mot));
  const g = novo('div', 'camels');
  CAMELS.forEach(([k, rot, letra, dir, f]) => {
    const v = c.i[k], v1 = c.i1[k]; if (v == null) return;
    const fx = z => z == null ? '–' : f === 'x' ? fmt(z, 2) + '×' : fmt(z * 100, 1) + '%';
    const melhor = v1 == null ? 0 : Math.sign((v - v1) * dir);
    const d = novo('div', 'cm');
    d.append(novo('div', 'letra', letra), novo('div', 'rot', rot), novo('div', 'v' + (melhor > 0 ? ' ok' : melhor < 0 ? ' alerta' : ''), fx(v)));
    d.appendChild(novo('div', 'sub', LEIT.antes + ': ' + fx(v1)));
    if (k === 'basileia' && c.pb != null) d.appendChild(novo('div', 'sub', LEIT.medPares + ' ' + fx(c.pb)));
    g.appendChild(d);
  });
  B.appendChild(g);
  return [B, c.al ? c.al !== 'Normal' : null];
}

function ficha(e) {
  const f = document.getElementById('e-ficha'); f.textContent = '';
  if (!e) return;
  const cab = novo('div', 'ficha-cab');
  cab.append(novo('h3', '', e.n), novo('span', '', [e.t, VAL[e.s] || e.s].filter(Boolean).join(' · ')));
  f.appendChild(cab);
  const [bc, alCred] = blocoCredito(e);
  const [bk, alCont] = e.k === 'emp' ? blocoEmpresa(e) : e.cm ? blocoCamels(e) : [(() => { const B = novo('div', 'bloco'); B.append(novo('h4', '', LEIT.contTit), novo('p', 'nota', LEIT.semCont)); return B; })(), null];
  const grade = novo('div', 'ficha-grade' + (e.k === 'banco' ? ' um' : ''));
  if (e.k === 'banco') grade.append(bk, bc); else grade.append(bc, bk);
  f.appendChild(grade);
  if (alCred != null && alCont != null) {
    const L = novo('div', 'leitura-emp'), p = novo('p');
    p.append(novo('b', '', LEIT.junto + ' '), alCont && alCred ? LEIT.ambos : alCont ? LEIT.soCont : alCred ? LEIT.soCred : LEIT.ambosOk);
    L.appendChild(p); f.appendChild(L);
  }
}

function iniciarEmp() {
  const inp = document.getElementById('e-busca'); if (!inp) return;
  fetch('/regimes/empresas.json').then(r => r.json()).then(d => { EMP = d; montarEmp(inp); }).catch(() => {});
}

function montarEmp(inp) {
  const dl = document.getElementById('e-lista'), rot = e => e.t ? e.n + ' (' + e.t + ')' : e.n;
  EMP.lista.forEach(e => { const o = document.createElement('option'); o.value = rot(e); dl.appendChild(o); });
  const achar = () => { const v = inp.value.trim().toLowerCase(); return EMP.lista.find(e => rot(e).toLowerCase() === v) || EMP.lista.find(e => e.t && e.t.toLowerCase() === v); };
  inp.addEventListener('change', () => { const e = achar(); if (e) ficha(e); });
  inp.addEventListener('input', () => { const e = achar(); if (e) ficha(e); });
  inp.addEventListener('focus', () => inp.select());
  const ini = EMP.lista.find(e => e.k === 'emp') || EMP.lista[0];
  inp.value = rot(ini); ficha(ini);
}

function abas() {
  const bs = document.querySelectorAll('.abas-reg button');
  bs.forEach(b => b.addEventListener('click', () => {
    bs.forEach(x => x.setAttribute('aria-selected', String(x === b)));
    document.querySelectorAll('.fav-painel').forEach(p => { p.hidden = p.dataset.reg !== b.dataset.reg; });
  }));
}

function tudo() {
  mapa(); gauge(); grafSent();
  desenhar('g-juros', DADOS, [{k: 'selic', cor: '--ink'}, {k: 'ltn', cor: '--s7'}], DADOS.corte, v => v ? '--s3' : '--s8', false, v => v ? TXT.corte : TXT.alta);
  desenhar('g-infl', DADOS, [{k: 'i12', cor: '--ink'}, {k: 'i36', cor: '--s7'}], DADOS.sobe, v => v ? '--s8' : '--s3', false, v => v ? TXT.subindo : TXT.caindo);
  desenhar('g-ibov', DADOS, [{k: 'ibov', cor: '--ink'}], DADOS.reg, v => CORES[v], true, v => TXT[v]);
}
__ANOS_JS__
tudo(); iniciarEmp(); abas(); anos();
let espera; window.addEventListener('resize', () => { clearTimeout(espera); espera = setTimeout(tudo, 150); });
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', tudo);
"""
JS = JS.replace("__ANOS_JS__", JS_ANOS.strip("\n"))


def json_empresas(emp: dict) -> str:
    """Arquivo à parte (regimes/empresas.json): nomes e códigos não passam pela tradução do JavaScript."""
    return json.dumps({k: emp[k] for k in ("lista", "limiar", "data_base")}, ensure_ascii=False, separators=(",", ":"))


def js(r: dict, s: dict | None = None, emp: dict | None = None) -> str:
    valores = {v: v for v in (emp or {}).get("valores", [])}
    return (JS.replace("__DADOS__", json.dumps(dados_grafico(r), separators=(",", ":")))
              .replace("__SENT__", json.dumps(s["graf"] if s else None, separators=(",", ":")))
              .replace("__VALORES__", "{" + ", ".join(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}" for k, v in valores.items()) + "}"))
