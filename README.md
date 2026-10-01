# ⚡ AI-Stack — Ecosistema de IA local, orquestado

[![Build Windows Installer](https://github.com/sebadevlife-cmd/ai-stack/actions/workflows/build.yml/badge.svg)](../../actions)
[![Release](https://img.shields.io/github/v/release/sebadevlife-cmd/ai-stack)](../../releases)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-blue)](#-requisitos-del-sistema)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**AI-Stack** convierte cualquier PC con Windows en un **ecosistema de IA agéntica 100 % local** con un solo instalador: motor de inferencia (Ollama + nanbeige), entorno de agentes de código (DeepSeek Harness), framework multi-agente (Hermes) y acceso remoto seguro por VPN (Tailscale) — todo orquestado desde un Dashboard visual con códigos QR para usarlo desde el móvil.

> 🔒 **Privacidad por diseño:** el modelo y tus datos nunca salen de tu máquina. Sin API keys de terceros, sin cuotas, sin nube.

---

## 📑 Índice

- [Finalidad del desarrollo](#-finalidad-del-desarrollo)
- [Funcionalidades](#-funcionalidades)
- [Qué incluye](#-qu%C3%A9-incluye)
- [Requisitos del sistema](#-requisitos-del-sistema)
- [Arquitectura](#-arquitectura)
- [Instalación](#-instalaci%C3%B3n)
- [Uso](#-uso)
- [Estructura del repositorio](#-estructura-del-repositorio)
- [Build desde código fuente](#-build-desde-c%C3%B3digo-fuente-desarrollador)
- [CI/CD](#-cicd-github-actions)
- [Configuración avanzada](#%EF%B8%8F-configuraci%C3%B3n-avanzada)
- [Seguridad](#-modelo-de-seguridad)
- [Solución de problemas](#-resoluci%C3%B3n-de-problemas)
- [Desinstalación](#-desinstalaci%C3%B3n)

---

## 🎯 Finalidad del desarrollo

**Problema:** montar un ecosistema de IA agéntica local exige empalmar media
docena de tecnologías (Ollama, Node.js, paquetes npm, repos de agentes, VPN,
reglas de firewall). Es lento, propenso a errores y fuera del alcance de un
usuario no técnico… y suele acabar delegando los datos en la nube.

**Objetivo:** pasar de cero a un stack de IA local completo **con un solo
instalador y un clic**, cumpliendo 5 principios:

1. **Privacidad total** — modelo (nanbeige 3B cuantizado) y datos 100 % en tu máquina.
2. **Cero fricción** — instalación silenciosa de dependencias, descarga automática de pesos, configuración inyectada; todo idempotente y reintentable.
3. **Ecosistema agéntico completo** — DeepSeek Harness + Hermes sobre el mismo motor local.
4. **Acceso remoto seguro** — QR + VPN de Tailscale; los puertos jamás se exponen a Internet.
5. **Robusto por diseño** — salud en tiempo real, botón de reparación por servicio, logs, autoarranque invisible.

**A quién sirve:** equipos que manejan datos sensibles (clínicos, legales,
código propio), desarrolladores que quieren un laboratorio agéntico personal,
y entornos sin salida a Internet o con política de datos estricta.

## ✨ Funcionalidades

| | Funcionalidad | Detalle |
|---|---|---|
| 🤖 | **Motor de inferencia automático** | Detecta/instala Ollama (winget), espera el puerto 11434, genera el `Modelfile` y descarga `Nanbeige4-3B-Thinking (Q4_K_M GGUF)` desde Hugging Face; precarga los pesos en RAM (`keep_alive`) |
| 🕸️ | **DeepSeek Harness servido** | `@deepseek-ai/dsh web` en el puerto 3080, con provider local `http://127.0.0.1:11434/v1` inyectado en `~/.dsh/config.json` + `OLLAMA_API_KEY` en credenciales |
| 🧩 | **Hermes multi-agente** | Clona/instala tu distribución (git o pip configurable), escribe `.env` estricto (`LLM_PROVIDER=openai`, `BASE_URL=…11434/v1`, `MODEL_NAME=nanbeige`) y lo levanta en su puerto |
| 🌐 | **Acceso remoto por VPN** | Instala Tailscale, gestiona el login en navegador, captura la IP `100.x.y.z` y abre los puertos **solo** para el rango CGNAT de Tailscale (`100.64.0.0/10`) |
| 📱 | **Códigos QR** | Genera 2 QR (DeepSeek y Hermes) con la IP de Tailscale: escanea y usa desde el móvil |
| 📊 | **Dashboard en tiempo real** | Indicadores ● verde/rojo de los 4 servicios (refresco cada 5 s), log integrado, botón de **Reparar** por servicio y **Instalar/Reparar todo** |
| 🔁 | **Idempotencia total** | Re-ejecutar instalador o reparaciones nunca duplica reglas de firewall, entradas de provider ni scripts de arranque |
| 🛡️ | **Auto-elevación inteligente** | Las reglas de firewall se crean como admin en la instalación; si faltan en runtime, el app pide UAC solo para eso |
| 🌙 | **Autoarranque invisible** | `.bat` + `.vbs` oculto en `shell:startup` levanta todo el stack sin ventanas de consola y abre el Dashboard |
| 🧰 | **CLI headless** | `--install`, `--startup`, `--ensure-autostart`, `--version` para automatización y despliegues masivos |
| 📦 | **Empaquetado híbrido** | PyInstaller one-dir (sin monolitos) + winget para terceros + Inno Setup (instalador firmable de ~15 MB) |

## 📦 Qué incluye

**El instalador (`AI-Stack-Setup-1.0.0.exe`, ~15 MB) despliega:**

| Componente | Ruta | Función |
|---|---|---|
| Dashboard `AI-Stack-Dashboard.exe` | `C:\Program Files\AI-Stack` | Centro de control (GUI, no necesita Python) |
| `firewall-rules.ps1` | `C:\Program Files\AI-Stack` | Reglas Tailscale-only (create/remove, idempotente) |
| Accesos directos | Escritorio + Menú Inicio | Lanzar el Dashboard |
| Tarea de autoarranque | `shell:startup` (opcional) | `.bat` + `.vbs` ocultos |

**En la primera ejecución, el orquestador instala por su cuenta** (vía winget,
con tu permiso implícito al usar el app):

- [Ollama](https://ollama.com) — motor de inferencia
- Modelo **nanbeige** — GGUF `Edge-Quant/Nanbeige4-3B-Thinking-2511-Q4_K_M-GGUF` (~2-3 GB, una vez)
- [Node.js LTS](https://nodejs.org) — necesario para DeepSeek Harness
- [Tailscale](https://tailscale.com) — VPN de acceso remoto
- [Git](https://git-scm.com) — para clonar Hermes

**Datos que crea en tiempo de ejecución** (`%LOCALAPPDATA%\AI-Stack`):
logs (`logs\`), códigos QR (`qr\`), Modelfile, clon de Hermes, `state.json`.

## 🖥️ Requisitos del sistema

| Requisito | Mínimo | Recomendado |
|---|---|---|
| SO | Windows 10 x64 | Windows 11 x64 |
| RAM | 8 GB | 16 GB (modelo + agentes en paralelo) |
| Disco | 10 GB libres | 20 GB SSD |
| GPU | No requerida (CPU inference) | Cualquier GPU compatible con Ollama acelera mucho |
| Internet | Necesario solo durante la instalación y el login de Tailscale | — |
| Permisos | Administrador durante la instalación (firewall + Program Files) | Uso diario sin elevación |

## 🏗️ Arquitectura

```
                 ┌──────────────────────────────────────────────┐
                 │            AI-Stack Dashboard (GUI)          │
                 │  estados ● / QR / botones / log en vivo      │
                 └───────────────┬──────────────────────────────┘
                                 │ orquesta (subprocesos ocultos)
      ┌──────────────┬───────────┼───────────────┬──────────────┐
      ▼              ▼           ▼               ▼              ▼
┌───────────┐ ┌───────────┐ ┌─────────┐ ┌──────────────┐ ┌────────────┐
│  Ollama   │ │ nanbeige  │ │ DSH web │ │    Hermes    │ │ Tailscale  │
│ :11434    │ │ (Modelfile│ │ :3080   │ │ :8000 (.env) │ │ 100.x.y.z  │
│ (winget)  │ │  +create) │ │ (npx)   │ │ (git/pip)    │ │ (winget)   │
└─────┬─────┘ └───────────┘ └────┬────┘ └──────┬───────┘ └─────┬──────┘
      │    http://127.0.0.1:11434/v1  ◄─────────┘                │
      └────────────── modelo local nanbeige ─────┘               │
                             Firewall: inbound 3080/8000 ← 100.64.0.0/10 ONLY
                             QR: http://100.x.y.z:3080 · http://100.x.y.z:8000
```

| Archivo | Módulo | Responsabilidad |
|---|---|---|
| `core/process.py` | — | Subprocesos endurecidos (nunca lanzan excepciones), sondeos TCP/HTTP, refresco de PATH |
| `core/status.py` | E | Sondas de salud de los 4 servicios |
| `installer.py` | A+B | winget (Ollama/Node/Tailscale/Git), Modelfile + `ollama create`, provider DSH, Hermes |
| `network.py` | C | `tailscale login`, IP `100.x`, firewall idempotente (auto-UAC), códigos QR |
| `orchestrator.py` | D | Arranque secuencial, autostart oculto, pipeline con prerrequisitos |
| `ui.py` | E | Dashboard CustomTkinter (worker threads + cola) |
| `main.py` | — | CLI: `(gui)`, `--install`, `--startup`, `--ensure-autostart` |
| `config.py` | — | Constantes + overrides de usuario por JSON |

## 🚀 Instalación

### Opción A · Instalador (usuarios finales) ⭐

1. Descarga **`AI-Stack-Setup-1.0.0.exe`** desde [Releases](../../releases/latest).
2. Doble clic → *Siguiente* → *Instalar* (pide permisos de administrador).
3. Marca o desmarca las opciones (acceso directo Escritorio, autoarranque).
4. Al terminar se abre el **Dashboard** y él solo instala y levanta todo.
5. Único gesto manual: **iniciar sesión en Tailscale** cuando se abra el navegador.

> ⏱️ La primera ejecución tarda **10-40 min** según conexión (descarga del modelo multi-GB). Las siguientes: instantáneas.

### Opción B · Desde el código (desarrolladores)

```bat
git clone https://github.com/sebadevlife-cmd/ai-stack.git
cd ai-stack
build\build.bat
:: → dist\AI-Stack-Setup-1.0.0.exe listo en un clic
```

Prerrequisitos de build: Python ≥ 3.10 en PATH + [Inno Setup 6](https://jrsoftware.org/isdl.php).

### Opción C · Sin instalar (portable)

```bat
git clone https://github.com/sebadevlife-cmd/ai-stack.git
cd ai-stack
pip install -r requirements.txt
python src\main.py          :: abre el Dashboard
python src\main.py --install --no-ui   :: instalación headless
```

## 📖 Uso

### El Dashboard

| Elemento | Qué hace |
|---|---|
| ● **Indicadores** (Ollama, DSH, Hermes, Tailscale) | Verde = servicio sano; rojo = parado; ámbar = falta configurar. Refresco cada 5 s |
| **Reparar** (por fila) | Vuelve a intentar instalar/levantar ese servicio sin tocar el resto |
| **Abrir UI de DeepSeek** | Abre `http://100.x.y.z:3080` (o localhost si no hay VPN) en tu navegador |
| **Abrir UI de Hermes** | Igual para el puerto de Hermes |
| **Instalar / Reparar todo** | Pipeline completo con prerrequisitos (lo mismo que `--install`) |
| **Activar autoarranque** | Escribe los scripts ocultos en `shell:startup` |
| **Códigos QR** | Escanéalos con el móvil (con Tailscale activo) para abrir cada UI |
| **Log** | Salida en vivo de todo lo que hace el orquestador |

> 💡 **Primera ejecución**: si es la primera vez, el Dashboard lanza solo la instalación completa. Si algo queda en rojo, pulsa su botón **Reparar** — todo es reintentable sin romper nada.

### Acceso desde el móvil

1. Instala **Tailscale** en el móvil e inicia sesión con la **misma cuenta** que en el PC.
2. Escanea los QR del Dashboard (o teclea `http://100.x.y.z:3080`).
3. Listo: DeepSeek y Hermes desde el sofá, sin exponer nada a Internet.

### Modos de la línea de comandos

```pwsh
AI-Stack-Dashboard.exe                # Dashboard (auto-repara al arrancar)
AI-Stack-Dashboard.exe --install      # instalación headless + Dashboard
AI-Stack-Dashboard.exe --install --no-ui   # headless puro (CI / despliegues)
AI-Stack-Dashboard.exe --startup      # levanta el stack y sale (login autostart)
AI-Stack-Dashboard.exe --ensure-autostart  # solo escribe los scripts de autostart
AI-Stack-Dashboard.exe --version
```

### Qué hay detrás del primer arranque

1. `winget install --silent` de lo que falte (Ollama, Node, Tailscale, Git)
2. `Modelfile` → `ollama create nanbeige` (descarga del GGUF) → `POST /api/generate` con `keep_alive` (pesos en RAM)
3. Provider `local-ollama` inyectado en `~/.dsh/config.json` y `OLLAMA_API_KEY=ollama` en `~/.dsh/.credentials.yaml` (formato `refs:` nativo de DSH)
4. Hermes: clone + `.env` + dependencias (marcador `.aistack-deps-installed` evita reinstalar)
5. `tailscale login` → navegador → poll de la IP `100.x.y.z`
6. Reglas de firewall + QR + scripts de autostart
7. `state.json` registra el resultado de cada paso

## 📁 Estructura del repositorio

```
ai-stack/
├── src/                      # código fuente Python
│   ├── main.py               #   entry point (GUI / --install / --startup)
│   ├── config.py             #   constantes + overrides por config.json
│   ├── installer.py          #   Módulos A+B (instalación idempotente)
│   ├── network.py            #   Módulo C (Tailscale/firewall/QR)
│   ├── orchestrator.py       #   Módulo D (ciclo de vida + autostart)
│   ├── ui.py                 #   Módulo E (Dashboard CustomTkinter)
│   └── core/
│       ├── process.py        #   subprocesos endurecidos + sondeos
│       └── status.py         #   sondas de salud
├── build/
│   ├── build.bat             # build de un clic (PyInstaller → ISCC)
│   ├── pyinstaller.spec      # bundle one-dir
│   ├── installer.iss         # instalador maestro Inno Setup (admin)
│   └── firewall-rules.ps1    # reglas Tailscale-only (install/remove)
├── assets/
│   ├── icon.ico              # icono del exe + instalador
│   └── icon.png
├── .github/workflows/build.yml  # CI: compila y publica en Releases
├── requirements.txt          # customtkinter, pillow, qrcode[pil]
├── LICENSE                   # MIT
└── README.md
```

## 🛠️ Build desde código fuente (desarrollador)

**Prerrequisitos:** Python ≥ 3.10 en PATH, [Inno Setup 6](https://jrsoftware.org/isdl.php), git.

```bat
build\build.bat
```

El script: crea `.venv` → instala dependencias → **PyInstaller** one-dir (`dist\AI-Stack-Dashboard\`) → **ISCC** (`build\installer.iss`) → **`dist\AI-Stack-Setup-1.0.0.exe`**.

Estrategia de empaquetado híbrida:

| Capa | Herramienta | Motivo |
|---|---|---|
| Lógica propia | PyInstaller (one-dir) | Sin binarios gigantes; lzma2 del instalador comprime la carpeta |
| Dependencias de terceros | winget en runtime | Siempre versión vigente; el instalador no engorda |
| Instalador final | Inno Setup (`PrivilegesRequired=admin`) | Shortcuts, firewall, elevación, desinstalador limpio |

## 🔄 CI/CD (GitHub Actions)

`.github/workflows/build.yml` se dispara en cada push y en tags `v*`:

```pwsh
git add . && git commit -m "cambios" && git push   # CI valida el build completo
git tag v1.0.1 && git push origin v1.0.1           # → Release automática con el .exe
```

Cada push compila el instalador entero en un runner limpio de Windows: si algo
se rompe, te enteras en Actions **antes** de que lo descubra un usuario.

## ⚙️ Configuración avanzada

Archivo: `%LOCALAPPDATA%\AI-Stack\config.json` (se crea vacío; sobrevive a actualizaciones):

```json
{
  "HERMES_REPO_URL": "https://github.com/tu-org/tu-hermes.git",
  "HERMES_PIP_PACKAGE": "",
  "HERMES_PORT": 8000,
  "HERMES_START_CMD": ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"],
  "DSH_PORT": 3080,
  "NANBEIGE_GGUF_FILE": "Nanbeige4-3B-Thinking-2511-Q4_K_M.gguf",
  "MODEL_KEEP_ALIVE": "60m"
}
```

| Clave | Por defecto | Notas |
|---|---|---|
| `HERMES_REPO_URL` | *(vacío = deshabilitado)* | clon `--depth 1`; deps: `requirements.txt` → pip, `package.json` → npm |
| `HERMES_PIP_PACKAGE` | *(vacío)* | alternativa pip al clonado git |
| `HERMES_START_CMD` | auto-detectado | orden de arranque exacta si la automática no encaja |
| `HERMES_PORT` / `DSH_PORT` | `8000` / `3080` | también ajustan firewall, URLs y QR |
| `NANBEIGE_GGUF_FILE` | véase `config.py` | si upstream renombra el blob en Hugging Face |
| `MODEL_KEEP_ALIVE` | `60m` | cuánto tiempo mantiene Ollama los pesos en RAM |

> ⚠️ Si cambias puertos, actualiza también `build\firewall-rules.ps1` y los `#define` de `build\installer.iss`.

**System prompt global del modelo:** edita `%LOCALAPPDATA%\AI-Stack\Modelfile.nanbeige` y añade una línea `SYSTEM "…"`; luego *Reparar → Ollama* en el Dashboard. Todos los clientes (DSH, Hermes) heredarán la personalidad.

## 🔒 Modelo de seguridad

- Puertos 3080/8000 abiertos **solo** para `100.64.0.0/10` (peers de Tailscale) — ni LAN ni Internet pueden alcanzarlos.
- El acceso remoto exige estar autenticado en tu cola de Tailscale.
- El instalador requiere admin solo para Program Files + firewall; el orquestador corre como usuario normal (auto-elevación UAC únicamente si faltan reglas).
- Desinstalar elimina reglas de firewall y scripts de autostart (el `.ps1` distingue `-Remove`).
- Sin telemetría, sin cuentas externas (salvo la cola de Tailscale que tú controlas).

## 🧰 Resolución de problemas

| Síntoma | Causa / solución |
|---|---|
| "winget is not available" | Instala *App Installer* desde Microsoft Store |
| "installed but not on PATH" (node/ollama) | Cierra sesión y vuelve a entrar; pulsa *Reparar* |
| `ollama create` tarda mucho | Normal: descarga multi-GB del GGUF; log en `logs\ai-stack.log` |
| DSH no abre el 3080 a la primera | El primer `npx --yes` descarga el paquete; pulsa *Reparar* otra vez |
| QR muestra `127.0.0.1` | Tailscale sin IP aún → completa el login y *Reparar* en Tailscale |
| Firewall "could not be created" | Acepta el prompt UAC, o ejecuta `C:\Program Files\AI-Stack\firewall-rules.ps1` como admin |
| Hermes "not configured" | Rellena `HERMES_REPO_URL` o `HERMES_PIP_PACKAGE` en `config.json` |
| "skipped - prerequisite failed" | Mira qué paso falló arriba en el log; todo se puede relanzar con *Instalar/Reparar todo* |

## 🗑️ Desinstalación

*Configuración → Aplicaciones → AI-Stack*. El desinstalador borra el programa,
las reglas de firewall propias y el autoarranque. `%LOCALAPPDATA%\AI-Stack`
(modelo descargado incluido) se conserva; bórralo a mano para limpieza total.
Ollama/Node/Tailscale se desinstalan por separado desde Aplicaciones si quieres.

## ❓ FAQ

**¿Necesito GPU?** No; la inferencia CPU funciona (3B cuantizado ≈ 2 GB de RAM). Con GPU compatible va mucho más rápido.

**¿Funciona sin Internet?** Tras la instalación y el login de Tailscale inicial, sí: todo el uso es local. Tailscale permite además funcionamiento 100 % LAN sin cuenta (modo `--authkey`/self-hosted, fuera del alcance de este instalador automático).

**¿Puedo usar otro modelo?** Sí: cambia `NANBEIGE_GGUF_FILE`/repo en `config.json` o simplemente añade modelos con `ollama pull` — DSH y Hermes apuntan al modelo que configurues en cada UI.

**¿Puedo aportar?** PRs bienvenidos: tests, más servicios orquestados, soporte de idiomas en el Dashboard…

## 📜 Licencia

[MIT](LICENSE) · Marcas de terceros pertenecen a sus proyectos (Ollama, DeepSeek, Tailscale, Nous Research).
