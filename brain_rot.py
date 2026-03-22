#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🧠🪱 Claude Brain Rot — Herramienta de Anti-Productividad

Monitoriza el proceso de Claude Code y abre Instagram Reels
automáticamente cuando la IA está trabajando. Cierra la ventana
cuando Claude deja de trabajar.

SEGURIDAD:
- NUNCA abrir una nueva instancia del browser si ya hay una abierta.
- La detección usa conexiones TCP a api.anthropic.com, NO CPU.
- NUNCA eliminar el bloque try/finally del lifecycle manager.
- NUNCA hardcodear credenciales. Siempre desde .env via python-dotenv.
- NO tocar la lógica del ProcessMonitor ni del estado ACTIVE/IDLE
  sin actualizar este comentario de seguridad.
"""

import argparse
import os
import sys
import signal
import socket
import subprocess
import time
import platform
from enum import Enum, auto
from pathlib import Path

import psutil
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

# ─────────────────────────────────────────────
# Argumentos de línea de comandos
# ─────────────────────────────────────────────
parser = argparse.ArgumentParser(
    description="Claude Brain Rot -- Abre Reels cuando Claude trabaja"
)
parser.add_argument(
    "--no-close",
    action="store_true",
    dest="no_close",
    help="Mantiene el browser abierto aunque Claude Code termine"
)
args = parser.parse_args()

# ─────────────────────────────────────────────
# Configuración desde .env
# ─────────────────────────────────────────────
load_dotenv()

IG_USER = os.getenv("IG_USER", "")
IG_PASS = os.getenv("IG_PASS", "")
POLL_INTERVAL = float(os.getenv("POLL_INTERVAL", "1.0"))
WINDOW_WIDTH = int(os.getenv("WINDOW_WIDTH", "400"))
WINDOW_HEIGHT = int(os.getenv("WINDOW_HEIGHT", "800"))
WINDOW_X = os.getenv("WINDOW_X", None)
WINDOW_Y = os.getenv("WINDOW_Y", None)

# Directorio para la sesión persistente del browser
BROWSER_SESSION_DIR = os.path.join(Path.home(), ".brain-rot-session")


# ─────────────────────────────────────────────
# Máquina de estados
# ─────────────────────────────────────────────
class State(Enum):
    """
    Estados del monitor:
    - WAITING: Esperando a que Claude Code arranque.
    - MONITORING: Proceso encontrado, midiendo CPU.
    - BROWSER_OPEN: Browser abierto con Instagram Reels.
    """
    WAITING = auto()
    MONITORING = auto()
    BROWSER_OPEN = auto()


# ─────────────────────────────────────────────
# Detección de proceso Claude
# ─────────────────────────────────────────────
def find_claude_processes():
    """
    Busca TODOS los procesos de Claude Code inspeccionando el cmdline.
    Busca especificamente el CLI de claude-code (cli.js) para no
    confundirlo con otros procesos que tengan "claude" en su path
    (ej: playwright/node.exe dentro de la carpeta del proyecto).

    Claude Code puede tener multiples procesos node (launcher, worker,
    subagents). Devolvemos todos para que la deteccion de red pueda
    inspeccionar conexiones en cualquiera de ellos.

    SEGURIDAD: Solo buscar en cmdline. No asumir nombre de proceso.

    Returns:
        list[psutil.Process]: Lista de procesos Claude (puede estar vacia)
    """
    procs = []
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            cmdline = " ".join(proc.info['cmdline'] or [])
            if "claude-code/cli.js" in cmdline or "claude-code\\cli.js" in cmdline:
                procs.append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return procs


# ─────────────────────────────────────────────
# Detección de actividad por conexión de red
# ─────────────────────────────────────────────
ANTHROPIC_DOMAINS = ["anthropic.com", "api.anthropic.com"]
ACTIVE_CONN_STATUSES = {"ESTABLISHED", "SYN_SENT", "SYN_RECV"}


def _check_connections_via_netstat():
    """
    Fallback para Windows sin permisos de admin.
    Usa netstat -n para comprobar si hay conexiones ESTABLISHED al puerto 443.

    Returns:
        bool: True si hay alguna conexión ESTABLISHED al puerto 443
    """
    try:
        result = subprocess.run(
            ["netstat", "-n"],
            capture_output=True, text=True, timeout=5
        )
        for line in result.stdout.splitlines():
            if "ESTABLISHED" in line and ":443" in line:
                return True
    except Exception:
        pass
    return False


def is_claude_actively_working(claude_procs):
    """
    Devuelve True si alguno de los procesos de Claude Code tiene una
    conexion TCP activa hacia api.anthropic.com (esta generando respuesta).
    Devuelve False si esta idle esperando input del usuario.

    Inspecciona todos los procesos Claude Y sus hijos, porque Claude Code
    usa multiples procesos node (launcher, worker, subagents) y la conexion
    a la API puede estar en cualquiera de ellos.

    Args:
        claude_procs: lista de psutil.Process de los procesos Claude

    Returns:
        bool: True si Claude esta activamente trabajando
    """
    # Recoger todos los procesos: cada proceso claude + sus hijos
    all_procs = []
    for proc in claude_procs:
        try:
            all_procs.append(proc)
            all_procs.extend(proc.children(recursive=True))
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    for p in all_procs:
        try:
            connections = p.net_connections(kind="tcp")
        except psutil.AccessDenied:
            # En Windows sin permisos de admin, usar netstat como fallback
            if sys.platform == "win32":
                return _check_connections_via_netstat()
            continue
        except (psutil.NoSuchProcess, psutil.ZombieProcess):
            continue

        for conn in connections:
            if conn.status not in ACTIVE_CONN_STATUSES:
                continue
            if not conn.raddr:
                continue

            # Intentar resolver la IP a hostname
            try:
                hostname = socket.getfqdn(conn.raddr.ip)
                if any(domain in hostname for domain in ANTHROPIC_DOMAINS):
                    return True
            except Exception:
                pass

            # Fallback: conexion ESTABLISHED en puerto 443 desde
            # un proceso claude-code es muy probablemente a Anthropic
            if conn.raddr.port == 443:
                return True

    return False


# ─────────────────────────────────────────────
# Posición de ventana por defecto
# ─────────────────────────────────────────────
def _get_screen_resolution():
    """
    Detecta la resolución real de la pantalla.
    Intenta screeninfo primero, luego tkinter como fallback.

    Returns:
        tuple: (width, height) o None si no se pudo detectar
    """
    # Intentar con screeninfo
    try:
        from screeninfo import get_monitors
        monitor = get_monitors()[0]
        return (monitor.width, monitor.height)
    except Exception:
        pass

    # Fallback con tkinter (viene con Python, no requiere instalación)
    try:
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
        w = root.winfo_screenwidth()
        h = root.winfo_screenheight()
        root.destroy()
        return (w, h)
    except Exception:
        pass

    return None


def get_default_window_position():
    """
    Calcula la posición centrada de la ventana en la pantalla.
    Detecta la resolución real y centra la ventana.
    Si no puede detectar la resolución, usa 1920x1080 como fallback.

    Returns:
        tuple: (x, y) posición de la ventana
    """
    resolution = _get_screen_resolution()
    screen_width, screen_height = resolution if resolution else (1920, 1080)

    x = (screen_width - WINDOW_WIDTH) // 2
    taskbar_height = 48  # Barra de tareas de Windows (~48px)
    y = (screen_height - taskbar_height - WINDOW_HEIGHT) // 2

    # Asegurar que la ventana quede dentro de los límites de la pantalla
    x = max(0, min(x, screen_width - WINDOW_WIDTH))
    y = max(0, min(y, screen_height - WINDOW_HEIGHT))

    return (x, y)


# ─────────────────────────────────────────────
# Gestión del Browser (Playwright Chromium)
# ─────────────────────────────────────────────
class BrowserManager:
    """
    Gestiona la sesión de Chromium con Playwright.
    Usa sesión persistente para no pedir login cada vez.
    
    SEGURIDAD: NUNCA abrir una nueva instancia si ya hay una abierta.
    Siempre verificar self.context antes de actuar.
    """
    
    def __init__(self, playwright_instance):
        self.playwright = playwright_instance
        self.context = None
        self.page = None
    
    def is_open(self):
        """Verifica si el browser está abierto y funcional."""
        try:
            if self.context and not self._is_context_closed():
                # Verificar que la página sigue viva
                if self.page:
                    try:
                        self.page.title()
                        return True
                    except Exception:
                        return False
            return False
        except Exception:
            return False
    
    def _is_context_closed(self):
        """Comprueba si el contexto del browser está cerrado."""
        try:
            # Intentar acceder a las páginas del contexto
            _ = self.context.pages
            return False
        except Exception:
            return True
    
    def open_reels(self):
        """
        Abre Instagram Reels en una ventana vertical centrada en la pantalla.

        SEGURIDAD: Comprueba si ya hay una ventana abierta antes de
        abrir una nueva. NUNCA abre una instancia duplicada.

        Usa sesión persistente con user_data_dir para mantener cookies.
        El login solo se requiere la primera vez.
        """
        # SEGURIDAD: Nunca abrir si ya hay una abierta
        if self.is_open():
            return

        # Detectar resolucion de pantalla y calcular ventana vertical centrada
        resolution = _get_screen_resolution()
        screen_w, screen_h = resolution if resolution else (1920, 1080)

        win_w = WINDOW_WIDTH
        win_h = screen_h  # Toda la altura de la pantalla

        # Centrar horizontalmente
        win_x = (screen_w - win_w) // 2
        win_y = 0

        # Si el usuario definio posicion manual, usarla
        if WINDOW_X is not None:
            win_x = int(WINDOW_X)
        if WINDOW_Y is not None:
            win_y = int(WINDOW_Y)

        # Argumentos de Chromium
        chromium_args = [
            f"--window-size={win_w},{win_h}",
            f"--window-position={win_x},{win_y}",
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
            "--no-default-browser-check",
        ]

        try:
            # Sesión persistente: mantiene cookies de Instagram
            self.context = self.playwright.chromium.launch_persistent_context(
                user_data_dir=BROWSER_SESSION_DIR,
                headless=False,
                args=chromium_args,
                viewport={"width": win_w, "height": win_h},
                locale="es-ES",
                ignore_default_args=["--enable-automation"],
            )
            
            # Usar la primera página disponible o crear una nueva
            if self.context.pages:
                self.page = self.context.pages[0]
            else:
                self.page = self.context.new_page()
            
            # Navegar a Instagram Reels
            self.page.goto("https://www.instagram.com/reels/", wait_until="domcontentloaded", timeout=30000)
            self.page.wait_for_load_state("domcontentloaded")
            time.sleep(2)

            # Manejar login si es necesario
            current_url = self.page.url.lower()

            if "/challenge/" in current_url:
                print("⚠️  Instagram pide verificación manual. Complétala en el browser abierto.")
            elif "login" in current_url or "accounts" in current_url:
                self._do_login()
            else:
                print("🎬 Instagram Reels abierto. ¡A perder el tiempo!")
                
        except Exception as e:
            print(f"⚠️  No se pudo abrir el browser: {e}")
            self.close()
    
    def _do_login(self):
        """
        Ejecuta el login en Instagram usando credenciales del .env.

        SEGURIDAD: Las credenciales vienen del .env via python-dotenv.
        NUNCA están hardcodeadas en el código.
        """
        if not IG_USER or not IG_PASS:
            print("❌ No pude hacer login automático. Hazlo manualmente en el browser y la próxima vez será automático.")
            print("   Necesitas configurar IG_USER y IG_PASS en el archivo .env")
            return

        try:
            # Esperar al formulario con selectores robustos
            username_input = None
            for selector in ['input[name="username"]', 'input[aria-label*="username" i]']:
                try:
                    username_input = self.page.wait_for_selector(selector, timeout=10000)
                    if username_input:
                        break
                except Exception:
                    continue

            if not username_input:
                print("❌ No pude hacer login automático. Hazlo manualmente en el browser y la próxima vez será automático.")
                return

            # Rellenar username
            username_input.fill(IG_USER)

            # Buscar campo de password con selectores robustos
            password_input = None
            for selector in ['input[name="password"]', 'input[aria-label*="password" i]']:
                try:
                    password_input = self.page.wait_for_selector(selector, timeout=5000)
                    if password_input:
                        break
                except Exception:
                    continue

            if not password_input:
                print("❌ No pude hacer login automático. Hazlo manualmente en el browser y la próxima vez será automático.")
                return

            password_input.fill(IG_PASS)

            # Click en submit con selectores robustos
            submit_clicked = False
            for selector in ['button[type="submit"]', 'button:has-text("Log in")']:
                try:
                    btn = self.page.wait_for_selector(selector, timeout=5000)
                    if btn:
                        btn.click()
                        submit_clicked = True
                        break
                except Exception:
                    continue

            if not submit_clicked:
                print("❌ No pude hacer login automático. Hazlo manualmente en el browser y la próxima vez será automático.")
                return

            # Esperar a que la URL cambie y ya no contenga "login"
            try:
                self.page.wait_for_url(lambda url: "login" not in url.lower(), timeout=20000)
            except Exception:
                current_url = self.page.url.lower()
                if "login" in current_url:
                    print("❌ No pude hacer login automático. Hazlo manualmente en el browser y la próxima vez será automático.")
                    return

            current_url = self.page.url.lower()

            if "/challenge/" in current_url:
                print("⚠️  Instagram pide verificación manual (2FA). Complétala en el browser.")
            else:
                # Login exitoso, navegar a Reels
                self.page.goto("https://www.instagram.com/reels/", wait_until="domcontentloaded", timeout=30000)
                print("🎬 Login exitoso. Instagram Reels abierto. ¡A perder el tiempo!")

        except Exception:
            print("❌ No pude hacer login automático. Hazlo manualmente en el browser y la próxima vez será automático.")
    
    def inject_idle_banner(self):
        """
        Inyecta un banner de notificación cuando Claude termina de trabajar.
        No cierra el browser — el usuario puede seguir viendo Reels.
        Re-inyectable: comprueba si ya existe antes de añadirlo.
        """
        if not self.is_open():
            return

        try:
            self.page.evaluate("""() => {
                if (document.getElementById('brain-rot-banner')) return;

                const banner = document.createElement('div');
                banner.id = 'brain-rot-banner';
                banner.innerHTML = `
                    <span style="flex:1">👀 Oye... no quiero interrumpir tu sesión de brain rot, pero Claude ya terminó 🤙 Puedes volver cuando quieras (o no, te entiendo)</span>
                    <button id="brain-rot-banner-close" style="background:none;border:none;color:white;font-size:20px;cursor:pointer;padding:0 0 0 12px;line-height:1;">×</button>
                `;
                banner.style.cssText = `
                    position: fixed; top: 0; left: 0; right: 0; z-index: 2147483647;
                    background: rgba(30, 30, 30, 0.92); color: white;
                    padding: 12px 16px; font-size: 14px; font-family: system-ui, sans-serif;
                    display: flex; align-items: center; justify-content: space-between;
                    transform: translateY(-100%); transition: transform 0.4s ease;
                `;
                document.body.appendChild(banner);

                // Animate in
                requestAnimationFrame(() => {
                    requestAnimationFrame(() => {
                        banner.style.transform = 'translateY(0)';
                    });
                });

                // Close button
                document.getElementById('brain-rot-banner-close').addEventListener('click', () => {
                    banner.style.transform = 'translateY(-100%)';
                    setTimeout(() => banner.remove(), 400);
                });

                // Auto-dismiss after 10 seconds
                setTimeout(() => {
                    const el = document.getElementById('brain-rot-banner');
                    if (el) {
                        el.style.transform = 'translateY(-100%)';
                        setTimeout(() => el.remove(), 400);
                    }
                }, 10000);
            }""")
        except Exception:
            pass

    def remove_idle_banner(self):
        """Quita el banner de notificación si existe."""
        if not self.is_open():
            return

        try:
            self.page.evaluate("""() => {
                const el = document.getElementById('brain-rot-banner');
                if (el) el.remove();
            }""")
        except Exception:
            pass

    def close(self):
        """
        Cierre seguro del browser.

        SEGURIDAD: Este método NUNCA debe lanzar excepciones.
        Siempre resetea el estado interno aunque el cierre falle.
        """
        try:
            if self.context and not self._is_context_closed():
                self.context.close()
        except Exception:
            pass
        finally:
            self.context = None
            self.page = None


# ─────────────────────────────────────────────
# Bucle principal con máquina de estados
# ─────────────────────────────────────────────
def main():
    """
    Punto de entrada principal.

    Máquina de estados:
    [WAITING] → proceso aparece → [MONITORING]
    [MONITORING] → conexión API detectada (1 muestra) → [BROWSER_OPEN]
    [BROWSER_OPEN] → sin conexión API (2 muestras) → [MONITORING]
    [BROWSER_OPEN] → usuario cierra browser → [MONITORING]
    [MONITORING] → proceso desaparece → [WAITING]

    Detección: conexiones TCP activas a api.anthropic.com (puerto 443).
    Señal binaria y estable — no genera flickering como la detección por CPU.

    SEGURIDAD: El bloque try/finally garantiza el cierre limpio
    del browser. NUNCA eliminar este bloque.
    """
    if args.no_close:
        print("🧠🪱 Brain Rot iniciado en modo: NO-CLOSE")
        print("   El browser se mantendrá abierto aunque Claude termine.")
    else:
        print("🧠🪱 Brain Rot iniciado en modo: NORMAL")
        print("   (usa --no-close para mantener el browser abierto al terminar)")
    print(f"   Detección: conexiones TCP a api.anthropic.com")
    print(f"   Intervalo: {POLL_INTERVAL}s | Ventana: {WINDOW_WIDTH}x{WINDOW_HEIGHT}")
    print("   Ctrl+C para salir\n")

    state = State.WAITING
    idle_count = 0        # Contador para histéresis ACTIVE → IDLE
    browser_manager = None
    playwright_instance = None

    # ─── Manejo de señales para cierre limpio ───
    # SEGURIDAD: Capturar SIGINT y SIGTERM para cerrar el browser
    # limpiamente antes de salir. El usuario puede parar con Ctrl+C
    # sin dejar el browser abierto.
    def signal_handler(signum, frame):
        nonlocal browser_manager, playwright_instance
        print("\n\n😴 Señal de salida recibida...")
        if browser_manager:
            browser_manager.close()
        if playwright_instance:
            try:
                playwright_instance.stop()
            except Exception:
                pass
        print("✅ Brain rot detenido. Vuelve a ser productivo.")
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    # SIGTERM no está disponible en Windows
    if platform.system() != "Windows":
        signal.signal(signal.SIGTERM, signal_handler)

    # ─── Iniciar Playwright ───
    pw = sync_playwright().start()
    playwright_instance = pw
    browser_manager = BrowserManager(pw)

    # ─── Bucle principal ───
    # SEGURIDAD: El try/finally es el único garante del cierre limpio.
    # NUNCA eliminar este bloque.
    try:
        while True:
            # ═══ ESTADO: WAITING ═══
            if state == State.WAITING:
                claude_procs = find_claude_processes()

                if claude_procs:
                    pids = ", ".join(str(p.pid) for p in claude_procs)
                    print(f"🔍 Claude Code detectado (PIDs: {pids}). Monitorizando conexiones...")
                    state = State.MONITORING
                    idle_count = 0
                else:
                    print("⏳ Esperando que Claude Code arranque...", end="\r")

            # ═══ ESTADO: MONITORING ═══
            elif state == State.MONITORING:
                claude_procs = find_claude_processes()

                if not claude_procs:
                    print("\n💤 Claude Code se ha cerrado. Volviendo a esperar...")
                    state = State.WAITING
                    idle_count = 0
                    continue

                # Deteccion por red: 1 muestra positiva → ACTIVE
                if is_claude_actively_working(claude_procs):
                    print(f"\n🤖 Claude esta llamando a la API... abriendo Reels")
                    browser_manager.remove_idle_banner()
                    browser_manager.open_reels()
                    state = State.BROWSER_OPEN
                    idle_count = 0

            # ═══ ESTADO: BROWSER_OPEN ═══
            elif state == State.BROWSER_OPEN:
                # Verificar si el usuario cerro el browser manualmente
                if not browser_manager.is_open():
                    print("👋 Cerraste el browser, monitorizando de nuevo")
                    browser_manager.close()  # Limpiar estado interno
                    state = State.MONITORING
                    idle_count = 0
                    continue

                claude_procs = find_claude_processes()

                if not claude_procs:
                    print("\n💤 Claude Code se ha cerrado. Cerrando Reels...")
                    browser_manager.close()
                    state = State.WAITING
                    idle_count = 0
                    continue

                # Deteccion por red: sin conexion durante 2 muestras → IDLE
                if is_claude_actively_working(claude_procs):
                    idle_count = 0
                else:
                    idle_count += 1
                    if idle_count >= 2:
                        if args.no_close:
                            print(f"\n😴 Claude esta esperando tu input... (browser abierto por --no-close)")
                            browser_manager.inject_idle_banner()
                        else:
                            print(f"\n😴 Claude esta esperando tu input... cerrando Reels")
                            browser_manager.close()
                        state = State.MONITORING
                        idle_count = 0

            # Esperar antes de la siguiente iteración
            time.sleep(POLL_INTERVAL)

    # SEGURIDAD: Garantizar cierre limpio SIEMPRE
    finally:
        if browser_manager:
            browser_manager.close()
        if playwright_instance:
            try:
                playwright_instance.stop()
            except Exception:
                pass
        print("\n✅ Brain rot detenido. Vuelve a ser productivo.")


if __name__ == "__main__":
    main()
