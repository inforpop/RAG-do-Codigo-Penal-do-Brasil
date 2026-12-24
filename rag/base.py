"""Carrega os dados e junta o texto oficial, quando ele foi baixado."""
import json
import re
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent / "dados"
OFICIAL = PASTA / "codigo_penal_oficial.json"


def le(nome):
    return json.loads((PASTA / nome).read_text(encoding="utf-8"))


def chave(numero):
    n, _, letra = numero.partition("-")
    return int(n), letra


def pena_maxima(pena):
    """Maior pena em anos citada no resumo da pena; None se não houver prisão."""
    faixas = re.findall(r"(\d+)(?: (meses|dias|mês|ano|anos))? a (\d+) (anos?|m[eê]s(?:es)?)", pena)
    valores = [int(b) / (1 if u.startswith("ano") else 12) for _, _, b, u in faixas]
    return max(valores) if valores else None


def carrega():
    dados = le("codigo_penal.json")
    artigos = {a["numero"]: {**a, "texto_oficial": ""} for a in dados["artigos"]}
    dados["tem_oficial"] = OFICIAL.exists()
    if dados["tem_oficial"]:
        oficial = json.loads(OFICIAL.read_text(encoding="utf-8"))
        dados["oficial_em"] = oficial["baixado_em"]
        for a in oficial["artigos"]:
            atual = artigos.setdefault(a["numero"], dict(
                numero=a["numero"], titulo=a.get("titulo") or "Código Penal", assunto=a["rubrica"] or f"Artigo {a['numero']}",
                resumo="", pena="", lei="", texto_oficial=""))
            atual["texto_oficial"] = a["texto"]
    lista = sorted(artigos.values(), key=lambda a: chave(a["numero"]))
    for a in lista:
        a["pena_max"] = pena_maxima(a["pena"])
        n = int(a["numero"].split("-")[0])
        a["rotulo"] = a["numero"].replace(str(n), f"{n}º" if n < 10 else str(n), 1)
        a["url"] = f"{dados['fonte']}#art{a['numero'].lower().replace('-', '')}"
    dados["artigos"] = lista
    return dados
