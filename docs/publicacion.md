# Publicación y distribución de CLImer

Guía práctica para publicar **CLImer** en PyPI, AUR (Arch Linux), Ubuntu/Debian y otras distribuciones. El objetivo es que cualquier usuario pueda instalar el comando `climer` en su sistema.

Datos del proyecto:

- **Paquete Python:** `climer`
- **Comando instalado:** `climer`
- **Repositorio:** <https://github.com/aaronsalinas318/climer-tui>
- **Licencia:** MIT
- **Backend de construcción:** Hatchling (`pyproject.toml`)
- **Dependencias de ejecución:** `textual` y `cubing-algs`
- **Entrada de consola:** `climer = climer.cli:main`

> [!NOTE]
> `pyproject.toml` declara `requires-python = ">=3.11"`, pero la versión actual de `cubing-algs` requiere Python `>=3.12` y publica *wheels* con extensiones nativas. Para empaquetar y probar usa **Python 3.12 o superior** (en este repositorio se usa Python 3.14). Si necesitas soporte real para 3.11, alinea `pyproject.toml` con tus dependencias antes de publicar.

---

## 1. Estrategia recomendada

No hace falta publicar en todos los canales a la vez. El orden más práctico es:

| Canal | Alcance | Dificultad | Recomendación |
| :--- | :--- | :--- | :--- |
| **PyPI** | Todas las distros con Python | Baja | Primero: base para `pip`, `pipx`, `uv` |
| **Arch Linux / AUR** | Arch, Manjaro, EndeavourOS, CachyOS | Media | Segundo: muy usado en Arch |
| **Ubuntu / Debian (.deb o PPA)** | Ubuntu, Debian, Mint, Pop!_OS | Media | Tercero: `.deb` o PPA |
| **Fedora COPR / RPM** | Fedora, RHEL, Rocky, Alma | Media | Opcional |
| **openSUSE OBS** | openSUSE, SLE | Media | Opcional |
| **Alpine APKBUILD** | Alpine, postmarketOS | Media | Opcional |
| **Nix / Flake** | NixOS y Nix en cualquier distro | Media | Opcional |
| **Homebrew tap** | macOS y Linuxbrew | Baja | Opcional |

Para “todas las distros” la vía universal es **PyPI + `uv tool`/`pipx`**, porque funciona en cualquier sistema con Python 3.12+. Los repositorios nativos (AUR, PPA, COPR, OBS, Alpine, Nix) son extras para integrarse con el gestor de paquetes de cada sistema.

---

## 2. Preparación común antes de publicar

### 2.1. Actualizar versión y etiqueta

La versión está en dos sitios; actualiza ambos:

- `pyproject.toml` → `version = "0.2.0"`
- `src/climer/__init__.py` → `__version__ = "0.2.0"`

Verifica que la app funciona y crea la etiqueta de Git:

```bash
./venv/bin/ruff check src tests
./venv/bin/pytest -q
git status
git tag -a v0.2.0 -m "CLImer 0.2.0"
git push origin master
git push origin v0.2.0
```

Usa el mismo número de versión en todos los canales: `v0.2.0` en Git, `0.2.0` en PyPI y `pkgver=0.2.0` en AUR/APKBUILD, etc.

### 2.2. Construir wheel y sdist

```bash
uv build
```

Genera en `dist/`:

```text
climer-0.2.0-py3-none-any.whl
climer-0.2.0.tar.gz
```

Comprueba el contenido y la metadata:

```bash
unzip -l dist/climer-0.2.0-py3-none-any.whl
uvx twine check dist/*
```

Prueba la instalación en un entorno limpio, sin usar el `venv` del proyecto:

```bash
python3 -m venv /tmp/climer-test
/tmp/climer-test/bin/pip install dist/climer-0.2.0-py3-none-any.whl
/tmp/climer-test/bin/climer --version
/tmp/climer-test/bin/climer --help
rm -rf /tmp/climer-test
```

Comprueba que no se incluyan artefactos locales como `times.db`, `venv/`, `.pytest_cache/` ni `dist/` dentro del paquete.

