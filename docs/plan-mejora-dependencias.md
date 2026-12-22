# Plan de refactorización y adopción de dependencias — CLImer

> **Estado:** Análisis y recomendaciones (sin cambios aplicados al código fuente).  
> **Ruta del proyecto:** `/home/ezer/Code/CLImer`  
> **Entorno detectado:** Python `3.14.10`, sin dependencias externas instaladas (`venv` solo contiene `pip`).  
> **Documentos relacionados:** [plan-implementacion.md](./plan-implementacion.md) | [analisis-cubo-2d.md](./analisis-cubo-2d.md).

---

## 1. Resumen ejecutivo

**Sí**, CLImer se beneficia enormemente de incorporar **pocas dependencias bien elegidas**, principalmente para reemplazar toda la capa manual de `curses` (`windowManager.py` y `digits.py`), que hoy concentra la mayoría de la complejidad, los límites rígidos de tamaño de terminal y los errores visuales.

Al mismo tiempo, **no conviene sobre-ingenierizar** el almacenamiento: para solo dos tablas (`SESSIONS` y `TIMES`), `sqlite3` de la biblioteca estándar (mejorado con `dataclasses` y `pathlib`) es más que suficiente.

### Estructura actual del proyecto

| Archivo | Líneas | Rol actual | Diagnóstico |
| :--- | ---: | :--- | :--- |
| `climer.py` | 13 | Punto de entrada con `curses.wrapper` | Sin argumentos CLI ni manejo de empaquetado |
| `resources/windowManager.py` | 209 | Gestión manual de ventanas `curses`, colores, entrada y renderizado | **Mayor candidato a reemplazo** (rígido, errores de resize y colores) |
| `resources/digits.py` | 21 | Dígitos ASCII gigantes (142 columnas de ancho fijo) | Obliga a terminales muy anchas; reemplazable por widget `Digits` |
| `resources/session.py` | 141 | Bucle principal, inspección/cronómetro, scrambles y control de flujo | Tiene busy-wait al 100% CPU y bugs menores de Python moderno |
| `resources/dbO.py` | 139 | CRUD SQLite y cálculo de `ao5`/`ao12` | No necesita ORM, pero sí corregir bugs SQL y de promedios |
| `resources/unitTests.py` | 10 | Stub vacío de `unittest` | Sin tests reales y con error de sintaxis por cuerpo vacío |

---

## 2. Hallazgos técnicos actuales (contexto antes de refactorizar)

Al revisar el código se detectaron varios problemas concretos que conviene resolver en paralelo con el plan:

