"""Computação quântica SIMULADA em NumPy, por vetor de estado.

1. Cada artigo vira um vetor de 64 números (TF-IDF + SVD) e é gravado nas
   amplitudes de 6 qubits.
2. O SWAP test, com 13 qubits, mede a semelhança entre pergunta e artigo.
3. A busca de Grover amplifica os artigos mais semelhantes.

É uma simulação em computador comum: ensina o algoritmo, não ganha tempo.
"""
import time

import numpy as np

from .classico import campos
from .texto import Tfidf, expande

RAIZ2 = np.sqrt(2)


class Codificador:
    """TF-IDF + SVD para 2**qubits amplitudes."""

    def __init__(self, listas, qubits):
        self.qubits = qubits
        self.tfidf = Tfidf(listas)
        _, s, vt = np.linalg.svd(self.tfidf.matriz, full_matrices=False)
        dim = min(2 ** qubits, len(s))
        self.v = vt[:dim]
        self.estados = self._norma(self._completa(self.tfidf.matriz @ self.v.T))

    def _completa(self, m):
        return np.pad(m, ((0, 0), (0, 2 ** self.qubits - m.shape[1])))

    @staticmethod
    def _norma(m):
        n = np.linalg.norm(m, axis=1, keepdims=True)
        return np.divide(m, n, out=np.zeros_like(m), where=n > 1e-12)

    def estado(self, lista):
        return self._norma(self._completa((self.tfidf.vetor(lista) @ self.v.T)[None, :]))[0]


def swap_test(q, docs):
    """Evolui |0>|q>|d> por H, CSWAP e H; devolve P(ancilla = 0) de cada documento."""
    p0 = np.empty(len(docs))
    for i in range(0, len(docs), 32):
        lote = docs[i:i + 32]
        a0 = q[None, :, None] * lote[:, None, :]      # ancilla em |0>
        a1 = np.zeros_like(a0)                         # ancilla em |1>
        a0, a1 = (a0 + a1) / RAIZ2, (a0 - a1) / RAIZ2  # Hadamard
        a1 = a1.transpose(0, 2, 1)                     # CSWAP
        a0 = (a0 + a1) / RAIZ2                         # Hadamard
        p0[i:i + 32] = (a0 ** 2).sum((1, 2))
    return np.clip(p0, 0, 1)


def grover(n_itens, marcados):
    """Devolve qubits, amplitudes finais e a chance de acerto por iteração."""
    qubits = max(1, int(np.ceil(np.log2(n_itens))))
    n = 2 ** qubits
    amp = np.full(n, 1 / np.sqrt(n))
    marcados = np.asarray(marcados)
    curva = [float((amp[marcados] ** 2).sum())]
    angulo = np.arcsin(np.sqrt(len(marcados) / n))
    for _ in range(max(1, int(np.floor(np.pi / (4 * angulo))))):
        amp[marcados] *= -1            # oráculo
        amp = 2 * amp.mean() - amp     # difusor
        curva.append(float((amp[marcados] ** 2).sum()))
    return qubits, amp, curva


class BuscaQuantica:
    SHOTS = 4096

    def __init__(self, artigos):
        self.artigos = artigos
        self.cod = Codificador([campos(a) for a in artigos], 6)

    def busca(self, pergunta, k=5):
        ini = time.perf_counter()
        diretos, extras = expande(pergunta)
        q = self.cod.estado(diretos + extras)
        if not q.any():
            return dict(itens=[], ms=(time.perf_counter() - ini) * 1000)
        semente = sum(ord(c) * (i + 1) for i, c in enumerate(pergunta)) % 2 ** 32
        sorteio = np.random.default_rng(semente)       # mesma pergunta, mesmo resultado
        p0 = swap_test(q, self.cod.estados)
        zeros = sorteio.binomial(self.SHOTS, p0)
        fid = np.clip(2 * zeros / self.SHOTS - 1, 0, 1)
        ordem = [int(i) for i in np.argsort(-fid, kind="stable")[:k] if fid[i] > 0]
        saida = dict(itens=[(i, float(fid[i])) for i in ordem])
        if ordem:
            marc = ordem[:3]
            qubits, amp, curva = grover(len(self.artigos), marc)
            conta = sorteio.multinomial(1024, amp ** 2 / (amp ** 2).sum())
            medidas = [dict(estado=format(i, f"0{qubits}b"), artigo=self.artigos[i]["rotulo"], vezes=int(conta[i])) for i in marc]
            medidas.append(dict(estado="outros", artigo="", vezes=int(1024 - sum(m["vezes"] for m in medidas))))
            saida["grover"] = dict(qubits=qubits, iteracoes=len(curva) - 1, curva=curva, medidas=medidas)
            saida["swap"] = dict(qubits=2 * self.cod.qubits + 1, shots=self.SHOTS, zeros=int(zeros[ordem[0]]))
        saida["ms"] = (time.perf_counter() - ini) * 1000
        return saida
