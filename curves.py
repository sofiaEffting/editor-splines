"""
Cálculo das curvas: Bézier, B-Spline e Catmull-Rom.

Todas as funções recebem os pontos de controle como um array numpy (n, 2)
e devolvem uma polilinha (m, 2) com amostras da curva, pronta para ser
enviada à GPU.
"""

import numpy as np


# ---------------------------------------------------------------------------
# Bézier
# ---------------------------------------------------------------------------

def de_casteljau_levels(points, t):
    """Devolve todos os níveis do algoritmo de De Casteljau para um t.

    O nível 0 são os próprios pontos de controle; o último nível tem um
    único ponto, que é B(t). Usado para desenhar a construção geométrica.
    """
    levels = [np.asarray(points, dtype=np.float64)]
    while len(levels[-1]) > 1:
        p = levels[-1]
        levels.append((1.0 - t) * p[:-1] + t * p[1:])
    return levels


def bezier(points, samples=400):
    """Curva de Bézier de grau n-1 avaliada pelo algoritmo de De Casteljau.

    A avaliação é vetorizada: todas as amostras de t são calculadas juntas
    em cada nível de interpolação linear.
    """
    p = np.asarray(points, dtype=np.float64)
    if len(p) < 2:
        return p.copy()
    t = np.linspace(0.0, 1.0, samples)[:, None, None]       # (s, 1, 1)
    level = np.broadcast_to(p, (samples,) + p.shape).copy()  # (s, n, 2)
    while level.shape[1] > 1:
        level = (1.0 - t) * level[:, :-1] + t * level[:, 1:]
    return level[:, 0, :]


# ---------------------------------------------------------------------------
# B-Spline
# ---------------------------------------------------------------------------

def open_uniform_knots(n_points, degree):
    """Vetor de nós uniforme aberto (clamped), normalizado em [0, 1].

    Tem degree+1 nós repetidos em cada ponta, o que faz a curva começar no
    primeiro ponto de controle e terminar no último.
    """
    n_internal = n_points - degree - 1
    internal = [(i + 1) / (n_internal + 1) for i in range(n_internal)]
    return np.array([0.0] * (degree + 1) + internal + [1.0] * (degree + 1))


def _de_boor(k, u, knots, ctrl, p):
    """Algoritmo de De Boor: avalia a B-Spline em u, no intervalo de nós k."""
    d = [ctrl[j + k - p].copy() for j in range(p + 1)]
    for r in range(1, p + 1):
        for j in range(p, r - 1, -1):
            i = j + k - p
            denom = knots[i + p - r + 1] - knots[i]
            alpha = 0.0 if denom == 0 else (u - knots[i]) / denom
            d[j] = (1.0 - alpha) * d[j - 1] + alpha * d[j]
    return d[p]


def bspline(points, degree=3, samples=400):
    """B-Spline de grau `degree` com vetor de nós uniforme aberto.

    Se houver poucos pontos, o grau efetivo cai para n-1 (com n-1 o
    resultado coincide com a Bézier, como prevê a teoria).
    """
    ctrl = np.asarray(points, dtype=np.float64)
    n = len(ctrl)
    if n < 2:
        return ctrl.copy()
    p = max(1, min(degree, n - 1))
    knots = open_uniform_knots(n, p)
    out = np.empty((samples, 2))
    k = p
    for s, u in enumerate(np.linspace(0.0, 1.0, samples)):
        # acha o intervalo [knots[k], knots[k+1]) que contém u
        while k < n - 1 and u >= knots[k + 1]:
            k += 1
        out[s] = _de_boor(k, u, knots, ctrl, p)
    return out


def bspline_effective_degree(n_points, degree):
    return max(1, min(degree, n_points - 1))


# ---------------------------------------------------------------------------
# Catmull-Rom (cardinal)
# ---------------------------------------------------------------------------

def catmull_rom(points, tension=0.0, samples_per_segment=40):
    """Spline cardinal que interpola todos os pontos de controle.

    Com tensão 0 é a Catmull-Rom clássica. A tangente em cada ponto é
        m_i = (1 - tensão) / 2 * (P_{i+1} - P_{i-1}),
    e cada trecho entre P_i e P_{i+1} é um polinômio de Hermite cúbico.

    Nas pontas, é criado um ponto fantasma por reflexão
    (P_{-1} = 2 P_0 - P_1 e P_{n} = 2 P_{n-1} - P_{n-2}), para que a curva
    passe também pelo primeiro e pelo último ponto.
    """
    p = np.asarray(points, dtype=np.float64)
    n = len(p)
    if n < 2:
        return p.copy()
    ext = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    s = (1.0 - tension) / 2.0
    t = np.linspace(0.0, 1.0, samples_per_segment, endpoint=False)[:, None]
    h00 = 2 * t**3 - 3 * t**2 + 1
    h10 = t**3 - 2 * t**2 + t
    h01 = -2 * t**3 + 3 * t**2
    h11 = t**3 - t**2
    segments = []
    for i in range(1, n):            # trecho entre ext[i] e ext[i+1]
        p0, p1 = ext[i], ext[i + 1]
        m0 = s * (ext[i + 1] - ext[i - 1])
        m1 = s * (ext[i + 2] - ext[i])
        segments.append(h00 * p0 + h10 * m0 + h01 * p1 + h11 * m1)
    segments.append(p[-1:])
    return np.vstack(segments)

