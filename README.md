# CLImer

**CLImer** es un temporizador de cubo de Rubik (y otros rompecabezas) para terminal, escrito en Python con [Textual](https://textual.textualize.io/).

Incluye cronómetro con inspección de 15 segundos, penalizaciones `+2`/`DNF`, estadísticas (`ao5`, `ao12`, mejor tiempo, peor tiempo y media), sesiones múltiples, historial de tiempos, vista previa 2D del cubo tras el *scramble*, un cubo Rubik 3D animado en Braille/ASCII junto al logotipo y una interfaz responsiva que se adapta a terminales grandes o muy pequeñas sin cerrarse.

> Proyecto original de Jean-Luc Chamaa.

## Requisitos

- Python `>= 3.11`
- Terminal con soporte de color (se recomienda una fuente con glifos Unicode)
- Para detectar la suelta de `Space`, CLImer activa el protocolo de teclado Kitty; conviene usar una terminal compatible (foot, kitty, Ghostty, WezTerm o Alacritty reciente)

## Instalación

```bash
python -m venv venv
source venv/bin/activate

# Uso normal
pip install .

# Desarrollo (incluye pytest, pytest-asyncio y ruff)
pip install -e ".[dev]"
```

## Uso

```bash
climer
# o también
python -m climer
```

### Opciones de línea de comandos

| Opción | Descripción | Valor por defecto |
| :--- | :--- | :--- |
| `--session N` | Sesión inicial | `1` |
| `--no-inspection` | Desactiva la inspección de 15 s | — |
| `--inspection-seconds SEGUNDOS` | Duración personalizada de la inspección (puede ser `0`) | `15` |
| `--db-path RUTA` | Ruta personalizada para `times.db` | Directorio de datos del usuario |
| `--version` | Muestra la versión | — |
| `-h`, `--help` | Muestra la ayuda | — |

Ejemplos:

```bash
climer --session 2
climer --no-inspection
climer --inspection-seconds 10 --db-path ~/climer-times.db
```

### Atajos de teclado

| Tecla | Acción |
| :--- | :--- |
| `Space` | Mantener: congela el cronómetro en verde sin registrar tiempos. Soltar: inicia la cuenta regresiva de 15 a 0 o el cronómetro. Durante el cronómetro, pulsar lo detiene y guarda el tiempo |
| `Esc` | Cancelar inspección o cronómetro en marcha |
| `1`–`9` | Cambiar a la sesión correspondiente (o crearla si no existe) |
| `p` | Alternar `+2` en el último tiempo |
| `d` | Alternar `DNF` en el último tiempo |
| `r` | Borrar el último tiempo de la sesión actual |
| `e` | Eliminar la sesión actual (con confirmación) |
| `n` | Crear una nueva sesión |
| `c` | Mostrar / ocultar la vista 2D del cubo |
| `q` | Salir |

Con inspección activa (`--inspection-seconds` mayor que `0`), mantén `Space` para congelar el `15.0` en verde y suéltalo para iniciar la cuenta regresiva de 15 a 0 sin arrancar el cronómetro. Durante la cuenta regresiva, mantén `Space` de nuevo y suéltalo para arrancar el cronómetro.

## Datos y migración

Los tiempos se guardan en una base SQLite (`times.db`) dentro del directorio de datos de usuario (por ejemplo, `~/.local/share/climer/times.db` en Linux).

Si existe una base antigua en `resources/times.db` y aún no hay una en el destino, CLImer la copia y migra automáticamente en el primer arranque. Usa `--db-path` si prefieres indicar otra ubicación.

## Publicación y distribución

Consulta [docs/publicacion.md](docs/publicacion.md) para la guía completa de publicación: PyPI (`uv tool` / `pipx`), AUR/Arch Linux, Ubuntu/Debian (`.deb` y PPA), RPM/COPR, openSUSE OBS, Alpine, Nix y Homebrew.

## Desarrollo

```bash
./venv/bin/ruff check src tests
./venv/bin/pytest -v
```

Estructura del proyecto:

```text
src/climer/
├── __init__.py     # Versión del paquete
├── __main__.py     # Entrada para `python -m climer`
├── cli.py          # Parser de argumentos (argparse) y punto de entrada
├── app.py          # Aplicación TUI principal (ClimerApp)
├── app.tcss        # Estilos y breakpoints responsivos
├── terminal.py     # Driver/parser con soporte de liberación de Space
├── ascii_cube.py   # Cubo Rubik 3D animado en Braille/ASCII (render propio)
├── banner.py       # Logo, cabecera y decoración de la UI
├── modals.py       # Diálogos modales (nueva sesión / confirmación)
├── db.py           # Persistencia SQLite y migración de esquema legado
├── stats.py        # Cálculos puros de promedios y formato
├── scramble.py     # Generador de scrambles 3x3
└── cube_view.py    # Vista 2D del cubo (cubing-algs)
```
