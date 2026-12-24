"""Triagem constitucional do PDF.

Duas camadas:
- regras: padrões de texto ligados a um dispositivo da Constituição. Só elas
  formam o resultado, que por isso é igual nas duas abas;
- mapa de princípios: semelhança clássica (cosseno) ou quântica simulada
  (SWAP test) entre o PDF e cada princípio. Só informa o assunto.
"""
import re

import numpy as np

from .quantico import Codificador, swap_test
from .texto import Tfidf, normaliza, tokens

PENAL = re.compile(r"\b(crimes?|penas?|penal|penais|criminal|criminais|reclusao|detencao|prisao|preso|condenad\w+|reus?|acusad[oa]s?|"
                   r"delitos?|homicidio|furto|roubo|inquerito|denuncia|policia\w*|contravenc\w+|punid\w+|culpad\w+)\b")
CRIA_CRIME = re.compile(r"(constitu\w+|configura\w*|considera-se|fica tipificad\w|sera considerad\w|passa a ser)( \w+){0,2} (crime|delito|contravencao)|"
                        r"\bpena\b.{0,25}(reclusao|detencao|prisao)|(punid|apenad)\w+ com( \w+){0,3} (reclusao|detencao|prisao)")
CITA_FEDERAL = re.compile(r"(nos termos|na forma|conforme|previst\w+|de acordo com).{0,40}(codigo penal|lei federal|legislacao (federal|penal))")
ENTES = [
    ("municipal", r"camara municipal|lei (complementar |organica )?municipal|prefeit[oa] (municipal|d[eo])|projeto de lei municipal|vereador"),
    ("distrital", r"camara legislativa|governador do distrito federal|lei distrital"),
    ("estadual", r"assembleia legislativa|lei (complementar )?estadual|governador do estado|projeto de lei estadual|deputad[oa] estadual"),
    ("federal", r"congresso nacional|presidente da republica|camara dos deputados|senado federal|lei federal"),
]


class MapaPrincipios:
    """Mede qual princípio constitucional está mais perto do texto do PDF."""

    def __init__(self, regras, quantico):
        listas = [tokens(f"{r['nome']} {r['principio']} {r['explicacao']}") for r in regras]
        self.quantico = quantico
        if quantico:
            self.cod = Codificador(listas, 5)
        else:
            self.tfidf = Tfidf(listas)

    def pontos(self, texto):
        t = tokens(texto)
        if self.quantico:
            q = self.cod.estado(t)
            return np.clip(2 * swap_test(q, self.cod.estados) - 1, 0, 1) if q.any() else np.zeros(len(self.cod.estados))
        return self.tfidf.matriz @ self.tfidf.vetor(t)


class Analisador:
    def __init__(self, regras, busca, stf):
        self.regras = [{**r, "_v": [re.compile(p) for p in r["viola"]], "_s": [re.compile(p) for p in r["salvo"]]} for r in regras]
        self.por_id = {r["id"]: r for r in self.regras}
        self.mapas = {"classica": MapaPrincipios(regras, False), "quantica": MapaPrincipios(regras, True)}
        self.busca = busca
        self.stf = {s["id"]: s for s in stf}

    def regras_do_trecho(self, texto):
        n = normaliza(texto)
        achadas = []
        for r in self.regras:
            for m in (m for p in r["_v"] for m in p.finditer(n)):
                # A ressalva só vale se estiver perto do trecho que acionou a regra.
                janela = n[max(0, m.start() - 90): m.end() + 70]
                if not any(p.search(janela) for p in r["_s"]):
                    achadas.append(r)
                    break
        return achadas

    @staticmethod
    def contexto(paginas):
        inicio = normaliza(" ".join(paginas)[:3000])
        tudo = "\n".join(paginas)
        normativo = bool(re.search(r"(?m)^\s*(Art|ART)\.?\s*\d", tudo)) and bool(
            re.search(r"(decreta|sanciono|faco saber|aprovou|promulg|projeto de lei|medida provisoria|proposta de emenda|lei( complementar)?( municipal| estadual| distrital| federal)? n|altera o decreto-lei|resolve)", inicio))
        ente = ""
        if normativo:
            pos = [(m.start(), nome) for nome, p in ENTES if (m := re.search(p, inicio))]
            ente = min(pos)[1] if pos else ""
        return dict(normativo=normativo, ente=ente, mp=normativo and bool(re.search(r"medida provisoria n|esta medida provisoria|a seguinte medida provisoria", normaliza(tudo))))

    def analisa(self, paginas, partes, modo):
        ctx = self.contexto(paginas)
        achados, n_penal = [], 0
        for parte in partes:
            n = normaliza(parte["texto"])
            penal = bool(PENAL.search(n))
            n_penal += penal
            regras = self.regras_do_trecho(parte["texto"])
            if CRIA_CRIME.search(n) and not CITA_FEDERAL.search(n):
                if ctx["ente"] in ("municipal", "estadual", "distrital"):
                    regras.append(self.por_id["competencia"])
                if ctx["mp"]:
                    regras.append(self.por_id["provisoria"])
            for r in regras:
                achados.append(dict(pagina=parte["pagina"], trecho=parte["texto"][:600], nome=r["nome"], artigo=r["artigo"], principio=r["principio"],
                                    icone=r["icone"], gravidade=r["gravidade"], explicacao=r["explicacao"], stf=self.stf.get(r["stf"])))
        ordem = {"grave": 0, "atencao": 1}
        achados.sort(key=lambda a: ordem[a["gravidade"]])
        graves = sum(a["gravidade"] == "grave" for a in achados)
        if graves:
            v = ("inconstitucional", "Com indícios de inconstitucionalidade",
                 f"{graves} {'trecho contraria' if graves == 1 else 'ocorrências contrariam'} regra expressa da Constituição ou decisão do STF, segundo a triagem.")
        elif achados:
            v = ("atencao", "Inconclusivo: há pontos de atenção", "Nenhuma violação direta foi encontrada, mas há trechos que pedem leitura jurídica.")
        elif not n_penal:
            v = ("fora", "Fora do tema penal", "O PDF não traz termos de direito penal. A triagem não se aplica a ele.")
        else:
            v = ("constitucional", "Provavelmente constitucional", "Nenhum indício de violação foi encontrado nas regras verificadas.")
        corpo = " ".join(p["texto"] for p in partes if PENAL.search(normaliza(p["texto"])))[:4000]
        relacionados = [i for i, _ in self.busca.busca(corpo, 5)["itens"]] if n_penal else []
        pts = self.mapas[modo].pontos(corpo) if n_penal else np.zeros(len(self.regras))
        mapa = [dict(nome=self.regras[i]["nome"], valor=float(pts[i])) for i in np.argsort(-pts)[:6] if pts[i] > 0.01]
        citados = sorted({m for m in re.findall(r"\b[Aa]rt(?:igo|\.)?\s*(\d{1,3}(?:-[A-Z])?)\b[^.;]{0,60}?(?:Código Penal|do CP\b|Decreto-Lei n?º?\s*2\.?848)", " ".join(paginas))})
        return dict(veredito=v[0], titulo=v[1], motivo=v[2], achados=achados[:60], total_achados=len(achados), paginas=len(paginas), trechos=len(partes),
                    penais=n_penal, regras=len(self.regras), contexto=ctx, relacionados=relacionados, citados=citados, mapa=mapa)