---

## 3. Canal universal: PyPI

PyPI es la forma más sencilla de llegar a Ubuntu, Debian, Fedora, Arch, openSUSE, Alpine, macOS y Windows sin mantener un paquete por distribución.

### 3.1. Cuenta y token

1. Crea una cuenta en <https://pypi.org/account/register/> y activa 2FA.
2. Comprueba si el nombre `climer` está libre en <https://pypi.org/project/climer/>.
   - Si ya existe, puedes publicar como `climer-tui` manteniendo el comando `climer` (el nombre de distribución y el nombre del ejecutable pueden ser distintos).
3. Crea un API token en <https://pypi.org/manage/account/token/>.
   - Para el primer paquete necesitas un token de cuenta o un *trusted publisher*.
   - Después crea un token limitado al proyecto `climer`.

Guarda el token fuera del repositorio, por ejemplo en `~/.config/pypi/climer-token` con permisos `600`, o expórtalo en la terminal:

```bash
export TWINE_USERNAME=__token__
export TWINE_PASSWORD='pypi-...'
```

### 3.2. Subir a TestPyPI primero

```bash
uv build
uvx twine upload --repository testpypi dist/*
```

Prueba la instalación desde TestPyPI:

```bash
python3 -m venv /tmp/climer-testpypi
/tmp/climer-testpypi/bin/pip install \
  --index-url https://test.pypi.org/simple/ \
  --extra-index-url https://pypi.org/simple/ \
  climer
/tmp/climer-testpypi/bin/climer --version
```

### 3.3. Subir a PyPI

```bash
uv build
uvx twine upload dist/*
```

Verificación:

```bash
curl -s https://pypi.org/pypi/climer/json | head -c 200
```

### 3.4. Instalación para usuarios finales

Con `uv` (recomendado):

```bash
uv tool install climer
climer
```

Con `pipx`:

```bash
pipx install climer
climer
```

Con `pip`:

```bash
python3 -m pip install --user climer
climer
```

Actualizar:

```bash
uv tool upgrade climer
# o
pipx upgrade climer
```

### 3.5. Automatización con GitHub Actions (opcional)

Puedes usar *Trusted Publishing* de PyPI (OIDC) para publicar al crear una etiqueta `v*`. Configura el proyecto en PyPI como *trusted publisher* para tu repositorio y flujo de trabajo, y en GitHub Actions ejecuta:

```yaml
name: publish-pypi

on:
  push:
    tags:
      - "v*"

permissions:
  id-token: write

jobs:
  publish:
    runs-on: ubuntu-latest
    environment: pypi
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - run: uv build
      - uses: pypa/gh-action-pypi-publish@release/v1
```

Revisa siempre las versiones actuales de las acciones antes de activar el flujo.

---

## 4. Arch Linux y AUR

En Arch Linux hay dos niveles:

- **Repositorios oficiales (`extra`):** requiere que un *Trusted User* (TU) adopte el paquete y lo mantenga. No puedes subirlo directamente sin ser TU.
- **AUR:** cualquier usuario con cuenta puede publicar un `PKGBUILD`. Los usuarios lo instalan con `yay`, `paru` o `makepkg`. Para empezar, esta es la vía normal.

> [!IMPORTANT]
> El registro de cuentas nuevas del AUR puede cerrarse temporalmente por mantenimiento o spam. Si está cerrado, no hay forma de crear una cuenta nueva en ese momento: prepara el `PKGBUILD` en tu repo, prueba con `makepkg`, y publícalo cuando reabran el registro o pide a alguien con cuenta que lo suba (figurará como mantenedor esa persona).

### 4.1. Preparar el entorno

En Arch o en un contenedor Arch:

```bash
sudo pacman -S --needed base-devel git openssh
sudo pacman -S --needed python python-build python-installer python-hatchling
```

Comprueba que el nombre no esté ocupado en el AUR:

- <https://aur.archlinux.org/packages?K=climer>

Comprueba las dependencias:

```bash
pacman -Ss python-textual
pacman -Ss python-cubing-algs
```

