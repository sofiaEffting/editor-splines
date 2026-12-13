#version 330 core
in vec2 vLocal;
in float vRaio;
in vec4 vCor;
uniform vec4 uCorAnel;    // cor do contorno, igual para a draw call
out vec4 FragColor;

void main() {
    // o quadrado tem 1 px de folga além do raio, para a borda suave caber
    float d = length(vLocal) * (vRaio + 1.0);   // distância ao centro, em pixels
    float fora = smoothstep(vRaio - 0.5, vRaio + 0.5, d);
    if (fora >= 1.0) discard;
    float anel = smoothstep(vRaio * 0.62 - 0.5, vRaio * 0.62 + 0.5, d);
    vec4 cor = mix(vCor, uCorAnel, anel);
    FragColor = vec4(cor.rgb, cor.a * (1.0 - fora));
}
