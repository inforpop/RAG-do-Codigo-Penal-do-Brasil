"""Computação clássica: busca BM25 por palavras."""
import re
import time

import numpy as np

from .texto import expande, normaliza, tokens


def campos(a):
    return tokens(a["assunto"]) * 3 + tokens(a["resumo"]) + tokens(a["pena"]) + tokens(a["texto_oficial"][:3000])


def artigo_citado(pergunta, numeros):
    """Reconhece 'art. 121', 'artigo 121-A' ou só '121'."""
    n = normaliza(pergunta)
    m = re.search(r"\bart(?:igo|\.)?\s*(\d{1,3})\s*-?\s*([a-z])?\b", n) or re.fullmatch(r"(\d{1,3})\s*-?\s*([a-z])?", n)
    if not m:
        return None
    numero = m[1] + (f"-{m[2].upper()}" if m[2] else "")
    if numero in numeros:
        return numero
    return m[1] if m[1] in numeros and m[2] in ("e", "o", "a") else ("?" + numero)


class BuscaClassica:
    K1, B = 1.4, 0.6

    def __init__(self, artigos):
        self.artigos = artigos
        docs = [campos(a) for a in artigos]
        self.voc = {t: i for i, t in enumerate(sorted({t for d in docs for t in d}))}
        tf = np.zeros((len(docs), len(self.voc)))
        for i, d in enumerate(docs):
            for t in d:
                tf[i, self.voc[t]] += 1
        df = (tf > 0).sum(0)
        self.idf = np.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
        tam = tf.sum(1, keepdims=True)
        self.pesos = self.idf * tf * (self.K1 + 1) / (tf + self.K1 * (1 - self.B + self.B * tam / tam.mean()))

    def busca(self, pergunta, k=5):
        ini = time.perf_counter()
        diretos, extras = expande(pergunta)
        pts = np.zeros(len(self.artigos))
        for lista, peso in ((diretos, 1.0), (extras, 0.7)):
            for t in set(lista):
                if t in self.voc:
                    pts += peso * self.pesos[:, self.voc[t]]
        # Cobertura: quanto da informação da pergunta existe na base.
        raro = np.log(1 + len(self.artigos))
        conhecido = sum(self.idf[self.voc[t]] for t in set(diretos) if t in self.voc)
        total = sum(self.idf[self.voc[t]] if t in self.voc else raro for t in set(diretos))
        cobertura = conhecido / total if total else 0
        if extras:
            cobertura = max(cobertura, 0.7)
        ordem = [i for i in np.argsort(-pts, kind="stable")[:k] if pts[i] > 0]
        return dict(itens=[(int(i), float(pts[i])) for i in ordem], cobertura=float(cobertura),
                    ms=(time.perf_counter() - ini) * 1000)