`python-textual` suele estar en los repositorios oficiales. Es posible que `python-cubing-algs` no exista todavía: en ese caso necesitas empaquetarlo también en el AUR (o usar un paquete ya existente si aparece) antes de publicar `climer`, porque el `PKGBUILD` no debe descargar dependencias de PyPI en tiempo de instalación.

### 4.2. `PKGBUILD` de CLImer

Crea un directorio de trabajo:

```bash
mkdir -p ~/aur/climer
cd ~/aur/climer
```

Guarda este `PKGBUILD` y sustituye el mantenedor, el correo y el checksum:

```bash
# Maintainer: Aaron Salinas <tu-correo@ejemplo.com>
pkgname=climer
pkgver=0.2.0
pkgrel=1
pkgdesc="Temporizador de cubo de Rubik para terminal"
arch=('any')
url="https://github.com/aaronsalinas318/climer-tui"
license=('MIT')
depends=('python' 'python-textual' 'python-cubing-algs')
makedepends=('python-build' 'python-installer' 'python-hatchling')
source=("$pkgname-$pkgver.tar.gz::$url/archive/refs/tags/v$pkgver.tar.gz")
sha256sums=('REEMPLAZAR_CON_SHA256')

build() {
  cd "$srcdir/climer-tui-$pkgver"
  python -m build --wheel --no-isolation
}

package() {
  cd "$srcdir/climer-tui-$pkgver"
  python -m installer -d "$pkgdir" dist/*.whl
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
```

Genera el checksum real (necesita acceso a red para descargar la etiqueta):

```bash
updpkgsums
```

Si aún no has subido la etiqueta `v0.2.0` a GitHub, súbela antes de ejecutar `updpkgsums` o usa el tarball de PyPI como `source`.

Prueba el paquete localmente:

```bash
makepkg -si
climer --version
```

Revisa posibles avisos:

```bash
namcap PKGBUILD
```

`arch=('any')` es correcto porque CLImer es Python puro; `cubing-algs` sí contiene extensiones nativas y debe empaquetarse para la arquitectura correspondiente.

### 4.3. Paquete complementario `python-cubing-algs` (si no existe en Arch/AUR)

Si `python-cubing-algs` no está disponible, crea un paquete AUR separado. La versión actual instalada en el proyecto es `1.0.21`, con licencia GPL-3.0-or-later y extensión nativa. Plantilla orientativa:

```bash
# Maintainer: Aaron Salinas <tu-correo@ejemplo.com>
pkgname=python-cubing-algs
_pkgname=cubing-algs
pkgver=1.0.21
pkgrel=1
pkgdesc="Tools for Rubik's cube algorithm manipulation, analysis, and simulation"
arch=('x86_64' 'aarch64')
url="https://pypi.org/project/cubing-algs/"
license=('GPL-3.0-or-later')
depends=('python')
makedepends=('python-build' 'python-installer' 'python-setuptools' 'python-wheel')
source=("$pkgname-$pkgver.tar.gz::https://files.pythonhosted.org/packages/source/c/cubing-algs/$_pkgname-$pkgver.tar.gz")
sha256sums=('REEMPLAZAR_CON_SHA256')

build() {
  cd "$srcdir/$_pkgname-$pkgver"
  python -m build --wheel --no-isolation
}

package() {
  cd "$srcdir/$_pkgname-$pkgver"
  python -m installer -d "$pkgdir" dist/*.whl
}
```

Revisa el `pyproject.toml` del sdist de `cubing-algs` por si necesita herramientas adicionales de compilación (por ejemplo, `gcc` o `python-devel`). Para publicar este paquete en el AUR seguirás el mismo flujo que con `climer`, pero con el nombre `python-cubing-algs`.

### 4.4. Generar `.SRCINFO` y publicar en el AUR

1. Crea una cuenta en <https://aur.archlinux.org/> y añade tu clave SSH pública en *My Account*.
2. Comprueba que el nombre `climer` esté libre.
3. Genera `.SRCINFO`:

