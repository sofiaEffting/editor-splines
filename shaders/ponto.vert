#version 330 core
// Pontos de controle: cada ponto chega como um quadrado (VBO + EBO) e o
// fragment shader recorta um círculo dentro dele.
layout (location = 0) in vec2 aPos;    // canto do quadrado, no mundo
layout (location = 1) in vec2 aLocal;  // o mesmo canto em coordenadas locais [-1, 1]
layout (location = 2) in float aRaio;  // raio do círculo em pixels
layout (location = 3) in vec4 aCor;    // cor de preenchimento

uniform mat3 uMundoParaNDC;

out vec2 vLocal;
out float vRaio;
out vec4 vCor;

void main() {
    vec3 p = uMundoParaNDC * vec3(aPos, 1.0);
    gl_Position = vec4(p.xy, 0.0, 1.0);
    vLocal = aLocal;
    vRaio = aRaio;
    vCor = aCor;
}
