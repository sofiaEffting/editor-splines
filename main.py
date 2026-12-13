"""
Editor interativo de curvas splines (Bézier, B-Spline e Catmull-Rom).

Pipeline de cada ponto, a cada quadro (como nas Aulas 04 e 05):

    MUNDO --(window -> viewport, 3x3)--> PIXELS da janela --(viewport -> NDC)--> NDC
                                                     ^ composta numa só matriz, enviada ao vertex shader

O mouse faz o caminho inverso (picking): pixels -> mundo pela matriz INVERSA.

Execução:  python main.py      (controles no README.md ou pela tecla H)
"""

import sys
import time

import glfw
import numpy as np

import curves
from renderer import Renderizador
from transformacoes import aplicar_transformacao, matriz_window_viewport

# No Windows, com a saída redirecionada (arquivo, pipe), o padrão é cp1252, que não
# tem as setas da ajuda; força UTF-8 para o print não quebrar.
sys.stdout.reconfigure(encoding="utf-8")

LARGURA, ALTURA = 1000, 640

# Cores (RGBA) de cada curva
COR_BEZIER = (1.00, 0.62, 0.20, 1.0)     # laranja
COR_BSPLINE = (0.35, 0.65, 1.00, 1.0)    # azul
COR_CATMULL = (0.35, 0.90, 0.55, 1.0)    # verde
COR_POLIGONO = (0.42, 0.43, 0.48, 1.0)   # polígono de controle
CORES_CASTELJAU = [(0.95, 0.40, 0.40, 1.0), (0.90, 0.80, 0.30, 1.0),
                   (0.60, 0.50, 0.95, 1.0), (0.40, 0.85, 0.85, 1.0)]

RAIO_PEGAR_PX = 12.0       # distância (em pixels) para "pegar" um ponto com o mouse
RAIO_PONTO_PX = 8.0
LARGURA_CURVA_PX = 3.0
FATOR_ZOOM = 1.15
GRAU_MAXIMO = 7

AJUDA = """
=== Editor de curvas splines: controles ===
 Mouse
   Clique esquerdo no vazio ........ adiciona ponto no fim da curva
   Shift + clique esquerdo ......... insere ponto no trecho mais próximo
   Arrastar ponto (esquerdo) ....... move o ponto
   Clique direito no ponto ......... remove o ponto
   Direito + arrastar no vazio ..... pan  (ou Ctrl + arrastar, para trackpad)
   Roda do mouse ................... zoom no ponto sob o cursor
 Teclado
   1 / 2 / 3 ....................... mostra/oculta Bézier / B-Spline / Catmull-Rom
   P ............................... mostra/oculta o polígono de controle
   D ............................... mostra/oculta a construção de De Casteljau
   [  ]  ........................... diminui / aumenta o grau da B-Spline
   -  = (ou - e + do teclado numérico) diminui / aumenta a tensão da Catmull-Rom
   Z / X ........................... zoom in / out (no centro)
   V ............................... volta à vista inicial
   Espaço .......................... pausa / retoma o ponto animado t
   ←  → ............................ move t manualmente (com a animação pausada)
   R ............................... restaura os pontos de exemplo
   C ............................... apaga todos os pontos
   H ............................... mostra esta ajuda no terminal
   Esc ............................. sai
"""


def pontos_de_exemplo():
    # coordenadas do MUNDO (y para cima)
    return [[150, 190], [260, 460], [420, 480], [520, 170], [700, 140], [820, 420]]