```bash
makepkg --printsrcinfo > .SRCINFO
```

4. Clona el repositorio del AUR y sube los dos archivos:

```bash
git clone ssh://aur@aur.archlinux.org/climer.git
cd climer
cp ../PKGBUILD ../.SRCINFO .
git add PKGBUILD .SRCINFO
git commit -m "Initial import: climer 0.2.0"
git push
```

El repositorio del AUR debe contener únicamente `PKGBUILD` y `.SRCINFO` (y archivos auxiliares permitidos, no binarios ni artefactos de compilación). Si `git clone` se queja de repositorio vacío, es normal en la primera subida.

Comprueba la página del paquete:

- <https://aur.archlinux.org/packages/climer>

Los usuarios lo instalan con:

```bash
yay -S climer
# o
paru -S climer
# o manualmente
git clone https://aur.archlinux.org/climer.git
cd climer
makepkg -si
```

### 4.5. Actualizaciones del AUR

Para cada nueva versión:

1. Cambia `pkgver` en `PKGBUILD` y, si corresponde, reinicia `pkgrel=1`.
2. Ejecuta `updpkgsums`.
3. Regenera `.SRCINFO`.

```bash
makepkg --printsrcinfo > .SRCINFO
git add PKGBUILD .SRCINFO
git commit -m "Update to 0.2.1"
git push
```

No publiques artefactos generados por `makepkg` dentro del repositorio del AUR; el AUR solo guarda las recetas y el código se descarga desde `source=`.

---

## 5. Ubuntu y Debian

### 5.1. Instalación rápida sin empaquetar (recomendada)

En Ubuntu 24.04+, Debian 13+ o cualquier distro con Python 3.12+:

```bash
sudo apt update
sudo apt install -y pipx python3-venv
pipx ensurepath
pipx install climer
climer
```

Con `uv`:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv tool install climer
climer
```

Si Ubuntu tiene una versión antigua de Python (por ejemplo Ubuntu 22.04 con Python 3.10), `uv` puede instalar y usar un Python gestionado sin tocar el Python del sistema:

```bash
uv tool install --python 3.12 climer
```

### 5.2. `.deb` estándar con `dh-python`

Para publicar en los repositorios oficiales de Debian/Ubuntu o en un PPA necesitas un paquete fuente con `debian/`. Requisitos:

- `python3-textual` disponible en los repositorios de la distro o en tu PPA.
- `python3-cubing-algs` empaquetado (no suele estar en Ubuntu; tendrás que empaquetarlo o vendorizarlo en tu PPA).
- Un mantenedor/sponsor en Debian (proceso ITP/RFS) o en Ubuntu (MOTU) para los repos oficiales.

Estructura mínima:

```text
debian/
├── changelog
├── control
├── copyright
└── rules
```

`debian/control` orientativo:

```text
Source: climer
Section: utils
Priority: optional
Maintainer: Aaron Salinas <tu-correo@ejemplo.com>
Build-Depends: debhelper-compat (= 13),
               dh-python,
               python3-all,
               python3-hatchling,
               python3-build,
               python3-installer
Standards-Version: 4.6.2
Homepage: https://github.com/aaronsalinas318/climer-tui
Rules-Requires-Root: no

Package: climer
Architecture: all
Depends: ${python3:Depends},
         ${misc:Depends},
         python3-textual,
         python3-cubing-algs
Description: Temporizador de cubo de Rubik para terminal
 CLImer es un temporizador de speedcubing para terminal escrito en
 Python con Textual. Incluye inspección, penalizaciones, estadísticas,
 sesiones y vista 2D del cubo.
```

`debian/rules`:

```make
#!/usr/bin/make -f

%:
	dh $@ --buildsystem=pybuild
