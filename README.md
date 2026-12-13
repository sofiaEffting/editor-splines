# Editor interativo de curvas splines

Sofia Effting · Bacharelado em Ciência da Computação · IFC Campus Blumenau

Projeto final de Computação Gráfica (CCB0941, Atividade 04) e implementação do Projeto de Pesquisa (CCB0943).

## Tema

Aplicação 2D em OpenGL moderno para desenhar e manipular curvas por meio de pontos de controle, comparando em tempo real três tipos de spline: **Bézier**, **B-Spline** e **Catmull-Rom**. O usuário adiciona, remove e move pontos de controle e vê na hora como cada curva reage.

## O que foi implementado

**Curvas (`curves.py`)**

- **Bézier** de grau *n − 1*, avaliada pelo algoritmo de De Casteljau. A tecla D mostra a construção geométrica (os polígonos intermediários) para o valor atual de *t*.
- **B-Spline** com vetor de nós uniforme aberto (*clamped*), avaliada pelo algoritmo de De Boor. O grau vai de 1 a 7. Com poucos pontos, o grau efetivo cai para *n − 1*, e nesse caso a curva coincide com a Bézier.
- **Catmull-Rom** na forma cardinal, com tensão ajustável (tensão 0 = Catmull-Rom clássica). Passa por todos os pontos. Nas pontas é usado um ponto fantasma por reflexão (P₋₁ = 2P₀ − P₁).
- Um ponto animado em *t* percorre as três curvas juntas, para comparar a parametrização.

**Edição e visualização (`main.py`, `transformacoes.py`)**

- Adicionar, inserir entre dois pontos, mover e remover pontos de controle.
- Coordenadas do **mundo** separadas dos pixels da janela. Uma matriz **window → viewport** 3×3 (coordenadas homogêneas, composta por translação · escala · translação) leva o mundo para a tela.
- **Picking** pela **inversa** dessa matriz: o clique do mouse é convertido para o mundo antes de criar ou mover um ponto.
- **Zoom** (no centro ou no ponto sob o cursor) e **pan** mexem só na window. A window é guardada como centro + escala, então o zoom preserva a razão de aspecto.

**Renderização em OpenGL 3.3 core (`renderer.py`, `shaders/`)**

Segue o esqueleto da Aula 05: inicialização (programas, VAOs, VBOs, EBOs), laço de desenho e encerramento que apaga os objetos depois do laço. Só são usados vertex e fragment shaders.

| Programa | O que faz |
|---|---|
| `linha.vert` + `linha.frag` | Cada segmento da curva vira um retângulo (2 triângulos) montado na CPU com numpy e desenhado com VBO + EBO e `glDrawElements`. O atributo `aLado` (−1 numa borda, +1 na outra) chega **interpolado** ao fragment shader, que calcula a distância ao eixo da linha e suaviza a borda (antialiasing). Cor e espessura são **uniforms**. |
| `ponto.vert` + `ponto.frag` | Cada ponto de controle é um quadrado com coordenadas locais em [−1, 1]. O fragment shader recorta um círculo com contorno e descarta o resto (`discard`). Cor e raio vêm por **atributo**, para desenhar todos os pontos numa única draw call. |
| `fundo.vert` + `fundo.frag` | Retângulo que cobre a tela. O fragment shader converte `gl_FragCoord` para o mundo com a **inversa** da matriz (uniform `mat3`) e desenha a grade, que acompanha o zoom e o pan. |

O vertex shader recebe a matriz **mundo → NDC** como `uniform mat3`, que é a composição da window → viewport com a viewport → NDC (a mesma função `matriz_window_viewport`, aplicada à viewport e ao quadrado [−1, 1]²). Os endereços dos uniforms são buscados uma vez, com aviso no terminal se algum vier −1.

| Curva | Cor | Passa pelos pontos? | Controle local? |
|---|---|---|---|
| Bézier | laranja | só no primeiro e no último | não: mover um ponto altera a curva inteira |
| B-Spline | azul | só no primeiro e no último (nós *clamped*) | sim: cada ponto afeta grau + 1 trechos |
| Catmull-Rom | verde | sim, em todos | sim: cada ponto afeta até 4 trechos |

## Como executar

Requisitos: Python 3.9 ou mais recente e OpenGL 3.3 (no macOS o contexto já é pedido com `OPENGL_FORWARD_COMPAT`). As bibliotecas são as mesmas da Aula 05: `glfw`, `PyOpenGL` e `numpy`.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Controles

**Mouse**

| Ação | Efeito |
|---|---|
| Clique esquerdo no vazio | adiciona um ponto no fim da curva |
| Shift + clique esquerdo | insere um ponto no trecho mais próximo do polígono de controle |
| Arrastar um ponto | move o ponto |
| Clique direito em um ponto | remove o ponto |
| Botão direito + arrastar no vazio | pan (ou Ctrl + arrastar, em trackpad) |
| Roda do mouse | zoom no ponto sob o cursor |

**Teclado**

| Tecla | Efeito |
|---|---|
| 1 / 2 / 3 | mostra ou oculta Bézier / B-Spline / Catmull-Rom |
| P | mostra ou oculta o polígono de controle |
| D | mostra ou oculta a construção de De Casteljau |
| [ e ] | diminui / aumenta o grau da B-Spline |
| − e = (ou − e + do teclado numérico) | diminui / aumenta a tensão da Catmull-Rom |
| Z / X | zoom in / out no centro |
| V | volta à vista inicial |
| Espaço | pausa ou retoma o ponto animado *t* |
| ← e → | move *t* manualmente (com a animação pausada) |
| R | restaura os pontos de exemplo |
| C | apaga todos os pontos |
| H | mostra a ajuda no terminal |
| Esc | sai |

O estado atual (pontos, grau, tensão, *t* e zoom) aparece no título da janela.

## Estrutura

```
main.py            janela GLFW, eventos, window <-> viewport, zoom/pan, laço principal
transformacoes.py  matrizes 3x3 homogêneas (translação, escala, window -> viewport)
curves.py          cálculo das curvas (De Casteljau, De Boor, Hermite/cardinal)
renderer.py        shaders, VAOs/VBOs/EBOs e chamadas de desenho
shaders/           vertex e fragment shaders GLSL 3.30
requirements.txt   glfw, PyOpenGL, numpy
```

## Declaração de uso de LLM

<!-- Preencher: qual ferramenta foi usada e para quê. -->