class EditorSplines:
    def __init__(self):
        self.pontos = pontos_de_exemplo()
        self.mostrar = {"bezier": True, "bspline": True, "catmull": True}
        self.mostrar_poligono = True
        self.mostrar_casteljau = False
        self.grau = 3
        self.tensao = 0.0
        self.t = 0.0
        self.animando = True

        self.arrastando = None        # índice do ponto sendo arrastado
        self.sob_mouse = None         # índice do ponto sob o cursor
        self.panning = False
        self.ultimo_mouse = (0.0, 0.0)

        # A window do mundo é guardada como centro + escala (pixels por unidade).
        # Assim o zoom nunca deforma: a razão de aspecto é sempre a da viewport.
        self.centro = np.array([LARGURA / 2, ALTURA / 2])
        self.escala = 1.0

        self.curvas = {}
        self.sujo = True
        self.janela = None
        self.render = None
        self._ultimo_titulo = ""

    # ============================================================ janela
    def criar_janela(self, visivel=True):
        if not glfw.init():
            raise RuntimeError("Falha ao inicializar o GLFW")
        glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
        glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
        glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
        if sys.platform == "darwin":                    # obrigatório no macOS
            glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, glfw.TRUE)
        glfw.window_hint(glfw.SAMPLES, 4)
        glfw.window_hint(glfw.VISIBLE, visivel)
        self.janela = glfw.create_window(LARGURA, ALTURA, "Editor de curvas splines", None, None)
        if not self.janela:
            glfw.terminate()
            raise RuntimeError("Falha ao criar a janela (é preciso OpenGL 3.3)")
        glfw.make_context_current(self.janela)
        glfw.swap_interval(1)
        glfw.set_framebuffer_size_callback(self.janela, self.redimensionar)
        glfw.set_mouse_button_callback(self.janela, self.ao_clicar)
        glfw.set_cursor_pos_callback(self.janela, self.ao_mover_mouse)
        glfw.set_scroll_callback(self.janela, self.ao_rolar)
        glfw.set_key_callback(self.janela, self.ao_teclar)
        glfw.set_char_callback(self.janela, self.ao_digitar)
        self.redimensionar(self.janela, *glfw.get_framebuffer_size(self.janela))
        self.render = Renderizador()

    @staticmethod
    def redimensionar(janela, largura, altura):
        """glViewport recebe o tamanho em PIXELS do framebuffer (em Retina, maior que a janela)."""
        from OpenGL.GL import glViewport
        glViewport(0, 0, largura, altura)

    # =================================================== window <-> viewport
    def viewport(self):
        """Viewport em pixels da JANELA, com y para cima (origem no canto inferior esquerdo)."""
        w, h = glfw.get_window_size(self.janela)
        return (0.0, 0.0, float(max(w, 1)), float(max(h, 1)))

    def window_mundo(self):
        """Retângulo do mundo visível, derivado do centro e da escala."""
        _, _, w, h = self.viewport()
        meio_w, meio_h = w / 2 / self.escala, h / 2 / self.escala
        cx, cy = self.centro
        return (cx - meio_w, cy - meio_h, cx + meio_w, cy + meio_h)

    def mundo_para_tela(self):
        return matriz_window_viewport(self.window_mundo(), self.viewport())

    def tela_para_mundo(self, x, y):
        """Picking: aplica a INVERSA da matriz window->viewport ao ponto do mouse."""
        inversa = np.linalg.inv(self.mundo_para_tela())
        return aplicar_transformacao([(x, y)], inversa)[0]

    def mouse_em_pixels(self):
        """O GLFW mede y de cima para baixo; a viewport tem y para cima."""
        x, y = glfw.get_cursor_pos(self.janela)
        _, _, _, h = self.viewport()
        return x, h - y

    def zoom(self, fator, x_tela=None, y_tela=None):
        """Muda só a window. Com (x, y), o ponto do mundo sob o cursor fica parado."""
        if x_tela is None:
            self.escala = float(np.clip(self.escala * fator, 0.05, 40.0))
            return
        antes = self.tela_para_mundo(x_tela, y_tela)
        self.escala = float(np.clip(self.escala * fator, 0.05, 40.0))
        depois = self.tela_para_mundo(x_tela, y_tela)
        self.centro += antes - depois

    # ========================================================== utilidades
    def pegar(self, x_tela, y_tela):
        """Índice do ponto de controle sob o cursor (teste feito em pixels), ou None."""
        if not self.pontos:
            return None
        na_tela = aplicar_transformacao(self.pontos, self.mundo_para_tela())
        d = np.hypot(na_tela[:, 0] - x_tela, na_tela[:, 1] - y_tela)
        i = int(np.argmin(d))
        return i if d[i] <= RAIO_PEGAR_PX else None

    def segmento_mais_proximo(self, q):
        """Índice i do segmento (P_i, P_i+1) do polígono de controle mais próximo de q."""
        p = np.asarray(self.pontos, dtype=np.float64)
        melhor, melhor_d = len(p) - 1, np.inf
        for i in range(len(p) - 1):
            a, ab = p[i], p[i + 1] - p[i]
            s = np.clip(np.dot(q - a, ab) / max(np.dot(ab, ab), 1e-9), 0.0, 1.0)
            d = np.linalg.norm(a + s * ab - q)
            if d < melhor_d:
                melhor, melhor_d = i, d
        return melhor

    def recalcular(self):
        """Recalcula as curvas só quando algo mudou (pontos, grau ou tensão)."""
        p = self.pontos
        ok = len(p) >= 2
        self.curvas = {
            "bezier": curves.bezier(p) if ok else None,
            "bspline": curves.bspline(p, self.grau) if ok else None,
            "catmull": curves.catmull_rom(p, self.tensao) if ok else None,
        }
        self.sujo = False

    def atualizar_titulo(self):
        n = len(self.pontos)
        grau = curves.bspline_effective_degree(n, self.grau) if n >= 2 else self.grau
        on = lambda k: "on" if self.mostrar[k] else "off"
        titulo = (f"Splines | pontos: {n} | [1] Bézier grau {max(n - 1, 0)}: {on('bezier')} | "
                  f"[2] B-Spline grau {grau}: {on('bspline')} | "
                  f"[3] Catmull-Rom tensão {self.tensao:.1f}: {on('catmull')} | "
                  f"t = {self.t:.2f} | zoom {self.escala * 100:.0f}% | H = ajuda")
        if titulo != self._ultimo_titulo:
            glfw.set_window_title(self.janela, titulo)
            self._ultimo_titulo = titulo

    # ============================================================= eventos
    def ao_clicar(self, janela, botao, acao, mods):
        x, y = self.mouse_em_pixels()
        self.ultimo_mouse = (x, y)
        esquerdo, direito = glfw.MOUSE_BUTTON_LEFT, glfw.MOUSE_BUTTON_RIGHT

        if acao == glfw.RELEASE:
            self.arrastando = None
            self.panning = False
            return

        if botao == esquerdo and mods & (glfw.MOD_CONTROL | glfw.MOD_ALT):
            self.panning = True                          # pan para trackpad
        elif botao == esquerdo:
            i = self.pegar(x, y)
            q = self.tela_para_mundo(x, y)
            if i is not None:
                self.arrastando = i
            elif mods & glfw.MOD_SHIFT and len(self.pontos) >= 2:
                seg = self.segmento_mais_proximo(q)
                self.pontos.insert(seg + 1, list(q))
                self.arrastando = seg + 1
                self.sujo = True
            else:
                self.pontos.append(list(q))
                self.arrastando = len(self.pontos) - 1
                self.sujo = True
        elif botao == direito:
            i = self.pegar(x, y)
            if i is not None:
                self.pontos.pop(i)
                self.sob_mouse = None
                self.sujo = True
            else:
                self.panning = True

    def ao_mover_mouse(self, janela, _x, _y):
        x, y = self.mouse_em_pixels()
        if self.arrastando is not None:
            self.pontos[self.arrastando] = list(self.tela_para_mundo(x, y))
            self.sujo = True
        elif self.panning:
            # deslocamento do mouse em pixels -> unidades do mundo (divide pela escala)
            dx, dy = x - self.ultimo_mouse[0], y - self.ultimo_mouse[1]
            self.centro -= np.array([dx, dy]) / self.escala
        else:
            self.sob_mouse = self.pegar(x, y)
        self.ultimo_mouse = (x, y)

    def ao_rolar(self, janela, _dx, dy):
        if dy == 0:
            return
        x, y = self.mouse_em_pixels()
        self.zoom(FATOR_ZOOM if dy > 0 else 1 / FATOR_ZOOM, x, y)

    def ao_digitar(self, janela, codigo):
        """Teclas de símbolo ([ ] - = +) são lidas pelo CARACTERE digitado, não
        pela posição física da tecla. Assim funcionam em qualquer layout de
        teclado (no ABNT2, os colchetes ficam em lugares diferentes do teclado
        americano, que é a referência das constantes glfw.KEY_*)."""
        c = chr(codigo)
        if c == "[":
            self.grau = max(1, self.grau - 1)
        elif c == "]":
            self.grau = min(GRAU_MAXIMO, self.grau + 1)
        elif c == "-":
            self.tensao = round(max(-1.0, self.tensao - 0.1), 1)
        elif c in "=+":
            self.tensao = round(min(1.0, self.tensao + 0.1), 1)
        else:
            return
        self.sujo = True
        n = len(self.pontos)
        efetivo = curves.bspline_effective_degree(n, self.grau) if n >= 2 else self.grau
        aviso = f" (com {n} pontos, o grau efetivo fica limitado a {efetivo})" if efetivo != self.grau else ""
        print(f"B-Spline: grau {self.grau}{aviso} | Catmull-Rom: tensão {self.tensao:.1f}")

    def ao_teclar(self, janela, tecla, scancode, acao, mods):
        if acao not in (glfw.PRESS, glfw.REPEAT):
            return
        if tecla == glfw.KEY_ESCAPE:
            glfw.set_window_should_close(janela, True)
        elif tecla in (glfw.KEY_1, glfw.KEY_KP_1):
            self.mostrar["bezier"] = not self.mostrar["bezier"]
        elif tecla in (glfw.KEY_2, glfw.KEY_KP_2):
            self.mostrar["bspline"] = not self.mostrar["bspline"]
        elif tecla in (glfw.KEY_3, glfw.KEY_KP_3):
            self.mostrar["catmull"] = not self.mostrar["catmull"]
        elif tecla == glfw.KEY_P:
            self.mostrar_poligono = not self.mostrar_poligono
        elif tecla == glfw.KEY_D:
            self.mostrar_casteljau = not self.mostrar_casteljau
        elif tecla == glfw.KEY_Z:
            self.zoom(FATOR_ZOOM)
        elif tecla == glfw.KEY_X:
            self.zoom(1 / FATOR_ZOOM)
        elif tecla == glfw.KEY_V:
            self.centro = np.array([LARGURA / 2, ALTURA / 2])
            self.escala = 1.0
        elif tecla == glfw.KEY_SPACE:
            self.animando = not self.animando
        elif tecla == glfw.KEY_LEFT:
            self.t = max(0.0, self.t - 0.01)
        elif tecla == glfw.KEY_RIGHT:
            self.t = min(1.0, self.t + 0.01)
        elif tecla == glfw.KEY_R:
            self.pontos = pontos_de_exemplo()
            self.sujo = True
        elif tecla == glfw.KEY_C:
            self.pontos = []
            self.arrastando = self.sob_mouse = None
            self.sujo = True
        elif tecla == glfw.KEY_H:
            print(AJUDA)

    # ============================================================= desenho
    def desenhar(self):
        # janela minimizada: o framebuffer fica 0x0 e a matriz mundo -> framebuffer
        # não tem inversa; não há nada a desenhar nesse quadro
        fb_w, fb_h = glfw.get_framebuffer_size(self.janela)
        if fb_w == 0 or fb_h == 0:
            return
        if self.sujo:
            self.recalcular()
        r = self.render
        vp = self.viewport()

        # mundo -> pixels da janela (Aula 04)  e  pixels -> NDC [-1, 1]
        mundo_para_tela = self.mundo_para_tela()
        tela_para_ndc = matriz_window_viewport(vp, (-1.0, -1.0, 1.0, 1.0))
        r.iniciar_quadro(tela_para_ndc @ mundo_para_tela, self.escala)

        # fundo: o fragment shader precisa do caminho pixel do FRAMEBUFFER -> mundo
        mundo_para_fb = matriz_window_viewport(self.window_mundo(), (0, 0, fb_w, fb_h))
        r.desenhar_fundo(np.linalg.inv(mundo_para_fb), self.escala * fb_w / vp[2],
                         (fb_w, fb_h))

        if self.mostrar_poligono and len(self.pontos) >= 2:
            r.desenhar_polilinha(self.pontos, COR_POLIGONO, 1.5)

        if self.mostrar_casteljau and len(self.pontos) >= 3:
            niveis = curves.de_casteljau_levels(self.pontos, self.t)
            for k, nivel in enumerate(niveis[1:-1]):
                cor = CORES_CASTELJAU[k % len(CORES_CASTELJAU)]
                r.desenhar_polilinha(nivel, cor, 1.5)
                r.desenhar_pontos(nivel, [3.5] * len(nivel), [cor] * len(nivel), cor)

        marcadores, cores_marcadores = [], []
        for chave, cor in (("bspline", COR_BSPLINE), ("catmull", COR_CATMULL),
                           ("bezier", COR_BEZIER)):
            curva = self.curvas.get(chave)
            if self.mostrar[chave] and curva is not None:
                r.desenhar_polilinha(curva, cor, LARGURA_CURVA_PX)
                # as amostras são uniformes em t, então o índice dá o ponto da curva em t
                marcadores.append(curva[int(round(self.t * (len(curva) - 1)))])
                cores_marcadores.append(cor)
        r.desenhar_pontos(marcadores, [5.5] * len(marcadores), cores_marcadores,
                          (1.0, 1.0, 1.0, 0.9))

        if self.pontos:
            raios, cores = [], []
            for i in range(len(self.pontos)):
                destaque = i in (self.sob_mouse, self.arrastando)
                raios.append(RAIO_PONTO_PX * (1.35 if destaque else 1.0))
                cores.append((1.0, 0.85, 0.3, 1.0) if destaque else (0.95, 0.95, 0.97, 1.0))
            r.desenhar_pontos(self.pontos, raios, cores, (0.15, 0.15, 0.2, 1.0))

    def passo(self, dt):
        if self.animando:
            self.t = (self.t + dt * 0.15) % 1.0

    # ======================================================= laço principal
    def executar(self):
        self.criar_janela()                 # 1. inicialização
        print(AJUDA)
        anterior = time.perf_counter()
        while not glfw.window_should_close(self.janela):   # 2. laço (todo quadro)
            agora = time.perf_counter()
            self.passo(agora - anterior)
            anterior = agora
            self.desenhar()
            self.atualizar_titulo()
            glfw.swap_buffers(self.janela)
            glfw.poll_events()
        self.render.apagar()                # 3. encerramento: apagar DEPOIS do laço
        glfw.terminate()


if __name__ == "__main__":
    try:
        EditorSplines().executar()
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