```

Marca `debian/rules` como ejecutable:

```bash
chmod +x debian/rules
```

`sid`/`noble` y fecha en `debian/changelog`:

```bash
dch --create -v 0.2.0-1 --package climer
```

Construir e instalar localmente:

```bash
sudo apt install -y debhelper dh-python python3-all python3-hatchling python3-build python3-installer
dpkg-buildpackage -us -uc -b
sudo apt install ./climer_0.2.0-1_all.deb
climer --version
```

Para un paquete fuente destino PPA:

```bash
dpkg-buildpackage -us -uc -S -sa
```

### 5.3. Publicar en Launchpad PPA

1. Crea cuenta en <https://launchpad.net/> e importa tu clave GPG.
2. Crea tu clave y súbela a Ubuntu keyserver:

```bash
gpg --full-generate-key
gpg --list-secret-keys --keyid-format=long
gpg --keyserver keyserver.ubuntu.com --send-keys TU_KEY_ID
```

3. Instala herramientas:

```bash
sudo apt install -y devscripts dput
```

4. Construye el paquete fuente firmado:

```bash
debuild -S -sa
```

5. Sube el `.changes` a tu PPA:

```bash
dput ppa:aaronsalinas318/ppa climer_0.2.0-1_source.changes
```

6. Espera el build en Launchpad y comprueba los logs. Los usuarios añaden el PPA e instalan:

```bash
sudo add-apt-repository ppa:aaronsalinas318/ppa
sudo apt update
sudo apt install climer
```

> [!TIP]
> Si `python3-cubing-algs` no está en Ubuntu, puedes subir tú mismo un paquete fuente de `python-cubing-algs` a tu PPA o incluir las dependencias en el paquete. Un PPA no puede instalar dependencias desde PyPI directamente; el empaquetado debe declarar dependencias de APT o vendorizar el código.

### 5.4. `.deb` autocontenido con `dh-virtualenv` (alternativa sin deps de Ubuntu)

Si no quieres esperar a que todas las dependencias Python estén en Ubuntu, puedes crear un `.deb` que meta la app y sus dependencias en un virtualenv dentro de `/opt/` usando `dh-virtualenv`:

```bash
sudo apt install -y debhelper dh-virtualenv python3-venv
```

`debian/control`:

```text
Source: climer
Section: utils
Priority: optional
Maintainer: Aaron Salinas <tu-correo@ejemplo.com>
Build-Depends: debhelper-compat (= 13), dh-virtualenv,
Standards-Version: 4.6.2
Homepage: https://github.com/aaronsalinas318/climer-tui

Package: climer
Architecture: any
Depends: ${misc:Depends}, python3
Description: Temporizador de cubo de Rubik para terminal
```

`debian/rules`:

```make
#!/usr/bin/make -f

%:
	dh $@ --with python-virtualenv

override_dh_virtualenv:
	dh_virtualenv --python python3
```

Construir:

```bash
chmod +x debian/rules
dpkg-buildpackage -us -uc -b
sudo apt install ./climer_0.2.0-1_amd64.deb
climer
```

Esta variante es cómoda para distribuir un `.deb` en GitHub Releases, pero para un PPA es preferible declarar dependencias APT o vendorizar *wheels* descargados durante la compilación, ya que los builders de Launchpad no deben depender de descargas arbitrarias en tiempo de build.

---

## 6. Otras distribuciones

### 6.1. Fedora / RHEL / Rocky / Alma (RPM y COPR)

Esqueleto de `climer.spec`:

```spec
Name:           climer
Version:        0.2.0
Release:        1%{?dist}
Summary:        Timer de cubo de Rubik para terminal

License:        MIT
URL:            https://github.com/aaronsalinas318/climer-tui
Source0:        %{url}/archive/refs/tags/v%{version}.tar.gz#/climer-%{version}.tar.gz

BuildArch:      noarch
BuildRequires:  python3-devel
BuildRequires:  pyproject-rpm-macros
BuildRequires:  python3-hatchling
Requires:       python3-textual
Requires:       python3-cubing-algs

%description
CLImer es un temporizador de speedcubing para terminal escrito en Python
con Textual. Incluye inspección, penalizaciones, estadísticas y sesiones.

%prep
%autosetup -n climer-tui-%{version}

%generate_buildrequires
%pyproject_buildrequires

%build
%pyproject_wheel