1. **Comparaciones con `is not` en enteros** ([session.py](file:///home/ezer/Code/CLImer/resources/session.py#L60), [session.py](file:///home/ezer/Code/CLImer/resources/session.py#L78)): `while d is not 32:` genera advertencias en Python moderno y debe ser `!=`.
2. **Bucle activo (busy-wait) durante inspección y cronómetro** ([session.py](file:///home/ezer/Code/CLImer/resources/session.py#L59-L84)): consulta `time.time()` sin pausa ni `sleep`/eventos, consumiendo CPU innecesaria. Además usa `time.time()` en lugar de `time.monotonic()` o `time.perf_counter()`.
3. **Bugs en base de datos** ([dbO.py](file:///home/ezer/Code/CLImer/resources/dbO.py)):
   - `removeRecord()` (línea 73) usa `DELETE ... ORDER BY ... LIMIT 1`, que falla en compilaciones de SQLite sin `SQLITE_ENABLE_UPDATE_DELETE_LIMIT`.
   - `plusTwo()` (línea 129) y `DNF()` (línea 139) actualizan `WHERE number = ?` **sin filtrar por `session`**, afectando a todas las sesiones con ese número de resolución.
   - `plusTwo()` falla con `TypeError` si el último tiempo es `DNF` (`None`).
   - `DNF()` no valida si la sesión está vacía, no hace `commit()` y no permite revertir un DNF.
   - `getAverages()` (líneas 83–116) reutiliza `ao5List` dentro del bloque de `ao12` (`>= 11` registros), metiendo 12 elementos en `ao5List` y borrando solo 2; el `ao5` queda mal calculado. `average = 1` está hardcodeado.
   - `addSession()` (línea 48) asume bytes (`name.decode("utf-8")`).
4. **Bugs y rigidez de UI en `curses`** ([windowManager.py](file:///home/ezer/Code/CLImer/resources/windowManager.py)):
   - Exige `maxX > 142` o lanza `ValueError('toosmall')` (líneas 33–47).
   - `showLog()` (líneas 66–89) puede exceder la altura fija de la ventana (30 filas con borde → 28 visibles) cuando `deliverDb(self.session, 30)` devuelve 30 registros.
   - `showSessions()` (líneas 95–102) reserva 30 columnas por sesión y se desborda fácilmente.
   - `curses.init_color(1, ...)` (línea 13) sobrescribe el color estándar `1` (rojo) y la rama `else` (líneas 18–20) no define `color_pair(3)`.
   - `drawTime()` (líneas 135–179) no llama a `winTimer.refresh()`.
   - `winStats` se crea (línea 27) pero nunca se usa (y el cálculo de `ao5`/`ao12` no se muestra en pantalla).
   - `ask()` (líneas 105–133) no maneja `Esc`, errores ni validación del nombre de sesión.
5. **Ruta de datos acoplada al código** ([dbO.py](file:///home/ezer/Code/CLImer/resources/dbO.py#L15-L18)): guarda `times.db` dentro de `resources/` en vez del directorio de datos del usuario.
6. **Tests rotos** ([unitTests.py](file:///home/ezer/Code/CLImer/resources/unitTests.py#L4-L9)): clase vacía sin `pass`.

---

## 3. Dependencias recomendadas

### Recomendación principal (mejor equilibrio simplicidad / UI)

| Dependencia | Propósito | Qué reemplaza / aporta | Veredicto |
| :--- | :--- | :--- | :--- |
| **`textual`** *(incluye `rich`)* | Framework TUI completo con layout CSS, eventos, modales y widgets | Reemplaza `windowManager.py`, `digits.py` (`textual.widgets.Digits`), `ask()` (`ModalScreen`), `showLog()` (`DataTable`), `showSessions()` (`Tabs`), `curses.wrapper` y el bucle busy-wait (`set_interval`); permite diseño responsivo sin cerrar en ventanas pequeñas | **Recomendada (core)** |
| **`cubing-algs`** *(sin `[opengl]`)* | Simulación de cubo virtual (`VCube`), parseo de algoritmos y red 2D ASCII/ANSI | Permite mostrar la vista previa 2D del estado tras el *scramble* (ver [analisis-cubo-2d.md](./analisis-cubo-2d.md)) | **Recomendada (vista 2D 3×3)** |
| **`platformdirs`** | Ruta multiplataforma para datos de usuario (ej. `~/.local/share/climer/times.db`) | Reemplaza la concatenación manual en `dbO.getResourcePath()` | **Opcional recomendada** (muy ligera) |
| **`typer`** | CLI con argumentos y subcomandos (`--session`, `--inspection`, `--export`, etc.) | Permite agregar opciones sin boilerplate (alternativa sin deps: `argparse`) | **Opcional** |

### Dependencias de desarrollo

| Dependencia | Propósito |
| :--- | :--- |
| **`pytest`** (+ **`pytest-asyncio`** para `textual`'s `Pilot`) | Tests unitarios de BD/estadísticas y pruebas automatizadas de la interfaz |
| **`ruff`** | Linter y formateador (detectaría de inmediato `is not 32`, variables sin uso, estilo) |

### Alternativas descartadas o secundarias

- **Enfoque más ligero (`rich` + `readchar` o `blessed`)**: viable solo si se busca una CLI minimalista sin interfaz interactiva completa. En un cronómetro con modales, pestañas de sesión, tabla scrollable y atajos de teclado, `textual` reduce bastante más código que `rich` + lectura manual de teclas.
- **SQLAlchemy / SQLModel / ORM**: **no recomendado**. Para 2 tablas simples añade complejidad innecesaria. Conviene mantener `sqlite3` (stdlib) + `dataclasses`.
- **`pyfiglet`**: innecesario si se usa `textual`, porque `textual.widgets.Digits` ya viene incluido, es más nítido y ocupa muchísimo menos ancho que `digits.py`. Solo tendría sentido si no se usa `textual`.
- **Librerías de cubo 2D y scrambles**: el análisis completo (`cubing-algs`, `magiccube`, `rubik-cube`, `pycuber`, `kociemba`, `cubescrambler` y alternativa propia) está detallado en [analisis-cubo-2d.md](./analisis-cubo-2d.md).

> **Nota sobre Python 3.14:** El `venv` usa Python `3.14.10`. Antes de fijar versiones en `pyproject.toml`, verificar la instalación limpia de `textual`, `platformdirs`, `typer`, `pytest` y `ruff` (todas son pure-Python o de soporte activo rápido).

---

## 4. Arquitectura propuesta

```text
CLImer/
├── pyproject.toml              # Metadatos, dependencias y script `climer`
├── docs/
│   └── plan-mejora-dependencias.md
├── src/
│   └── climer/
│       ├── __init__.py
│       ├── __main__.py         # Permite `python -m climer`
│       ├── cli.py              # Entrada CLI (typer o argparse)
│       ├── db.py               # Repositorio SQLite (stdlib) + modelos dataclass
│       ├── stats.py            # Cálculo puro de ao5, ao12, mejor tiempo, media
│       ├── scramble.py         # Generador de scrambles
│       ├── app.py              # App Textual (pantallas, BINDINGS, CSS/tema)
│       ├── app.tcss            # Estilos responsivos (opcional en archivo aparte)
│       └── widgets/            # Modales (nueva sesión / borrar sesión) y paneles
└── tests/
    ├── test_db.py
    ├── test_stats.py
    ├── test_scramble.py
    └── test_app.py             # Tests de UI con app.run_test() de Textual
```

### Equivalencia UI actual → Textual

| UI actual (`curses`) | UI propuesta (`textual`) |
| :--- | :--- |
| `winTimer` + `digits.py` (142 cols) | `Digits` (responsivo, centrado con CSS, colores dinámicos en inspección/+2/DNF) |
| `winScramble` | `Static` con borde/panel y centrado automático |
| `winOptions` (lista de sesiones + atajos) | `Tabs` (o `TabbedContent`) para sesiones + `Footer` automático leyendo `BINDINGS` |
| `winLog` (máx. 28 filas sin scroll) | `DataTable` con scroll, columnas (`#`, Tiempo, Penalización, `ao5`, `ao12`, Scramble) |
| `winStats` (sin usar) | Panel lateral/superior con `ao5`, `ao12`, mejor tiempo y media de sesión |
| `ask('add')` / `ask('removeSession')` | `ModalScreen` con `Input` / botones y cancelación con `Esc` |
| Parpadeo de fondo en `drawTime()` | Clases CSS (`-warning`, `-plus-two`, `-dnf`, `-running`) activadas por estado reactivo |

---

## 5. Siguiente paso

El plan paso a paso por fases (Fase 0 a Fase 3), criterios de éxito y riesgos está separado en [plan-implementacion.md](./plan-implementacion.md).
