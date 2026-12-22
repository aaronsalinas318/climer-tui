# Análisis: Vista previa 2D del cubo Rubik y manejo de terminal pequeña

> **Estado:** Investigación y propuesta (sin cambios aplicados al código fuente).  
> **Documentos relacionados:** [plan-mejora-dependencias.md](./plan-mejora-dependencias.md) | [plan-implementacion.md](./plan-implementacion.md).

---

## 1. ¿Cómo se representa un cubo Rubik en 2D en terminal?

Para mostrar cómo quedará el cubo después de aplicar el *scramble*, el formato estándar en *speedcubing* (como en csTimer) es la **red desplegada en cruz (2D net)**:

```text
      [ U ]
[ L ] [ F ] [ R ] [ B ]
      [ D ]
```

Para un 3×3 (12 columnas de *stickers* × 9 filas de *stickers*):
- Usando bloques de color con fondo ANSI de 2 caracteres de ancho (por ejemplo `"  "` con color de fondo, para compensar que los caracteres en terminal son ~2 veces más altos que anchos), la red ocupa solo **24×9 caracteres** (o ~30×13 con separaciones/borde).
- Con colores ANSI estándar / *true-color* (blanco `U`, amarillo `D`, verde `F`, azul `B`, naranja `L`, rojo `R`) es legible incluso en una terminal de `80×24`.
- En modo ultra compacto o sin soporte de color, se puede alternar a letras (`W`, `Y`, `G`, `B`, `O`, `R`).

---

## 2. Investigación de librerías existentes en Python

Se evaluaron paquetes en PyPI / GitHub para simular el estado del cubo, generar *scrambles* y/o renderizar en 2D dentro de la terminal.

### Comparativa

