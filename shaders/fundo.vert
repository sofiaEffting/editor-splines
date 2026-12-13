#version 330 core
// Um retângulo que cobre a tela inteira (já em NDC, sem matriz).
layout (location = 0) in vec2 aPos;
void main() {
    gl_Position = vec4(aPos, 0.0, 1.0);
}
