"""
Matrizes 3x3 em coordenadas homogêneas 2D (mesma convenção das Aulas 03 e 04).

Convenção: o ponto é um VETOR COLUNA [x, y, 1]. Por isso a composição se lê da
DIREITA para a ESQUERDA: em  M = A @ B,  o ponto passa primeiro por B, depois por A.
"""

import numpy as np


def matriz_translacao(tx, ty):
    return np.array([
        [1.0, 0.0, tx],
        [0.0, 1.0, ty],
        [0.0, 0.0, 1.0],
    ])


def matriz_escala(sx, sy):
    return np.array([
        [sx, 0.0, 0.0],
        [0.0, sy, 0.0],
        [0.0, 0.0, 1.0],
    ])


def matriz_window_viewport(window, viewport):
    """Leva um ponto da WINDOW (retângulo do mundo) para a VIEWPORT.

    window e viewport são (xmin, ymin, xmax, ymax). Composição em três passos,
    lidos da direita para a esquerda:
      1. transladar o canto (xmin, ymin) da window até a origem;
      2. escalar pela razão viewport / window;
      3. transladar até o canto da viewport.
    """
    wx0, wy0, wx1, wy1 = window
    vx0, vy0, vx1, vy1 = viewport
    sx = (vx1 - vx0) / (wx1 - wx0)
    sy = (vy1 - vy0) / (wy1 - wy0)
    return (matriz_translacao(vx0, vy0)
            @ matriz_escala(sx, sy)
            @ matriz_translacao(-wx0, -wy0))


def aplicar_transformacao(pontos, matriz):
    """Aplica a matriz a uma lista de pontos (x, y). Devolve um array (n, 2)."""
    p = np.asarray(pontos, dtype=np.float64).reshape(-1, 2)
    homogeneos = np.column_stack([p, np.ones(len(p))]).T   # 3 x n
    resultado = matriz @ homogeneos                          # 3 x n
    return resultado[:2].T
