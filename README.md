# 🧠🪱 claude-brain-rot

**Abre Instagram Reels automaticamente cuando Claude Code esta trabajando. Cuando termina, lo cierra.**

Si usas [Claude Code](https://docs.anthropic.com/en/docs/claude-code) y mientras esperas a que termine te quedas mirando la pantalla sin hacer nada... este script es para ti. Detecta cuando Claude esta generando una respuesta y te abre Reels para que aproveches ese tiempo en lo que realmente importa: no hacer absolutamente nada productivo.

```
Claude llama a la API  →  📱 Se abre Instagram Reels
Claude termina         →  😴 Se cierra el browser
Tú                     →  🧠🪱
```

---

## Como detecta que Claude esta trabajando?

No usa CPU (eso genera falsos positivos). En su lugar, inspecciona las **conexiones TCP** del proceso de Claude Code. Cuando Claude esta generando una respuesta, mantiene una conexion `ESTABLISHED` hacia `api.anthropic.com:443`. Cuando esta esperando tu input, esa conexion no existe.

Senal binaria, estable, sin flickering.

---

## Requisitos

- **Python 3.8+** — [descargar](https://python.org) (marca "Add Python to PATH" en Windows)
- **Una cuenta de Instagram**
- **Claude Code** instalado y funcionando

---

## Instalacion

### Windows

```cmd
git clone https://github.com/Andreusolad/claude-brain-rot
cd claude-brain-rot
install.bat
```

### macOS / Linux

```bash
git clone https://github.com/Andreusolad/claude-brain-rot
cd claude-brain-rot
make install
```

El instalador crea un entorno virtual, instala las dependencias, descarga Chromium y genera el archivo `.env`.

Despues de instalar, **edita `.env`** con tu usuario y contrasena de Instagram:

```env
IG_USER=tu_usuario
IG_PASS=tu_contrasena
```

---

## Uso

### Modo normal (cierra Reels cuando Claude termina)

```bash
# Windows
.venv\Scripts\activate && python brain_rot.py

# macOS / Linux
make run
```

### Modo no-close (Reels se queda abierto, muestra un banner cuando Claude termina)

```bash
python brain_rot.py --no-close
```

### Parar

`Ctrl+C` en la terminal. Cierra el browser limpiamente.

---

## Que pasa la primera vez?

1. Se abre una ventana de Chromium con Instagram.
2. Si tienes las credenciales en `.env`, intenta hacer login automaticamente.
3. Si tienes **2FA**, te pedira el codigo — introducelo manualmente en el browser.
4. Si algo falla, simplemente haz login a mano en la ventana que se abrio.

**La sesion se guarda en `~/.brain-rot-session/`.** Despues de la primera vez no vuelve a pedir login.

---

## Configuracion

Todo se configura en el archivo `.env`:

| Variable | Default | Que hace |
|---|---|---|
| `IG_USER` | *(vacio)* | Tu usuario de Instagram (sin @) |
| `IG_PASS` | *(vacio)* | Tu contrasena de Instagram |
| `POLL_INTERVAL` | `1.0` | Cada cuantos segundos comprueba el estado (en segundos) |
| `WINDOW_WIDTH` | `400` | Ancho de la ventana de Reels (px) |
| `WINDOW_HEIGHT` | `800` | Alto de la ventana de Reels (px) |
| `WINDOW_X` | *auto* | Posicion X de la ventana. Si no se define, se centra |
| `WINDOW_Y` | *auto* | Posicion Y de la ventana. Si no se define, se centra |

---

## Desinstalar

```bash
# Windows
uninstall.bat

# macOS / Linux
make uninstall
```

Elimina el entorno virtual y la sesion del browser. Tu `.env` no se borra.

---

## Preguntas frecuentes

**Es seguro? Mis credenciales estan a salvo?**
Las credenciales solo existen en tu archivo `.env` local, que esta en `.gitignore` y nunca se sube a ningun sitio.

**Me puede banear Instagram?**
Usa un browser real (Chromium) con sesion persistente. Es exactamente como si abrieras Chrome tu mismo. El riesgo es minimo.

**Claude esta abierto pero el browser no se abre.**
La deteccion es por conexion de red, no por CPU. El browser solo se abre cuando Claude esta **activamente generando una respuesta** (llamando a la API). Si Claude esta esperando tu input, no hay conexion y no se abre nada.

**El browser se abre y cierra muy rapido.**
Esto no deberia pasar con la deteccion por red. Si ocurre, sube `POLL_INTERVAL` a `2.0` en tu `.env`.

**Tengo 2FA activado en Instagram.**
Haz login manualmente la primera vez. Introduce el codigo en el browser. Despues no lo pedira mas.

**Funciona en Windows?**
Si. Puede requerir ejecutar la terminal como administrador para que `psutil` pueda leer las conexiones de red. Si no tienes admin, usa un fallback automatico via `netstat`.

**Funciona en macOS / Linux?**
Si, sin configuracion adicional.

**Puedo cambiar el tamano o posicion de la ventana?**
Si, con `WINDOW_WIDTH`, `WINDOW_HEIGHT`, `WINDOW_X` y `WINDOW_Y` en `.env`. Si no defines X/Y, se centra automaticamente en tu pantalla.

---

## Como funciona por dentro

```
brain_rot.py
├── find_claude_processes()      # Busca procesos node con claude-code/cli.js
├── is_claude_actively_working() # Inspecciona conexiones TCP a :443
├── BrowserManager               # Playwright Chromium con sesion persistente
│   ├── open_reels()             # Abre Instagram Reels
│   ├── _do_login()              # Login automatico con selectores robustos
│   ├── inject_idle_banner()     # Banner JS cuando Claude termina (--no-close)
│   └── close()                  # Cierre seguro
└── main()                       # Maquina de estados: WAITING → MONITORING → BROWSER_OPEN
```

**Maquina de estados:**

```
[WAITING]      →  proceso detectado        →  [MONITORING]
[MONITORING]   →  conexion API detectada   →  [BROWSER_OPEN]
[BROWSER_OPEN] →  sin conexion (x2)        →  [MONITORING]
[BROWSER_OPEN] →  usuario cierra browser   →  [MONITORING]
[MONITORING]   →  proceso desaparece       →  [WAITING]
```

**Dependencias:** `psutil` (procesos/red), `playwright` (browser), `python-dotenv` (.env), `screeninfo` (resolucion de pantalla).

---

## Contribuir

PRs bienvenidos. Lee [CONTRIBUTING.md](CONTRIBUTING.md) antes.

Regla principal: no tocar la deteccion de red ni la maquina de estados sin leer los comentarios `SEGURIDAD:` en el codigo.

---

## Licencia

[MIT](LICENSE)
