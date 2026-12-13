#version 330 core
// Linhas grossas: cada segmento chega como um retângulo (2 triângulos) montado
// na CPU. A posição já está em coordenadas do MUNDO.
layout (location = 0) in vec2 aPos;    // slot 0: posição no mundo
layout (location = 1) in float aLado;  // slot 1: -1 numa borda da linha, +1 na outra

uniform mat3 uMundoParaNDC;            // window->viewport composta com viewport->NDC

out float vLado;                       // interpolado: vai de -1 a +1 através da linha

void main() {
    vec3 p = uMundoParaNDC * vec3(aPos, 1.0);   // coordenadas homogêneas 2D
    gl_Position = vec4(p.xy, 0.0, 1.0);
    vLado = aLado;
}
