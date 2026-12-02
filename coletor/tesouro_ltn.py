"""Taxa prefixada de 1 ano (LTN, Tesouro Prefixado) para o sinal de juros da página de regimes (site/regimes.py).

Substitui o swap pré-DI de 360 dias (SGS 7806), que o Banco Central deixou de publicar em setembro de 2019
(decisão do Alisson em 02/12/2026). Fonte: histórico de preços e taxas do Tesouro Direto no Tesouro Transparente,
desde 31/12/2004, um arquivo só.

Taxa usada: "Taxa Venda Manhã", a taxa de recompra pelo Tesouro, publicada para todos os títulos em todos os dias
(a de compra fica zerada quando o título não está à venda). Em cada data, interpola linearmente pelos dias corridos
entre a LTN que vence antes de 360 dias e a que vence depois; sem LTN antes de 360 dias, usa a mais curta acima.
Conferido contra o swap de 2005 a 2019: a LTN fica 0,11 p.p. acima na mediana.

Uso: python coletor/tesouro_ltn.py   (grava dados/tesouro/ltn_1ano.csv; se falhar, o CSV anterior fica)
"""

import csv
import io
import time
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path

URL = ("https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/resource/"
       "796d2059-14e9-44e3-80c9-2d9e30b405c1/download/PrecoTaxaTesouroDireto.csv")
DESTINO = Path(__file__).resolve().parent.parent / "dados" / "tesouro" / "ltn_1ano.csv"
PRAZO = 360


def _baixar() -> str:
    for tentativa in range(3):
        try:
            req = urllib.request.Request(URL, headers={"User-Agent": "grafo-credito/0.1"})
            with urllib.request.urlopen(req, timeout=300) as r:
                return r.read().decode("latin-1")
        except Exception:
            if tentativa == 2:
                raise
            time.sleep(20)


def _data(s: str):
    return datetime.strptime(s, "%d/%m/%Y").date()


def taxa_1ano(titulos: list[tuple[int, float]]) -> tuple[float, str] | None:
    """titulos: (dias corridos até o vencimento, taxa). Devolve (taxa interpolada em 360 dias, método)."""
    v = sorted(t for t in titulos if t[1] > 0)
    antes = [t for t in v if t[0] <= PRAZO]
    depois = [t for t in v if t[0] > PRAZO]
    if antes and depois:
        (d0, t0), (d1, t1) = antes[-1], depois[0]
        return t0 + (t1 - t0) * (PRAZO - d0) / (d1 - d0), "interpolada"
    if depois:
        return depois[0][1], "mais curta acima de 360 dias"
    return None


def main() -> None:
    por_data = defaultdict(list)
    for r in csv.DictReader(io.StringIO(_baixar()), delimiter=";"):
        if r["Tipo Titulo"] != "Tesouro Prefixado":
            continue
        base = _data(r["Data Base"])
        por_data[base].append(((_data(r["Data Vencimento"]) - base).days, float(r["Taxa Venda Manha"].replace(",", "."))))
    linhas = []
    for dia in sorted(por_data):
        t = taxa_1ano(por_data[dia])
        if t:
            linhas.append([dia.isoformat(), f"{t[0]:.4f}", t[1]])
    if len(linhas) < 4000:
        raise SystemExit(f"histórico curto demais ({len(linhas)} datas); CSV anterior mantido")
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    with DESTINO.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["data", "taxa", "metodo"])
        w.writerows(linhas)
    print(f"LTN 1 ano: {len(linhas)} datas, de {linhas[0][0]} a {linhas[-1][0]}")


if __name__ == "__main__":
    main()
