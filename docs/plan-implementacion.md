# Plan de implementación por fases — CLImer

> **Estado:** Solo plan (sin cambios aplicados al código fuente).  
> **Documentos relacionados:** [plan-mejora-dependencias.md](./plan-mejora-dependencias.md) (revisión del código, dependencias recomendadas y arquitectura) | [analisis-cubo-2d.md](./analisis-cubo-2d.md) (librerías de cubo 2D y comportamiento en terminales pequeñas).

---

## Fase 0 — Base del proyecto y calidad

- Crear `pyproject.toml` con layout `src/climer/`, script de consola `climer` y grupos de dependencias (`dependencies`: `textual`, y `cubing-algs` si se confirma la vista 2D con librería; `dev`: `pytest`, `pytest-asyncio`, `ruff`).
- Añadir `ruff`, `pytest` (+ `pytest-asyncio`) y verificar compatibilidad de todas las dependencias elegidas con Python `3.14.10` (incluido cómo obtener el render ANSI o los 54 *facelets* de `VCube` en `cubing-algs`).
- Actualizar `.gitignore` para incluir `venv/`, `.pytest_cache/`, `.ruff_cache/`, `dist/`, `*.egg-info/`.
- **Criterio de éxito:** `pip install -e ".[dev]"` funciona y `pytest`/`ruff` ejecutan sin errores de entorno.

## Fase 1 — Extraer y corregir la lógica de negocio (sin tocar la UI todavía)

- Crear `src/climer/stats.py` con funciones puras y probadas para `ao5`, `ao12`, mejor/peor y media (respetando reglas de DNF: 1 DNF se descarta, ≥2 DNFs en `ao5`/`ao12` → DNF).
- Crear `src/climer/scramble.py` extrayendo `createScramble()` (separar claramente la generación de strings del renderizado) y añadir el módulo de estado/vista 2D (`src/climer/cube_view.py`) apoyado en `cubing-algs` (`VCube`) según [analisis-cubo-2d.md](./analisis-cubo-2d.md).
- Refactorizar `resources/dbO.py` → `src/climer/db.py`:
  - Usar `dataclasses` (`Session`, `Solve`), `sqlite3.Row` y `pathlib`.
  - Integrar `platformdirs` para ubicar `times.db` (o `pathlib` + `XDG_DATA_HOME` si se minimizan dependencias), manteniendo migración/fallback si existe `resources/times.db`.
  - Corregir `removeRecord` (subconsulta por `session` y `MAX(number)`).
  - Corregir `plusTwo` y `DNF` (filtrar siempre por `session`, manejar `None`, hacer `commit()`, permitir alternar DNF y recalcular promedios).
  - Eliminar `name.decode("utf-8")` y el valor hardcodeado `average = 1`.
- Escribir `tests/test_stats.py`, `tests/test_scramble.py` y `tests/test_db.py` (usando SQLite en memoria `:memory:`).
- **Criterio de éxito:** toda la lógica de dominio pasa pruebas unitarias sin depender de terminal ni `curses`.

## Fase 2 — Construir la nueva TUI con `textual`

- Crear `src/climer/app.py` (y `src/climer/app.tcss`) usando:
  - `time.monotonic()` / `time.perf_counter()` y `set_interval(1/60, ...)` en lugar del busy-wait.
  - Estados claros: `IDLE` → `INSPECTION` → `RUNNING` (soporte para `+2` al pasarse de 15s, `DNF` al pasarse de 17s y cancelación con `Esc`).
  - `BINDINGS` equivalentes a los actuales: `Space` (iniciar/detener), `1-9` (cambiar sesión), `p` (+2), `d` (DNF), `r` (borrar último tiempo), `e` (borrar sesión), `n` (nueva sesión), `c` (mostrar/ocultar cubo 2D), `q` (salir).
  - `Digits` para el reloj, vista previa 2D del cubo con colores ANSI, `DataTable` para el historial, `Tabs` para sesiones, panel de estadísticas (`ao5`, `ao12`, best, avg) y `Footer` automático.
  - `ModalScreen` para crear y eliminar sesiones con validación de nombre, soporte Unicode y cancelación con `Esc`.
  - **Nunca cerrar en ventanas pequeñas:** implementar los 4 *breakpoints* responsivos en `on_resize` definidos en [analisis-cubo-2d.md](./analisis-cubo-2d.md) (Grande, Mediana, Pequeña y Mínima extrema), degradando el reloj de `Digits` a texto simple y ocultando paneles secundarios sin lanzar `toosmall` ni perder el estado del cronómetro.
- Escribir `tests/test_app.py` usando `app.run_test()` (`Pilot` de Textual), incluyendo pruebas de redimensionamiento en `(120, 40)`, `(80, 24)`, `(50, 16)` y `(20, 6)` para asegurar que nunca falla ni se cierra.
- **Criterio de éxito:** la app arranca y se redimensiona en terminales pequeñas y grandes sin cerrarse, muestra la vista 2D del *scramble*, replica todas las funciones existentes y `tests/test_app.py` valida flujos básicos.

## Fase 3 — Punto de entrada CLI y limpieza

- Agregar `src/climer/cli.py` (con `typer` o `argparse` si se prefiere minimizar dependencias) con opciones útiles: `--session`, `--no-inspection`, `--inspection-seconds`, `--db-path`.
- Retirar los módulos obsoletos (`resources/windowManager.py`, `resources/digits.py`, `resources/session.py`, `resources/dbO.py`, `resources/unitTests.py`) una vez validada la paridad funcional.
- Actualizar `README` (o migrarlo a `README.md`) con instalación, uso y atajos de teclado.
- **Criterio de éxito:** `climer` corre desde cualquier directorio, `ruff check` y `pytest` están en verde.

---

## Riesgos y consideraciones

- **Latencia de teclado en cronómetro:** en terminales no existe evento nativo confiable de "soltar barra espaciadora" (*key-up*), igual que ya pasaba con `curses`. Con `textual` el inicio/parada por pulsación (`Space`) funciona bien y reduce drásticamente el uso de CPU.
- **Migración de `times.db` existente:** si ya hay tiempos guardados en `resources/times.db`, ofrecer migración automática o una opción `--db-path` para no perder datos.
- **Dependencias mínimas:** si se prefiere reducir al mínimo las dependencias externas, omitir `typer` (usar `argparse`) y `platformdirs` (usar `pathlib` + `XDG_DATA_HOME`), dejando únicamente **`textual`** en producción y **`pytest`/`ruff`** en desarrollo.
