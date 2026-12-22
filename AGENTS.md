# AGENTS.md — Reglas del proyecto CLImer

Guía obligatoria para cualquier agente o colaborador que trabaje en este repositorio.

## 1. Reglas de Git y commits

- **PROHIBIDO añadir líneas `Co-Authored-By:`** (ni atribución de IA/coautores) en los mensajes de commit.
- **No hacer commits ni `git push`** salvo que el usuario lo pida explícitamente.
- No modificar el historial publicado (`--force`, rebase destructivo, etc.) ni tocar `upstream` (`jlchamaa/CLImer`); el fork personal del usuario es `origin`.
- No commitear archivos generados ni bases de datos locales (`times.db`, `venv/`, `.pytest_cache/`, `.ruff_cache/`, `dist/`, `*.egg-info/`).

## 2. Reglas de código y arquitectura

- **Entorno Python:** usar siempre el entorno virtual del proyecto (`./venv/bin/python`, `./venv/bin/pytest`, `./venv/bin/ruff`). El proyecto requiere Python `>=3.11` (actualmente probado en `3.14.10`).
- **Dependencias mínimas y claras:**
  - Producción: `textual` (incluye `rich` y `platformdirs`) y `cubing-algs` (sin el extra `[opengl]`).
  - Desarrollo: `pytest`, `pytest-asyncio` y `ruff`.
  - **No introducir ORMs** (SQLAlchemy, etc.): usar `sqlite3` de la biblioteca estándar con `dataclasses` y `sqlite3.Row`.
- **UI responsiva (regla estricta):** la aplicación **nunca debe cerrarse ni lanzar excepciones** si la terminal es pequeña o se redimensiona (incluso a `20×6`). Debe degradar progresivamente los paneles usando los *breakpoints* en `on_resize` definidos en [docs/analisis-cubo-2d.md](docs/analisis-cubo-2d.md).
- **Cronómetro sin busy-wait:** usar siempre `time.perf_counter()` / `time.monotonic()` y `set_interval()` de Textual (nunca `time.time()` ni bucles `while` bloqueantes).
- **Integridad de datos en SQLite:**
  - Filtrar siempre las consultas/actualizaciones por `session` (además de `number`).
  - No usar `DELETE ... ORDER BY ... LIMIT 1` (usar subconsulta con `MAX(number)`).
  - Mantener `raw_time`, `plus_two` y `dnf` separados para poder alternar penalizaciones sin perder el tiempo original.
  - No sobrescribir ni borrar `resources/times.db` ni datos reales del usuario; en tests usar `:memory:` o `tmp_path`.
- **Lógica separada de la UI:** mantener estadísticas (`stats.py`), *scrambles* (`scramble.py`), cubo 2D (`cube_view.py`) y persistencia (`db.py`) puros e independientes de Textual.
- **No tocar código legado en `resources/`** hasta la Fase 3 del plan (una vez validada la paridad funcional).

## 3. Estructura del proyecto

```text
CLImer/
├── AGENTS.md                  # Este archivo (reglas para agentes)
├── pyproject.toml             # Metadatos, dependencias, ruff y pytest
├── docs/
│   ├── plan-mejora-dependencias.md
│   ├── plan-implementacion.md
│   └── analisis-cubo-2d.md
├── src/
│   └── climer/
│       ├── __init__.py
│       ├── __main__.py        # Entrada para `python -m climer`
│       ├── stats.py           # Cálculos puros (ao5, ao12, best, mean) y formato
│       ├── scramble.py        # Generador 3x3 sin movimientos redundantes
│       ├── cube_view.py       # Vista 2D ANSI con cubing-algs (VCube)
│       ├── db.py              # Repositorio SQLite + migración de esquema legado
│       ├── modals.py          # Diálogos modales de Textual
│       ├── app.py             # Aplicación TUI principal (ClimerApp)
│       └── app.tcss           # Estilos y breakpoints responsivos
├── tests/
│   ├── test_stats.py
│   ├── test_scramble.py
│   ├── test_cube_view.py
│   ├── test_db.py
│   └── test_app.py            # Pruebas async con Pilot (incluye ventanas pequeñas)
└── resources/                 # Implementación legacy (curses) pendiente de retiro en Fase 3
```

## 4. Verificación antes de terminar una tarea

```bash
./venv/bin/ruff check src tests
./venv/bin/pytest -v
```

Todo cambio de código debe dejar `ruff check` y `pytest` en verde. Si se agrega una funcionalidad o se cambia un flujo de UI, añadir o actualizar el test correspondiente en `tests/`.

## 5. Comunicación

- Responder en el idioma del usuario (español por defecto en este proyecto).
- Consultar [docs/plan-implementacion.md](docs/plan-implementacion.md) antes de avanzar a la siguiente fase.