%install
%pyproject_install
%pyproject_save_files climer

%files -f %{pyproject_files}
%license LICENSE
%doc README.md
```

Construir localmente (Fedora):

```bash
sudo dnf install -y rpm-build rpmdevtools python3-devel pyproject-rpm-macros python3-hatchling
rpmdev-setuptree
spectool -g -R climer.spec
rpmbuild -ba climer.spec
```

Instalar el RPM generado:

```bash
sudo dnf install ~/rpmbuild/RPMS/noarch/climer-0.2.0-1.*.noarch.rpm
```

Publicar en **Fedora COPR**:

```bash
sudo dnf install -y copr-cli
# Crea un API token en https://copr.fedorainfracloud.org/api/
copr-cli create climer --chroot fedora-42-x86_64 --chroot fedora-rawhide-x86_64
copr-cli build climer ~/rpmbuild/SRPMS/climer-0.2.0-1.*.src.rpm
```

Los usuarios instalan con:

```bash
sudo dnf copr enable aaronsalinas318/climer
sudo dnf install climer
```

Para entrar en los repositorios oficiales de Fedora hay que pasar la revisión de paquetes (Review Request + sponsor); COPR es suficiente para empezar.

### 6.2. openSUSE / SLE (OBS)

1. Crea cuenta en <https://build.opensuse.org/> e instala `osc`:

```bash
sudo zypper install osc
osc config https://api.opensuse.org
```

2. Crea el paquete en tu home project:

```bash
mkdir -p ~/obs && cd ~/obs
osc checkout home:TU_USUARIO
cd home:TU_USUARIO
osc mkpac climer
cd climer
```

3. Copia un `climer.spec` adaptado a las macros de Python de openSUSE (`python_build`, `python_install`, `%python_expand`), el tarball de la etiqueta `v0.2.0` y, si quieres automatizar la descarga, un archivo `_service` con `obs_scm`.

4. Añade y sube:

```bash
osc add *
osc commit -m "climer 0.2.0"
```

Para un spec mínimo con las macros de openSUSE, parte de la plantilla de `osc mkpac` o de `python3-hatchling` y usa:

```spec
%{?sle15_python_module_pythons}
Name:           climer
Version:        0.2.0
Release:        0
Summary:        Temporizador de cubo de Rubik para terminal
License:        MIT
URL:            https://github.com/aaronsalinas318/climer-tui
Source:         %{url}/archive/refs/tags/v%{version}.tar.gz#/climer-%{version}.tar.gz
BuildArch:      noarch
BuildRequires:  %{python_module devel}
BuildRequires:  %{python_module hatchling}
BuildRequires:  %{python_module pip}
BuildRequires:  %{python_module wheel}
Requires:       python3-textual
Requires:       python3-cubing-algs

%python_subpackages

%description
CLImer es un temporizador de speedcubing para terminal escrito en Python
con Textual.

%prep
%autosetup -n climer-tui-%{version}

%build
%python_build

%install
%python_install

%files %{python_files}
%license LICENSE
%doc README.md
```

Comprueba el build con `osc build` o desde la web de OBS. Los usuarios añaden el repositorio y ejecutan `sudo zypper install climer`. Para publicar en los repos oficiales de openSUSE/openSUSE Factory hay que solicitar revisión y mantenimiento en el proyecto adecuado.

### 6.3. Alpine Linux (APKBUILD)

Crea un `APKBUILD` siguiendo las convenciones de `abuild`:

```sh
pkgname=climer
pkgver=0.2.0
pkgrel=0
pkgdesc="Temporizador de cubo de Rubik para terminal"
url="https://github.com/aaronsalinas318/climer-tui"
arch="noarch"
license="MIT"
depends="py3-textual py3-cubing-algs"
makedepends="py3-build py3-installer py3-hatchling"
source="$pkgname-$pkgver.tar.gz::$url/archive/refs/tags/v$pkgver.tar.gz"
builddir="$srcdir/climer-tui-$pkgver"

build() {
	cd "$builddir"
	python3 -m build --wheel --no-isolation
}

