"""
Camada de desenho em OpenGL moderno (core profile 3.3), no esqueleto da Aula 05:

  inicialização (programas, VAOs, VBOs, EBOs) -> desenho a cada quadro -> encerramento

Só há vertex e fragment shaders. Linhas grossas e pontos viram retângulos
(2 triângulos) montados na CPU com numpy e desenhados com glDrawElements.
"""

import ctypes
import os

import numpy as np
from OpenGL.GL import (
    GL_ARRAY_BUFFER, GL_BLEND, GL_COLOR_BUFFER_BIT, GL_COMPILE_STATUS,
    GL_DYNAMIC_DRAW, GL_ELEMENT_ARRAY_BUFFER, GL_FALSE, GL_FLOAT,
    GL_FRAGMENT_SHADER, GL_LINK_STATUS, GL_ONE_MINUS_SRC_ALPHA, GL_SRC_ALPHA,
    GL_STATIC_DRAW, GL_TRIANGLES, GL_TRUE, GL_UNSIGNED_INT, GL_VERTEX_SHADER,
    glAttachShader, glBindBuffer, glBindVertexArray, glBlendFunc, glBufferData,
    glClear, glClearColor, glCompileShader, glCreateProgram, glCreateShader,
    glDeleteBuffers, glDeleteProgram, glDeleteShader, glDeleteVertexArrays,
    glDrawElements, glEnable, glEnableVertexAttribArray, glGenBuffers,
    glGenVertexArrays, glGetProgramInfoLog, glGetProgramiv, glGetShaderInfoLog,
    glGetShaderiv, glGetUniformLocation, glLinkProgram, glShaderSource,
    glUniform1f, glUniform2f, glUniform4f, glUniformMatrix3fv, glUseProgram,
    glVertexAttribPointer,
)

PASTA_SHADERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaders")

# Um retângulo = 4 vértices e 2 triângulos. Ordem dos cantos em cada retângulo:
#   0 = (lado +, início)  1 = (lado -, início)  2 = (lado +, fim)  3 = (lado -, fim)
INDICES_RETANGULO = np.array([0, 1, 2, 1, 3, 2], dtype=np.uint32)


# ----------------------------------------------------------------- shaders
def ler_shader(nome):
    with open(os.path.join(PASTA_SHADERS, nome), encoding="utf-8") as f:
        return f.read()


def compilar_shader(tipo, fonte, nome):
    """Compila e CONSULTA O LOG: sem isso, um erro no GLSL vira só tela preta."""
    shader = glCreateShader(tipo)
    glShaderSource(shader, fonte)
    glCompileShader(shader)
    if not glGetShaderiv(shader, GL_COMPILE_STATUS):
        raise RuntimeError(f"Erro ao compilar {nome}:\n"
                           + glGetShaderInfoLog(shader).decode(errors="replace"))
    return shader


def criar_programa(arquivo_vertex, arquivo_fragment):
    vs = compilar_shader(GL_VERTEX_SHADER, ler_shader(arquivo_vertex), arquivo_vertex)
    fs = compilar_shader(GL_FRAGMENT_SHADER, ler_shader(arquivo_fragment), arquivo_fragment)
    programa = glCreateProgram()
    glAttachShader(programa, vs)
    glAttachShader(programa, fs)
    glLinkProgram(programa)
    if not glGetProgramiv(programa, GL_LINK_STATUS):
        raise RuntimeError(f"Erro ao ligar {arquivo_vertex} + {arquivo_fragment}:\n"
                           + glGetProgramInfoLog(programa).decode(errors="replace"))
    glDeleteShader(vs)
    glDeleteShader(fs)
    return programa


def localizar_uniform(programa, nome):
    """Endereço do uniform. Se vier -1 (nome errado ou uniform não usado),
    nenhum erro é lançado e a imagem simplesmente não muda: por isso avisamos."""
    endereco = glGetUniformLocation(programa, nome)
    if endereco == -1:
        print(f"AVISO: uniform '{nome}' não encontrado (endereço -1).")
    return endereco


def enviar_mat3(endereco, matriz):
    # O numpy guarda a matriz por LINHAS e o GLSL espera por COLUNAS;
    # GL_TRUE pede ao OpenGL para transpor na hora de copiar.
    glUniformMatrix3fv(endereco, 1, GL_TRUE, np.asarray(matriz, dtype=np.float32))


