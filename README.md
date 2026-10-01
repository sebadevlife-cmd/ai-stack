# ⚡ AI-Stack — Ecosistema de IA local, orquestado

[![Build Windows Installer](https://github.com/sebadevlife-cmd/ai-stack/actions/workflows/build.yml/badge.svg)](../../actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**AI-Stack** es una aplicación standalone para Windows que instala, configura y
orquesta un ecosistema completo de IA **100 % local**:

| Componente | Rol | Puerto |
|---|---|---|
| **Ollama + nanbeige** | Motor de inferencia (GGUF `Edge-Quant/Nanbeige4-3B-Thinking-2511-Q4_K_M-GGUF`) | `11434` |
| **DeepSeek Harness (DSH)** | Entorno web de agentes/código | `3080` |
| **Hermes** | Multi-agente apuntado estrictamente al modelo local | `8000` (config.) |
| **Tailscale** | Acceso remoto seguro (IP `100.x.y.z`) + firewall exclusivo por VPN | — |
| **Dashboard** | Centro de control con estados en tiempo real y códigos QR | GUI |

Todo el tráfico remoto entra **solo** por la red de Tailscale: las reglas de
firewall se crean con `RemoteAddress 100.64.0.0/10`, así que los puertos de
DSH/Hermes nunca quedan expuestos a la LAN ni a Internet.

---

## 🎯 Finalidad del desarrollo

**Problema:** montar un ecosistema de IA agéntica 100 % local (motor de
inferencia + herramientas de agentes + acceso remoto) exige instalar y
empalmar media docena de tecnologías distintas — Ollama, Node.js, paquetes
npm, repos de agentes, VPN, reglas de firewall. Es un proceso lento, propenso
a errores y fuera del alcance de un usuario no técnico… y suele acabar
delegando los datos en servicios de nube.

**Objetivo:** que **cualquier persona con un PC con Windows** pase de cero a
un ecosistema de IA local completo **con un solo instalador y un clic**:

1. **Privacidad total** — el modelo (nanbeige 3B, cuantizado) y los datos
   nunca salen de la máquina; no hay API keys de terceros ni cuotas.
2. **Cero fricción** — detección + instalación silenciosa de dependencias
   (winget), descarga automática de los pesos, configuración inyectada, todo
   idempotente y reintentable desde el Dashboard.
3. **Ecosistema agéntico completo** — DeepSeek Harness (agentes de código) y
   Hermes (multi-agente) orquestados sobre el mismo motor local, sin nube.
4. **Acceso desde cualquier lugar, con seguridad** — el móvil u otro PC se
   conectan escaneando un QR a través de la VPN de Tailscale; los puertos
   jamás quedan abiertos a Internet (firewall acotado a `100.64.0.0/10`).
5. **Robusto por diseño** — indicadores de salud en tiempo real, botón de
   reparación por servicio, logs integrados y autoarranque invisible al
   iniciar Windows.

**A quién sirve:** equipos clínicos/técnicos que necesitan asistentes de IA
sin subir datos sensibles (historiales, documentos, código propio),
desarrolladores que quieren un laboratorio agéntico personal, y cualquier
entorno sin salida a Internet o con política de datos estricta.

---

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
                             Firewall: New-NetFirewallRule … -RemoteAddress 100.64.0.0/10
                             QR: http://100.x.y.z:3080 · http://100.x.y.z:8000
```

Módulos del código (`src/`):

| Archivo | Módulo del pliego | Responsabilidad |
|---|---|---|
| `core/process.py` | — | Subprocesos endurecidos (nunca lanzan excepciones), sondeos TCP/HTTP, refresco de PATH tras `winget` |
| `core/status.py` | E | Sondas de salud de los 4 servicios |
| `installer.py` | A + B | winget (Ollama/Node/Tailscale/Git), Modelfile + `ollama create`, inyección de provider en DSH, clonado de Hermes + `.env` |
| `network.py` | C | `tailscale login/up`, IP `100.x`, reglas de firewall idempotentes (con auto-elevación UAC), códigos QR |
| `orchestrator.py` | D | Arranque secuencial, scripts de autoarranque ocultos (`shell:startup`), pipeline completo con prerrequisitos |
| `ui.py` | E | Dashboard CustomTkinter (hilos worker + cola, nunca se congela) |
| `main.py` | — | CLI: `(gui)`, `--install [--no-ui]`, `--startup`, `--ensure-autostart` |
| `config.py` | — | Constantes + overrides de usuario por JSON |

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
│   ├── pyinstaller.spec      # bundle one-dir (evita monolitos gigantes)
│   └── installer.iss         # instalador maestro Inno Setup (admin)
├── assets/
│   ├── icon.ico              # icono del exe + instalador
│   └── icon.png
├── .github/workflows/build.yml  # CI: compila y publica en GitHub Releases
├── requirements.txt
├── LICENSE                   # MIT
└── README.md
```

---

## 🚀 Build de un clic (desarrollador)

**Prerrequisitos** (máquina de build, no la del usuario final):

1. Python ≥ 3.10 en el `PATH`
2. [Inno Setup 6](https://jrsoftware.org/isdl.php) (`ISCC.exe`)
3. git (para clonar este repo)

```bat
git clone https://github.com/sebadevlife-cmd/ai-stack.git
cd ai-stack
build\build.bat
```

El script:

1. Crea `.venv` e instala `requirements.txt` + PyInstaller
2. Compila con `python -m PyInstaller build\pyinstaller.spec --noconfirm --clean`
   → `dist\AI-Stack-Dashboard\` (one-dir: arranque rápido, sin monolito)
3. Invoca `"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" build\installer.iss`
   → **`dist\AI-Stack-Setup-1.0.0.exe`** listo para publicar

### Estrategia de empaquetado híbrida

| Capa | Herramienta | Motivo |
|---|---|---|
| Lógica propia | **PyInstaller** (one-dir) | Sin binarios gigantes; lzma2 de Inno comprime la carpeta |
| Dependencias de terceros (Ollama, Node, Tailscale, Git) | **winget** en runtime | Siempre versión vigente; el instalador no engorda |
| Instalador final | **Inno Setup** (`PrivilegesRequired=admin`) | Accesos directos, firewall, elevación, desinstalador limpio |

### CI/CD (GitHub Actions)

`.github/workflows/build.yml` se dispara en cada push y en tags `v*`:

```pwsh
# publicar una release:
git tag v1.0.0
git push origin v1.0.0
# → el workflow compila, adjunta AI-Stack-Setup-1.0.0.exe a la Release
```

También puedes descargar el artefacto `AI-Stack-windows-installer` desde la
pestaña *Actions* en builds de `main` o `pull_request`.

---

## 🖥️ Qué hace el instalador / primera ejecución

1. **Inno Setup** (admin): despliega en `C:\Program Files\AI-Stack`, crea
   accesos directos, pre-crea las reglas de firewall (ámbito Tailscale) y
   (opcional) registra el autoarranque.
2. **Primer arranque del Dashboard** (como usuario normal):
   - instala lo que falte vía `winget --silent` (Ollama, Node LTS, Tailscale, git)
   - genera el `Modelfile` → `ollama create nanbeige` (descarga multi-GB de HF)
     → `POST /api/generate` con `keep_alive` para mantenerlo en RAM
   - inyecta el provider `local-ollama` (`http://127.0.0.1:11434/v1`, modelo
     `nanbeige`) en `~/.dsh/config.json` + `OLLAMA_API_KEY` en
     `~/.dsh/.credentials.yaml` (mismo formato `refs:` que escribe el propio DSH)
   - clona/instala Hermes y escribe su `.env`
     (`LLM_PROVIDER=openai`, `BASE_URL=http://127.0.0.1:11434/v1`, `MODEL_NAME=nanbeige`)
   - `tailscale login` → abre el navegador → espera la IP `100.x.y.z`
   - regenera los **QR** y escribe el autoarranque oculto
3. **Siguientes arranques**: el autoarranque (`shell:startup`) levanta Ollama →
   DSH → Hermes sin ventanas de consola y abre el Dashboard.

### Idempotencia (todo es seguro de re-ejecutar)

- `ensure_*` comprueba presencia/salud antes de instalar nada
- reglas de firewall con nombre fijo + guard `Get-NetFirewallRule` (y borradas al desinstalar)
- provider DSH fusionado por `id` (nunca duplica entradas)
- scripts de autoarranque con nombre fijo (se sobreescriben)
- `refs` de credenciales solo se añade si no existe

---

## ⚙️ Configuración de usuario (`%LOCALAPPDATA%\AI-Stack\config.json`)

Hermes no tiene una distribución canónica única, así que se configura aquí
(elige **una** de las dos formas):

```json
{
  "HERMES_REPO_URL": "https://github.com/tu-org/tu-hermes.git",
  "HERMES_PORT": 8000,
  "HERMES_START_CMD": ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"],

  "NANBEIGE_GGUF_FILE": "Nanbeige4-3B-Thinking-2511-Q4_K_M.gguf"
}
```

| Clave | Por defecto | Notas |
|---|---|---|
| `HERMES_REPO_URL` | *(vacío = deshabilitado)* | clonado con `git clone --depth 1`; deps: `requirements.txt` → pip, `package.json` → npm |
| `HERMES_PIP_PACKAGE` | *(vacío)* | alternativa: instalar por pip en vez de git |
| `HERMES_START_CMD` | auto-detectado | orden de arranque exacta si la automática no encaja |
| `HERMES_PORT` / `DSH_PORT` | `8000` / `3080` | también ajustan firewall, URLs y QR |
| `NANBEIGE_GGUF_FILE` | véase `config.py` | si upstream renombra el blob |
| `MODEL_KEEP_ALIVE` | `60m` | cuánto tiempo mantiene Ollama los pesos en RAM |

Logs y artefactos: `%LOCALAPPDATA%\AI-Stack\logs\`, `...\qr\`.

---

## 🔒 Modelo de seguridad

- Puertos **3080/8000 abiertos solo para `100.64.0.0/10`** (peers de Tailscale);
  ni LAN ni Internet pueden alcanzarlos.
- El acceso remoto requiere estar autenticado en tu cola de Tailscale.
- Desinstalar elimina las reglas de firewall y los scripts de autostart.
- El instalador requiere admin solo para Program Files + firewall; el
  orquestador corre como usuario normal (y se auto-eleva vía UAC **solo** si
  faltan reglas de firewall).

## 🧰 Resolución de problemas

| Síntoma | Causa probable / solución |
|---|---|
| "winget is not available" | Instala *App Installer* desde Microsoft Store |
| Node/ollama "installed but not on PATH" | Cierra sesión y vuelve a entrar (refresco de PATH); pulsa *Reparar* |
| `ollama create` tarda mucho | Correcto: descarga varios GB del GGUF; log en `logs\ai-stack.log` |
| DSH no abre el 3080 a la primera | El primer `npx --yes @deepseek-ai/dsh web` descarga el paquete; *Reparar* de nuevo |
| QR muestra `127.0.0.1` | Tailscale sin IP todavía → completa el login y pulsa *Reparar* en Tailscale |
| Firewall "could not be created" | Acepta el prompt UAC, o ejecuta `%LOCALAPPDATA%\AI-Stack\fix-firewall.ps1` como admin |
| Hermes "not configured" | Rellena `HERMES_REPO_URL` o `HERMES_PIP_PACKAGE` en `config.json` |

## 🗑️ Desinstalación

*Configuración → Aplicaciones → AI-Stack*. El desinstalador borra el programa,
las reglas de firewall propias y el autoarranque. `%LOCALAPPDATA%\AI-Stack`
(modelos descargados incluidos) se conserva; bórralo a mano si quieres una
limpieza total.

---

## 📜 Licencia

[MIT](LICENSE) · Iconos y marcas de terceros pertenecen a sus respectivos
proyectos (Ollama, DeepSeek, Tailscale, Nous Research).
