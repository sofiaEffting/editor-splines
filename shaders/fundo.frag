#version 330 core
// Grade quadriculada do MUNDO, calculada pixel a pixel: acompanha o zoom e o pan.
uniform mat3 uPixelParaMundo;   // inversa da matriz mundo -> pixel do framebuffer
uniform float uPixelsPorUnidade;
uniform vec2 uTamanhoFramebuffer;
out vec4 FragColor;

// 1 no meio de uma linha da grade, 0 longe dela (linha de ~1 px)
float linha_grade(vec2 p, float espacamento) {
    vec2 g = abs(fract(p / espacamento - 0.5) - 0.5) * espacamento;   // em unidades do mundo
    float d_px = min(g.x, g.y) * uPixelsPorUnidade;
    return 1.0 - smoothstep(0.0, 1.0, d_px);
}

void main() {
    vec2 mundo = (uPixelParaMundo * vec3(gl_FragCoord.xy, 1.0)).xy;
    vec3 fundo = vec3(0.105, 0.112, 0.135);
    // some com a grade fina quando ela fica densa demais (zoom out)
    float fina = linha_grade(mundo, 25.0) * smoothstep(4.0, 12.0, 25.0 * uPixelsPorUnidade);
    float grossa = linha_grade(mundo, 100.0);
    vec3 cor = fundo + vec3(0.035) * fina + vec3(0.06) * grossa;
    vec2 uv = gl_FragCoord.xy / uTamanhoFramebuffer - 0.5;
    cor *= 1.0 - 0.35 * dot(uv, uv);    // leve vinheta
    FragColor = vec4(cor, 1.0);
}