# ------------------------------------------------------------------ malhas
class Malha:
    """Um VAO com seu VBO (vértices) e EBO (índices).

    Os VBOs e EBOs são reenviados com glBufferData quando a curva muda
    (GL_DYNAMIC_DRAW). O VAO guarda a "receita": layout dos slots e o EBO.
    """

    def __init__(self, floats_por_atributo, uso=GL_DYNAMIC_DRAW):
        self.uso = uso
        self.num_indices = 0
        self.vao = glGenVertexArrays(1)
        glBindVertexArray(self.vao)

        self.vbo = glGenBuffers(1)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        self.ebo = glGenBuffers(1)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, self.ebo)   # gravado no VAO ligado

        # STRIDE = bytes de um vértice inteiro; OFFSET = onde cada atributo começa
        stride = sum(floats_por_atributo) * 4
        offset = 0
        for slot, n in enumerate(floats_por_atributo):    # slot N <-> location = N
            glVertexAttribPointer(slot, n, GL_FLOAT, GL_FALSE, stride,
                                  ctypes.c_void_p(offset))
            glEnableVertexAttribArray(slot)
            offset += n * 4

        glBindVertexArray(0)   # desliga o VAO para nada mais ser gravado por engano

    def enviar(self, vertices, indices):
        vertices = np.ascontiguousarray(vertices, dtype=np.float32)
        indices = np.ascontiguousarray(indices, dtype=np.uint32)
        self.num_indices = indices.size
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        glBufferData(GL_ARRAY_BUFFER, vertices.nbytes, vertices, self.uso)
        glBufferData(GL_ELEMENT_ARRAY_BUFFER, indices.nbytes, indices, self.uso)
        glBindVertexArray(0)

    def desenhar(self):
        if self.num_indices == 0:
            return
        glBindVertexArray(self.vao)
        glDrawElements(GL_TRIANGLES, self.num_indices, GL_UNSIGNED_INT, ctypes.c_void_p(0))

    def apagar(self):
        glDeleteVertexArrays(1, [self.vao])
        glDeleteBuffers(2, [self.vbo, self.ebo])


def indices_de_retangulos(n):
    """Índices do EBO para n retângulos consecutivos (4 vértices cada)."""
    return (INDICES_RETANGULO[None, :] + 4 * np.arange(n, dtype=np.uint32)[:, None]).ravel()


# ------------------------------------------------------- geometria na CPU
def retangulos_da_polilinha(pontos, meia_largura, sobra):
    """Transforma cada segmento da polilinha num retângulo (coordenadas do mundo).

    Devolve vértices (4n, 3) = (x, y, lado). meia_largura e sobra já estão em
    unidades do mundo (convertidas de pixels pelo chamador).
    """
    p = np.asarray(pontos, dtype=np.float64)
    a, b = p[:-1], p[1:]
    direcao = b - a
    comprimento = np.linalg.norm(direcao, axis=1)
    validos = comprimento > 1e-9
    a, b, direcao, comprimento = a[validos], b[validos], direcao[validos], comprimento[validos]
    if len(a) == 0:
        return np.zeros((0, 3))
    direcao /= comprimento[:, None]
    normal = np.column_stack([-direcao[:, 1], direcao[:, 0]]) * meia_largura
    extra = direcao * sobra            # pequena sobra nas pontas evita frestas nas juntas
    cantos = np.stack([a - extra + normal, a - extra - normal,
                       b + extra + normal, b + extra - normal], axis=1)   # (n, 4, 2)
    lado = np.tile([1.0, -1.0, 1.0, -1.0], (len(a), 1))[..., None]        # (n, 4, 1)
    return np.concatenate([cantos, lado], axis=2).reshape(-1, 3)


def quadrados_dos_pontos(centros, raios_px, cores, unidades_por_pixel):
    """Um quadrado por ponto. Vértices (4n, 9) = (x, y, local_x, local_y, raio, r, g, b, a)."""
    c = np.asarray(centros, dtype=np.float64).reshape(-1, 2)
    raios = np.asarray(raios_px, dtype=np.float64).reshape(-1)
    cores = np.asarray(cores, dtype=np.float64).reshape(-1, 4)
    locais = np.array([[1, 1], [1, -1], [-1, 1], [-1, -1]], dtype=np.float64)  # mesma ordem dos índices
    meio = ((raios + 1.0) * unidades_por_pixel)[:, None, None]                 # 1 px de folga
    pos = c[:, None, :] + locais[None] * meio                                  # (n, 4, 2)
    loc = np.broadcast_to(locais, pos.shape)
    r = np.broadcast_to(raios[:, None, None], (len(c), 4, 1))
    cor = np.broadcast_to(cores[:, None, :], (len(c), 4, 4))
    return np.concatenate([pos, loc, r, cor], axis=2).reshape(-1, 9)


