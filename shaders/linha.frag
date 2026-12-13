#version 330 core
in float vLado;           // já interpolado pelo rasterizador
uniform vec4 uCor;        // igual para toda a draw call
uniform float uLargura;   // espessura da linha em pixels
out vec4 FragColor;

void main() {
    // distância (em pixels) do fragmento até o eixo da linha
    float meia = uLargura * 0.5;
    float d = abs(vLado) * (meia + 1.0);
    // borda suave de ~1 px (antialiasing feito no próprio shader)
    float alfa = 1.0 - smoothstep(meia - 0.5, meia + 0.5, d);
    FragColor = vec4(uCor.rgb, uCor.a * alfa);
}
