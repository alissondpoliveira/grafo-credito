"""Cotações do dia para a faixa da home (www.alissonprata.io), 11/12/2026, pedido do Alisson.

Função da Vercel (Python, só biblioteca padrão). B3 (cotacao.b3.com.br, pública, cerca de 15 minutos de atraso) para
os índices e o DI futuro; Yahoo Finance para o exterior e as moedas. Cada cotação que falhar some da lista, sem
derrubar as outras; a página fica com o último fechamento que já tem. Resposta em cache de 60 segundos na Vercel.
"""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from urllib.request import Request, urlopen

UA = {"User-Agent": "Mozilla/5.0 (alissonprata.io)"}
B3 = [("ibov", "IBOV"), ("smll", "SMLL"), ("ifix", "IFIX")]


def _vencimentos_di(hoje=None):
    """Vértices da curva de DI futuro (contratos de janeiro, os que o mercado acompanha): o primeiro janeiro a pelo
    menos 6 meses, o seguinte e os anos ímpares depois, até 5 vértices. Em dez/2026: jan/28, 29, 31, 33 e 35. Depois
    de 2032, só os anos ímpares têm negócio de verdade na B3; o mais longo listado é de cerca de 10 anos."""
    hoje = hoje or datetime.now(timezone.utc)
    y = hoje.year + (1 if hoje.month < 7 else 2)
    impar = y + 2 if (y + 2) % 2 else y + 3
    return [y, y + 1] + [impar + 2 * i for i in range(3)]
YAHOO = [("usd", "BRL=X"), ("eur", "EURBRL=X"), ("spx", "^GSPC"), ("ndx", "^IXIC"), ("ust", "^TNX"),
         ("brent", "BZ=F"), ("ouro", "GC=F"), ("btc", "BTC-USD")]


def _json(url):
    with urlopen(Request(url, headers=UA), timeout=6) as r:
        return json.load(r)


def _b3(chave, simbolo):
    d = _json(f"https://cotacao.b3.com.br/mds/api/v1/instrumentQuotation/{simbolo}")
    q = d["Trad"][0]["scty"]["SctyQtn"]
    hora = d["Msg"]["dtTm"]  # horário de Brasília
    return {"id": chave, "v": q["curPrc"], "var": q["prcFlcn"] / 100, "hora": hora}


def _yahoo(chave, simbolo):
    m = _json(f"https://query1.finance.yahoo.com/v8/finance/chart/{simbolo.replace('^', '%5E').replace('=', '%3D')}"
              "?range=1d&interval=1d")["chart"]["result"][0]["meta"]
    v, ant = m["regularMarketPrice"], m["chartPreviousClose"]
    hora = datetime.fromtimestamp(m["regularMarketTime"], timezone.utc).isoformat()
    return {"id": chave, "v": v, "var": v / ant - 1, "hora": hora}


def cotacoes():
    def tenta(f, a):
        try:
            return f(*a)
        except Exception:
            return None
    with ThreadPoolExecutor(12) as ex:
        dis = [(f"di{a % 100}", f"DI1F{a % 100}") for a in _vencimentos_di()]
        res = list(ex.map(lambda t: tenta(*t), [(_b3, x) for x in B3 + dis] + [(_yahoo, x) for x in YAHOO]))
    return [r for r in res if r]


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        corpo = json.dumps({"itens": cotacoes(), "gerado": datetime.now(timezone.utc).isoformat()}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "public, s-maxage=60, stale-while-revalidate=300")
        self.end_headers()
        self.wfile.write(corpo)