# -------------------------------------------------------------- renderizador
class Renderizador:
    def __init__(self):
        # ---- programas e endereços dos uniforms (buscados UMA vez) ----
        self.prog_linha = criar_programa("linha.vert", "linha.frag")
        self.u_linha_matriz = localizar_uniform(self.prog_linha, "uMundoParaNDC")
        self.u_linha_cor = localizar_uniform(self.prog_linha, "uCor")
        self.u_linha_largura = localizar_uniform(self.prog_linha, "uLargura")

        self.prog_ponto = criar_programa("ponto.vert", "ponto.frag")
        self.u_ponto_matriz = localizar_uniform(self.prog_ponto, "uMundoParaNDC")
        self.u_ponto_anel = localizar_uniform(self.prog_ponto, "uCorAnel")

        self.prog_fundo = criar_programa("fundo.vert", "fundo.frag")
        self.u_fundo_inversa = localizar_uniform(self.prog_fundo, "uPixelParaMundo")
        self.u_fundo_escala = localizar_uniform(self.prog_fundo, "uPixelsPorUnidade")
        self.u_fundo_tamanho = localizar_uniform(self.prog_fundo, "uTamanhoFramebuffer")

        # ---- malhas ----
        self.malha_linha = Malha([2, 1])           # slot 0: posição, slot 1: lado
        self.malha_ponto = Malha([2, 2, 1, 4])     # posição, local, raio, cor
        self.malha_fundo = Malha([2], GL_STATIC_DRAW)
        self.malha_fundo.enviar(
            np.array([[-1, 1], [-1, -1], [1, 1], [1, -1]], dtype=np.float32),   # já em NDC
            INDICES_RETANGULO)

        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

        self.mundo_para_ndc = np.eye(3)
        self.unidades_por_pixel = 1.0

    def iniciar_quadro(self, mundo_para_ndc, pixels_por_unidade):
        """Guarda a matriz do quadro e limpa o framebuffer."""
        self.mundo_para_ndc = mundo_para_ndc
        self.unidades_por_pixel = 1.0 / pixels_por_unidade
        glClearColor(0.1, 0.1, 0.12, 1.0)
        glClear(GL_COLOR_BUFFER_BIT)

    def desenhar_fundo(self, pixel_fb_para_mundo, pixels_fb_por_unidade, tamanho_fb):
        glUseProgram(self.prog_fundo)
        enviar_mat3(self.u_fundo_inversa, pixel_fb_para_mundo)
        glUniform1f(self.u_fundo_escala, pixels_fb_por_unidade)
        glUniform2f(self.u_fundo_tamanho, *tamanho_fb)
        self.malha_fundo.desenhar()

    def desenhar_polilinha(self, pontos, cor, largura_px):
        if len(pontos) < 2:
            return
        u = self.unidades_por_pixel
        vertices = retangulos_da_polilinha(pontos, (largura_px * 0.5 + 1.0) * u, 0.5 * u)
        self.malha_linha.enviar(vertices, indices_de_retangulos(len(vertices) // 4))
        glUseProgram(self.prog_linha)
        enviar_mat3(self.u_linha_matriz, self.mundo_para_ndc)
        glUniform4f(self.u_linha_cor, *cor)
        glUniform1f(self.u_linha_largura, largura_px)
        self.malha_linha.desenhar()

    def desenhar_pontos(self, centros, raios_px, cores, cor_anel):
        if len(centros) == 0:
            return
        vertices = quadrados_dos_pontos(centros, raios_px, cores, self.unidades_por_pixel)
        self.malha_ponto.enviar(vertices, indices_de_retangulos(len(vertices) // 4))
        glUseProgram(self.prog_ponto)
        enviar_mat3(self.u_ponto_matriz, self.mundo_para_ndc)
        glUniform4f(self.u_ponto_anel, *cor_anel)
        self.malha_ponto.desenhar()

    def apagar(self):
        """Encerramento: apagar os objetos DEPOIS do laço principal."""
        for m in (self.malha_linha, self.malha_ponto, self.malha_fundo):
            m.apagar()
        for p in (self.prog_linha, self.prog_ponto, self.prog_fundo):
            glDeleteProgram(p)