package() {
	cd "$builddir"
	python3 -m installer -d "$pkgdir" dist/*.whl
	install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
```

Construir y probar localmente:

```bash
abuild -r
```

Para contribuir al repositorio oficial de Alpine (`aports`), envía un *merge request* en <https://gitlab.alpinelinux.org/alpine/aports> (o usa tu overlay/repositorio personal si solo lo quieres distribuir tú). Si `py3-cubing-algs` no está en los repos de Alpine, tendrás que empaquetarlo primero; si no, los usuarios pueden instalarlo con `uv`/`pip` en un entorno virtual como alternativa.

### 6.4. Nix / NixOS

Para un paquete Nix, la forma más práctica es añadir un `flake.nix` al repositorio o publicar una derivación en tu flake:

```nix
{
  description = "CLImer: terminal twisty puzzle timer";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" "x86_64-darwin" "aarch64-darwin" ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in {
      packages = forAllSystems (pkgs: rec {
        climer = pkgs.python3Packages.buildPythonApplication {
          pname = "climer";
          version = "0.2.0";
          pyproject = true;
          src = self;
          build-system = [ pkgs.python3Packages.hatchling ];
          dependencies = with pkgs.python3Packages; [
            textual
            cubing-algs
          ];
          pythonImportsCheck = [ "climer" ];
          meta = with pkgs.lib; {
            description = "Temporizador de cubo de Rubik para terminal";
            homepage = "https://github.com/aaronsalinas318/climer-tui";
            license = licenses.mit;
            mainProgram = "climer";
          };
        };
        default = climer;
      });

      apps = forAllSystems (pkgs: {
        default = {
          type = "app";
          program = "${self.packages.${pkgs.system}.climer}/bin/climer";
        };
      });
    };
}
```

> [!NOTE]
> `cubing-algs` puede no estar en `nixpkgs` o puede necesitar una derivación propia; comprueba `nix search nixpkgs python3Packages.cubing-algs` y, si falta, añádela al flake o empaquétala con `buildPythonPackage`. Para NixOS puedes instalar el flake con `nix profile install github:aaronsalinas318/climer-tui` (una vez añadido `flake.nix`), o proponer el paquete a `nixpkgs` mediante un pull request.

### 6.5. macOS y Linuxbrew (Homebrew)

Crea un repositorio `homebrew-tap` con `Formula/climer.rb`. Para una app Python con dependencias, usa el helper `Language::Python::Virtualenv`:

```ruby
class Climer < Formula
  include Language::Python::Virtualenv

  desc "Temporizador de cubo de Rubik para terminal"
  homepage "https://github.com/aaronsalinas318/climer-tui"
  url "https://files.pythonhosted.org/packages/source/c/climer/climer-0.2.0.tar.gz"
  sha256 "REEMPLAZAR_CON_SHA256"
  license "MIT"

  depends_on "python@3.12"

  resource "textual" do
    url "https://files.pythonhosted.org/packages/source/t/textual/textual-8.2.8.tar.gz"
    sha256 "REEMPLAZAR_CON_SHA256"
  end

  resource "cubing-algs" do
    url "https://files.pythonhosted.org/packages/source/c/cubing-algs/cubing-algs-1.0.21.tar.gz"
    sha256 "REEMPLAZAR_CON_SHA256"
  end

  def install
    virtualenv_install_with_resources
  end

  test do
    assert_match "climer", shell_output("#{bin}/climer --version")
  end
end
```

Genera o actualiza los `resource` con `brew update-python-resources` o la herramienta de Homebrew para Python. Prueba localmente:

```bash
brew install --build-from-source ./Formula/climer.rb
brew test climer
```

Publica el repo `homebrew-tap` en GitHub y los usuarios instalan:

```bash
brew tap aaronsalinas318/tap
brew install climer
```

Para entrar en `homebrew-core` hay que abrir un PR y cumplir las políticas de Homebrew (notabilidad, fórmula sin recursos problemáticos, etc.). Un tap personal es suficiente para empezar.

### 6.6. Otras distribuciones rolling (Void, Gentoo, Solus, etc.)

La vía universal sigue siendo PyPI + `uv`/`pipx`. Si quieres un paquete nativo:

- **Void Linux:** crea una plantilla en `void-packages/srcpkgs/climer/template` y abre un PR; usa `build_style=python3-pep517` o `python3-module` con `python3-hatchling` y `depends="python3-textual python3-cubing-algs"`.
- **Gentoo:** publica un ebuild en un overlay o en el repositorio GURU; usa `distutils-r1` con `PYTHON_COMPAT=( python3_{12,13,14} )`, `BDEPEND="dev-python/hatchling"` y `RDEPEND="dev-python/textual dev-python/cubing-algs"`.
- **Solus:** crea un `package.yml` con `homepage`, `source`, `builddeps` y `rundeps` y envíalo a `getsolus/packages`.
- **Windows/macOS sin Homebrew:** usa `uv tool install climer`, `pipx install climer` o un entorno virtual con Python 3.12+.

---

## 7. Checklist de publicación

Antes de anunciar una versión:

- [ ] Versión actualizada en `pyproject.toml` y `src/climer/__init__.py`.
- [ ] `./venv/bin/ruff check src tests` y `./venv/bin/pytest -q` en verde.
- [ ] `uv build` genera wheel y sdist sin errores.
- [ ] `uvx twine check dist/*` sin errores.
- [ ] Instalación probada en un entorno limpio y `climer --version` funciona.
- [ ] Etiqueta Git `vX.Y.Z` subida a GitHub.
- [ ] Paquete subido a PyPI (y probado antes en TestPyPI si es la primera vez).
- [ ] `PKGBUILD` y `.SRCINFO` actualizados en AUR (`updpkgsums` + `makepkg --printsrcinfo`).
- [ ] Paquete `.deb`/PPA actualizado si se publica en Ubuntu/Debian.
- [ ] RPM/COPR, OBS, Alpine, Nix o Homebrew actualizados si se mantienen.
- [ ] Nota de versión en GitHub Releases con enlaces a PyPI y paquetes nativos.

---

## 8. Problemas frecuentes

### `climer: command not found` después de instalar con `pip`

`pip install --user` instala en `~/.local/bin`, que debe estar en tu `PATH`. Añádelo a tu shell (`~/.bashrc`, `~/.zshrc` o `config.fish`):

```bash
export PATH="$HOME/.local/bin:$PATH"
```

Con `pipx` ejecuta `pipx ensurepath` y abre una terminal nueva. Con `uv` comprueba `uv tool update-shell` o `~/.local/bin`.

### Error al instalar `cubing-algs` en Arch o Ubuntu antiguo

`cubing-algs` declara Python `>=3.12` y contiene extensiones nativas. En Arch usa Python actualizado y compila el paquete con las herramientas de desarrollo; en Ubuntu 22.04 utiliza un Python más reciente (por ejemplo con `uv tool install --python 3.12 climer`) o usa Ubuntu 24.04+.

### El nombre `climer` ya está ocupado en PyPI o AUR

Comprueba primero el nombre. Si está ocupado:

- En PyPI publica como `climer-tui` (o similar); el ejecutable seguirá llamándose `climer` porque lo define `[project.scripts]`.
- En el AUR usa `pkgname=climer-tui` o el nombre disponible, manteniendo el comando `climer` dentro del paquete Python.

### El registro del AUR está cerrado

No se puede crear cuenta mientras esté deshabilitado. Mientras tanto:

1. Publica primero en PyPI.
2. Deja el `PKGBUILD` y `.SRCINFO` en el repositorio de GitHub o en un gist.
3. Vuelve a intentarlo cuando reabran el registro o pide a una persona con cuenta que lo suba.

### El paquete Python no debe incluir datos locales

Asegúrate de que el wheel solo contiene `climer` y su metadata. La base de datos `times.db` es del usuario y se crea en `~/.local/share/climer/times.db` (o en la ruta indicada con `--db-path`); nunca la metas en el paquete ni en Git.