| Librería | Qué hace | Salida 2D en terminal | Dependencias / requisitos | Evaluación para CLImer |
| :--- | :--- | :--- | :--- | :--- |
| **[`cubing-algs`](https://pypi.org/project/cubing-algs/)** *(autor: `Fantomas42`)* | Parseo y manipulación de algoritmos (`Algorithm.parse_moves`), simulación de cubo virtual (`VCube`), representación dual (*facelet* de 54 chars compatible con Kociemba + *cubie*) | **Sí, integrada**: renderiza redes ASCII/ANSI en terminal mediante `VCube.show()` (también ofrece SVG y backend opcional `[opengl]` para PNG/GIF/ventana) | Instalación base sin OpenGL (`pip install cubing-algs`) | **Opción más recomendada** para 3×3: cubre simulación, parseo y vista ANSI sin arrastrar `numpy` ni OpenGL |
| **[`magiccube`](https://github.com/trincaog/magiccube)** | Simulación rápida de cubos $N \times N \times N$ ($2\times2$ hasta $100\times100$), rotaciones, estado y *facelets* Kociemba | Salida de texto/layout con `print(cube)` | `numpy`, Python `>= 3.9` | **Buena alternativa** solo si CLImer planea soportar múltiples tamaños ($2\times2$, $4\times4$, $5\times5$...). Si es solo 3×3, `numpy` añade peso innecesario |
| **[`rubik-cube`](https://pypi.org/project/rubik-cube/)** | Simulador y solver 3×3 | Impresión desplegada de texto plano con `print(c)` | Ligera | Más básica y orientada a texto plano (sin ANSI/estilos modernos) |
| **[`pycuber`](https://pypi.org/project/pycuber/)** | Modelado de cubos 3×3 y fórmulas (invertir, espejar, optimizar) | Representación textual básica | Paquete antiguo (Python 2/3) | Menos moderna que `cubing-algs` |
| **[`kociemba`](https://pypi.org/project/kociemba/)** | Solver Two-Phase (C/Python) para resolver un 3×3 en ≤20 movimientos | **No** (no renderiza) | Compilación/extensión C | No aplica para vista previa 2D; solo serviría para un solver futuro |
| **[`cubescrambler`](https://pypi.org/project/cubescrambler/)** | Wrapper del generador de *scrambles* de csTimer (WCA) | **No** (solo genera el texto del *scramble*) | `dukpy` (intérprete JS embebido Duktape, sin Node externo) | Útil únicamente si en el futuro se quieren *scrambles* oficiales estilo WCA para varios puzzles; supera a `pyTwistyScrambler` (que requiere runtime JS externo como Node) |
| **Implementación propia en Python** | Matriz de 54 *facelets* + rotaciones `U/D/L/R/F/B` + renderizado con widgets/estilos de `rich`/`textual` | **Sí**, totalmente integrada al tema CSS de Textual | **Cero** dependencias adicionales | Buena opción si se busca minimizar dependencias al extremo (~60–100 líneas para 3×3), aunque requiere probar bien la orientación de cada giro |

### Proyectos de referencia en terminal

- **[`term-timer`](https://github.com/Fantomas42/term-timer)** (mismo autor que `cubing-algs`): cronómetro Python de *speedcubing* en terminal con *scrambles* WCA ($2\times2$–$7\times7$), estadísticas, soporte Bluetooth de *smart cubes* y entrenador FSRS. Sirve como referencia de diseño y ecosistema, aunque su alcance es mucho mayor que el objetivo simple de CLImer.
- **`rubasciicube` / `RubiksCubeAI`** (GitHub): implementaciones educativas de cubo en terminal con ASCII/ANSI.

---

## 3. Recomendación para CLImer

1. **Opción principal (recomendada):** Usar **`cubing-algs`** (sin el extra `[opengl]`) para parsear el *scramble* (`Algorithm.parse_moves`) y calcular el estado resultante en `VCube`.
   - En la integración con `textual`, evaluar en Fase 0 dos formas de renderizar:
     - **A)** Reutilizar la salida ANSI de `VCube` dentro de un widget `Static` (mediante `Text.from_ansi(...)`, verificando en Fase 0 si el método devuelve `str` o si escribe a `stdout`).
     - **B)** Leer el string de 54 *facelets* de `VCube` y dibujarlo con un pequeño componente propio de `rich`/`textual` (bloques `"  "` con color de fondo). Esto da **control total** sobre el tamaño (modo normal vs. compacto), bordes y colores sin depender del formato exacto de impresión de la librería.
2. **Opción alternativa si se soportan varios tamaños ($2\times2$–$7\times7$):** Evaluar `magiccube` (asumiendo la dependencia de `numpy`) junto con `cubescrambler` para *scrambles* WCA.
3. **Opción cero dependencias extra:** Escribir un módulo `cube_state.py` pequeño solo para 3×3 y cubrir cada movimiento (`U, U', U2, D, ...`) con tests unitarios.

> **Nota sobre compatibilidad con Python `3.14.10`:** Antes de fijar `cubing-algs` en `pyproject.toml`, verificar su instalación en el `venv` actual durante la Fase 0.

---

## 4. Requisito obligatorio: no cerrar nunca la app si la ventana es pequeña

Actualmente [windowManager.py](file:///home/ezer/Code/CLImer/resources/windowManager.py#L33-L47) lanza `ValueError('toosmall')` cuando `maxX <= 142`, cerrando el programa inmediatamente en [climer.py](file:///home/ezer/Code/CLImer/climer.py#L9-L11).

En la nueva versión con **`textual`**, la aplicación **nunca debe cerrarse ni lanzar excepciones** al abrirse en una terminal pequeña o al redimensionarse en tiempo real.

### Estrategia responsiva propuesta (breakpoints)

Implementada mediante el evento `on_resize` de Textual y clases CSS de tamaño:

| Nivel | Tamaño orientativo (cols × filas) | Qué se muestra | Qué se oculta / compacta |
| :--- | :--- | :--- | :--- |
| **Grande** | `>= 100 × 32` | `Digits` grande, *scramble*, cubo 2D completo, `DataTable` historial, panel de estadísticas (`ao5`, `ao12`, best, avg), `Tabs` y `Footer` | Nada |
| **Mediana** | `80–99 × 24–31` | `Digits` (o texto grande centrado), *scramble*, cubo 2D compacto (`24×9`), estadísticas en una fila, historial reducido y `Footer` | Padding/bordes amplios; historial con menos columnas visibles |
| **Pequeña** | `40–79 × 14–23` | Cronómetro en texto en negrita (una línea en lugar de `Digits`), *scramble* con salto de línea, sesión actual y atajos mínimos | Ocultar `DataTable` y cubo 2D por defecto (con aviso breve o toggle con tecla `c`) |
| **Mínima extrema** | `< 40` cols o `< 14` filas | Solo el tiempo actual (centrado/truncado seguro) y un indicador discreto (`+` / `"Agranda para más"` si cabe) | Ocultar todo panel secundario; **prohibido lanzar error o salir** |

### Reglas adicionales de seguridad visual

- Capturar y probar redimensionamientos dinámicos (`on_resize`) sin perder el estado del cronómetro ni el *scramble* actual (incluso si el usuario encoge la terminal **durante** una inspección o resolución).
- Permitir alternar manualmente la vista previa 2D del cubo con un atajo (ej. tecla `c`).
- Incluir en `tests/test_app.py` pruebas automatizadas con `Pilot` en distintos tamaños: `(120, 40)`, `(80, 24)`, `(50, 16)` y `(20, 6)`.
