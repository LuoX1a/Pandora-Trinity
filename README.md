<div align="center">

<img src="./media/pandora_fox_mark.png" width="136" alt="Pandora Trinity — Descendant" />

# Pandora Trinity & Pandora OS (IVY MKIV)

**Seguimiento ocular y facial 100 % local para PCVR y VRChat — sin nube, con calibración inmersiva en OpenXR y hardware abierto compatible.**

[![Release](https://img.shields.io/badge/Release-v1.5.4e%20R15-7c3aed?style=for-the-badge)](https://github.com/LuoX1a/Pandora-Trinity/releases/latest)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-ff4d94?style=for-the-badge)](./LICENSE)
[![Pandora OS](https://img.shields.io/badge/Pandora%20OS-v0.3.3%20Minimal%20Stable-0ea5e9?style=for-the-badge)](https://github.com/LuoX1a/Pandora-Trinity/releases/latest)
[![Website](https://img.shields.io/badge/Web-GitHub%20Pages-f7c948?style=for-the-badge)](https://luox1a.github.io/Pandora-Trinity/)
[![Windows x64](https://img.shields.io/badge/Windows-10%20%2F%2011%20x64-2563eb?style=for-the-badge)](#descarga-rápida)

*Código abierto bajo licencia **GNU GPL v3.0** · Desarrollado y publicado por **Descendant (México)***

[Sitio Web](https://luox1a.github.io/Pandora-Trinity/) · [Descargar Instalador Windows](https://github.com/LuoX1a/Pandora-Trinity/releases/download/v1.5.4e-r15/PandoraTrinity_v1.5.4e_R15_Setup_win-x64.exe) · [Descargar Pandora OS v0.3.3](https://github.com/LuoX1a/Pandora-Trinity/releases/download/v1.5.4e-r15/Pandora_OS_IVY_MKIV_v0.3.3_MINIMAL_STABLE.img.xz) · [Guía de Uso](./docs/GUIA_DE_USO_SOFTWARE.md) · [Lista de Materiales (BOM)](./docs/LISTA_DE_MATERIALES_BOM.md)

</div>

---

## Descarga Rápida

`Pandora Trinity` (**v1.5.4e · R15**) es la aplicación de escritorio para Windows x64 diseñada para trabajar de forma nativa con **Pandora OS (`v0.3.3 Minimal Stable`)** sobre el módulo unificado **Pandora IVY MKIV** (Walnut Pi ZeroW), manteniendo además compatibilidad con módulos individuales **IVY Modular** (ESP32).

| Descarga (`v1.5.4e-r15`) | Descripción | Tamaño |
| :--- | :--- | :---: |
| **[PandoraTrinity_v1.5.4e_R15_Setup_win-x64.exe](https://github.com/LuoX1a/Pandora-Trinity/releases/download/v1.5.4e-r15/PandoraTrinity_v1.5.4e_R15_Setup_win-x64.exe)** | **Instalador Windows x64 *(Recomendado)*** — Instalación con doble clic, sin Python ni permisos de administrador; incluye motores ONNX GPU (`CUDA 12.9` / `cuDNN 9`) y Observatorio VR. | `1.78 GiB` |
| **[PandoraTrinity_v1.5.4e_R15_Portable_win-x64.zip](https://github.com/LuoX1a/Pandora-Trinity/releases/download/v1.5.4e-r15/PandoraTrinity_v1.5.4e_R15_Portable_win-x64.zip)** | **Edición Portable Windows x64** — Extraer en una carpeta y ejecutar `PandoraTrinity.exe`. | `1.90 GiB` |
| **[Pandora_OS_IVY_MKIV_v0.3.3_MINIMAL_STABLE.img.xz](https://github.com/LuoX1a/Pandora-Trinity/releases/download/v1.5.4e-r15/Pandora_OS_IVY_MKIV_v0.3.3_MINIMAL_STABLE.img.xz)** | **Imagen oficial de Pandora OS (`v0.3.3`)** — Grabar directamente sin descomprimir en una microSD **≥ 32 GB** usando *balenaEtcher* o *Raspberry Pi Imager*. | `545.85 MiB` |
| **[SHA256SUMS.txt](https://github.com/LuoX1a/Pandora-Trinity/releases/download/v1.5.4e-r15/SHA256SUMS.txt)** | Sumas criptográficas `SHA-256` oficiales para verificar todas las descargas. | `482 B` |

> Consulta todas las notas técnicas de la versión en la página de **[Releases](https://github.com/LuoX1a/Pandora-Trinity/releases/latest)** o visita la **[página web de presentación](https://luox1a.github.io/Pandora-Trinity/)**.

---

## Capturas de Pantalla

| Inicio (*Pandora Fox* & Estado) | Conexión Automática (`Trinity` / `IVY`) |
| :---: | :---: |
| ![Inicio Pandora Trinity](./media/screenshots/01_home.png) | ![Conexión Trinity](./media/screenshots/02_connection.png) |
| **Seguimiento Ocular (`RITNet FP16` + `Auto-ROI` + Observatorio VR)** | **Seguimiento Facial y Lengua (`Project Babble 2.0.5` — 45 canales)** |
| ![Seguimiento Ocular](./media/screenshots/03_eye_tracking.png) | ![Seguimiento Facial](./media/screenshots/04_face_tracking.png) |
| **Pandora Expression Studio (`PEP/OSC` + Mocap `CSV`/`JSONL`)** | **Ajustes, 5 Idiomas, 6 Temas y Privacidad OSC por Diseño** |
| ![Expression Studio](./media/screenshots/06_expression_studio.png) | ![Ajustes y Privacidad](./media/screenshots/05_settings.png) |

---

## Arquitectura del Sistema

```text
┌─────────────────────────────────────────┐        Wi-Fi 2.4 GHz (LAN local)        ┌──────────────────────────────────────────────┐
│      Módulo Pandora IVY MKIV            │  ────────────────────────────────────►  │         PC Windows 10/11 x64                 │
│  • Walnut Pi ZeroW (Pandora OS v0.3.3)  │   Discovery UDP 5005/5006 + mDNS        │  • Pandora Trinity (Qt / PySide6)            │
│  • Hub USB 2.0 Terminus                 │   3× Streams MJPEG 640×480 @ 25-30 FPS  │  • Pupila: Classic + ROI automático          │
│    ├─ USB 1.2: Cámara Boca (GC0308)     │     /api/v1/public/streams/mouth.mjpeg  │  • Párpados: RITNet FP16 (ONNX CUDA)         │
│    ├─ USB 1.3: Cámara Ojo 1 (GC0308)    │     /api/v1/public/streams/eye1.mjpeg   │  • Boca/Lengua: Project Babble 2.0.5 (45 ch) │
│    └─ USB 1.4: Cámara Ojo 2 (GC0308)    │     /api/v1/public/streams/eye2.mjpeg   │  • Calibración 3D: Observatorio VR (OpenXR)  │
│  • Portal Wi-Fi: Pandora-Setup-Local    │                                         │  • Salida local: VRChat OSC / VRCFT v2 / PEP │
│  • Botón físico KEY (reset Wi-Fi 8 s)   │                                         └──────────────────────────────────────────────┘
└─────────────────────────────────────────┘
```

---

## Funciones Principales

### 1. Seguimiento Ocular Híbrido (Trinity & IVY)
- **Pupila y mirada (`Classic + ROI automático`):** Detección geométrica rápida de pupila con cálculo automático de región de interés (ROI) y selección adaptativa de umbral respaldada por segmentación semántica.
- **Párpados, apertura y guiños (`RITNet FP16 ONNX`):** Segmentación neuronal en 4 clases (*Fondo, Esclerótica, Iris, Pupila*) ejecutada sobre GPU NVIDIA (CUDA 12.9 / cuDNN 9, con respaldo en CPU) preservando la relación de aspecto con corrección Gamma `0.8` y `CLAHE 1.5`.
- **Dinámica ocular personalizada (`OcularRuntime` & `PersonalRuntime`):** Fusión binocular ponderada por calidad, respaldo monocular automático, detección diferencial de parpadeo bilateral vs. guiño independiente izquierdo/derecho (`wink_left` / `wink_right`), apertura suave y entrecerrado (`squint` / `wide`).
- **Compatibilidad Dual de Hardware:** Selector integrado entre **Trinity** (3 cámaras vía Pandora OS) e **IVY Modular** (módulos individuales por ojo/boca con detectores *Classic v2*, *JEO* e *Hybrid* y calibración en pantalla).

### 2. Calibración en Realidad Virtual (`Observatorio VR`)
- Aplicación auxiliar nativa **OpenXR** (`PandoraObservatory.exe`, Unity 2022.3) comunicada localmente con Pandora Trinity.
- **Calibración en dos fases independientes:**
  1. **Calibrar parpadeos:** Mide apertura relajada, entrecerrado, cierre lento bilateral y guiños individuales guiados por **señales acústicas** para asignar automáticamente qué cámara corresponde al ojo izquierdo y derecho sin adivinar puertos físicos.
  2. **Calibrar mirada:** Compensa el rango de movimiento de cabeza (*arriba, abajo, izquierda, derecha*) y ajusta la proyección 3D siguiendo un orbe luminoso únicamente con los ojos, finalizando con una prueba interactiva de mirada libre.

### 3. Seguimiento Facial y Lingual de 45 Canales (`Project Babble v2.0.5`)
- Inferencia local ONNX (`babble_205.onnx`, entrada normalizada `256×256`) con **45 canales de expresión**:
  - **Mandíbula y Boca (23 canales):** `JawOpen`, `JawForward`, `JawLeft`, `JawRight`, `MouthClose`, `MouthFunnel`, `MouthPucker`, `MouthLeft`, `MouthRight`, `MouthRollUpper/Lower`, `MouthShrugUpper/Lower`, `MouthSmileLeft/Right`, `MouthFrownLeft/Right`, `MouthDimpleLeft/Right`, `MouthUpperUpLeft/Right`, `MouthLowerDownLeft/Right`, `MouthPressLeft/Right`, `MouthStretchLeft/Right`.
  - **Mejillas y Nariz (6 canales):** `CheekPuffLeft/Right`, `CheekSuckLeft/Right`, `NoseSneerLeft/Right`.
  - **Lengua Completa (12 canales):** `TongueOut`, `TongueUp`, `TongueDown`, `TongueLeft`, `TongueRight`, `TongueRoll`, `TongueBendDown`, `TongueCurlUp`, `TongueSquish`, `TongueFlat`, `TongueTwistLeft`, `TongueTwistRight`.
- Controles de preprocesamiento de imagen (rotación, espejo, brillo, contraste, exposición, normalización automática, reducción de ruido, nitidez), recorte ROI, calibración adaptativa personal y reproducción de vídeo de prueba.

### 4. Integración Automática con VRChat (`OSC` + `AvatarParameterAdapter`)
- **Privacidad por diseño:** El envío de seguimiento real por OSC local **comienza desactivado por defecto** y requiere autorización explícita del usuario en *Ajustes* (más la casilla del perfil ocular validado en Trinity).
- **Adaptación automática al avatar activo:** Descubre parámetros por configuración local / respuestas OSC de VRChat y traduce automáticamente el estado canónico de Pandora a:
  - **VRCFaceTracking v5 / Unified Expressions (`/avatar/parameters/v2/...`)** con prefijos arbitrarios.
  - Rutas v2 simplificadas (`EyeX/Y`, `EyeLid`, `SmileFrown`, `CheekPuffSuck`, `LipSuck`, `TongueX/Y`).
  - Alias clásicos / estilo ARKit y ejes positivos divididos (`EyeLookIn/Out`).
  - Parámetros codificados en **grupos binarios Bool** (`1/2/4/8` + `Negative`).

### 5. Suite Avanzada para Creadores y Diagnóstico
- **Pandora Expression Studio:** Visualizador en vivo (valores `RAW`, `FILTRADO`, `FINAL` y confianza), emisor **Pandora Expression Protocol (`PEP v1`)** por OSC hacia herramientas externas (activable por sesión) y grabador mocap en **CSV** y **JSONL**.
- **Monitor de Parpadeo Flotante (`F9`):** Superposición siempre visible con modo *click-through* (*Ignorar clics*) para probar dentro de VRChat sin perder el foco y pestaña amarilla / atajo `F9` de rescate inmediato.
- **Simulador y Benchmark FT:** Modo de secuencia visual lenta y modo de prueba de estrés determinista (parpadeos, guiños y recuperación de señal) para probar avatares sin cámaras ni visor.
- **Panel de Diagnóstico Estructurado (`F8`):** Grabación bajo demanda con exportación a ZIP local y consentimiento **de un solo uso** si el usuario decide adjuntar una captura manual de cámaras/máscaras (los fallos automáticos nunca capturan imágenes).
- **Interfaz Multilingüe y Personalizable:** **5 idiomas completos** (*Español, English, 日本語, 简体中文, Deutsch*), **6 temas ilustrados** (*Pandora, Obsidian, Nightshade, Defeated, Sakura, Arctic*), asistente de bienvenida paso a paso, monitor de CPU/RAM/latencias en tiempo real y ejecución en bandeja del sistema.

### 6. Pandora OS (`v0.3.3 Minimal Stable`) para Walnut Pi ZeroW
- Imagen Linux ARM64 optimizada (14 servicios esenciales activos, `journald` volátil en RAM para proteger la microSD y corte de seguridad térmica a `80.0 °C`, validada a ~`67.8 °C` continuos con las 3 cámaras).
- **Portal cautivo sin códigos ni contraseñas de fábrica:** Primer arranque automático en punto de acceso abierto `Pandora-Setup-Local` (`http://10.42.0.1`).
- **Recuperación física mediante botón `KEY` (8 segundos):** Borra únicamente la red Wi-Fi guardada con confirmación progresiva en el LED verde, conservando la identidad del dispositivo y el mapeo físico de las 3 cámaras USB.

---

## Requisitos del Sistema (PC)

| Componente | Requisito Mínimo / Recomendado |
| :--- | :--- |
| **Sistema Operativo** | Windows 10 (versión `19041` / 2004 o superior) o Windows 11 **x64** |
| **GPU** | NVIDIA GeForce GTX / RTX compatible con **CUDA 12.9 / cuDNN 9** *(recomendada para inferencia acelerada de RITNet FP16 y Babble 2.0.5; incluye respaldo en CPU)* |
| **Entorno VR (para calibrar Trinity)** | Visor PCVR con runtime **OpenXR** activo (SteamVR, Meta Quest Link o Virtual Desktop VDXR), audio del visor activo y al menos 1 mando VR encendido |
| **Red Local** | PC conectado a la misma red doméstica que Pandora IVY MKIV (Wi-Fi 2.4 GHz en la Walnut Pi; el PC puede estar por cable Ethernet o Wi-Fi en el mismo router) |

---

## Documentación del Lanzamiento

- **[Catálogo Completo de Funciones](./docs/FUNCIONES_COMPLETAS_PANDORA_TRINITY_Y_OS.md)** — Lista exhaustiva de capacidades de Pandora Trinity v1.5.4e R15, Observatorio VR y Pandora OS v0.3.3.
- **[Lista de Materiales (BOM) y Hardware](./docs/LISTA_DE_MATERIALES_BOM.md)** — Todos los componentes electrónicos, cámaras USB `GC0308` + IR `~850 nm`, alimentación, imanes y piezas imprimibles en 3D necesarios para montar un módulo Pandora IVY MKIV.
- **[Guía de Instalación y Uso del Software](./docs/GUIA_DE_USO_SOFTWARE.md)** — Paso a paso desde grabar la microSD con Pandora OS e instalar `PandoraTrinity_Setup.exe` hasta calibrar en VR y activar el seguimiento en VRChat.
- **[Avisos y Licencias de Pandora OS](./PANDORA_OS_NOTICES_AND_LICENSES.md)** — Componentes de software libre de la imagen Linux ARM64 (Debian 12, Linux 6.1.31, U-Boot, v4l-utils) y oferta escrita de código fuente por 3 años.
- **[Política de Seguridad (`SECURITY.md`)](./SECURITY.md)** — Buenas prácticas en red local, seguridad óptica infrarroja (IR) y canal de reporte de vulnerabilidades.

---

## Documentos Legales, Seguridad DIY / IR y Ecosistema IVY

> [!WARNING]
> **Advertencia de Seguridad Óptica y Térmica:**  
> La luz infrarroja (IR) utilizada para iluminar los ojos puede ser invisible al ojo humano; **que no se vea ni produzca calor no significa que sea segura**. Cualquier persona o fabricante que construya o modifique hardware compatible con IVY es responsable de utilizar emisores IR documentados con hoja de datos, medir físicamente la resistencia limitadora y corriente directa ($I_F$), instalar disipación térmica sobre el SoC H618 y verificar la seguridad eléctrica, térmica y fotobiológica de su montaje. Consulta **[Seguridad DIY e IR (`ES`)](./legal/DIY_SAFETY_ES.txt)** / **[(`EN`)](./legal/DIY_SAFETY_EN.txt)**.

- **Licencia de Código Abierto (`GPL-3.0`) y Marcas:** El código fuente de Pandora Trinity en este repositorio está licenciado bajo **[GNU General Public License v3.0 (`LICENSE`)](./LICENSE)**; los nombres comerciales, logotipos y el personaje *Pandora Fox / IVY* permanecen reservados a Descendant conforme a **[TRADEMARKS.md](./TRADEMARKS.md)**. Para contribuir o compilar desde código fuente, consulta **[CONTRIBUTING.md](./CONTRIBUTING.md)**.
- **Ecosistema abierto sin regalías por hardware compatible:** Conforme a la **[Política de Uso IVY (`ES`)](./legal/IVY_USAGE_POLICY_ES.txt)** / **[(`EN`)](./legal/IVY_USAGE_POLICY_EN.txt)**, se permite construir hardware DIY para uso personal y comercializar hardware compatible de terceros bajo marca propia con atribución razonable (*"Based on the IVY project by Descendant. Designed for use with Pandora Trinity"*), sin presentar productos de terceros como *"IVY Official"* ni *"Descendant Certified"*.
- **Documentos completos:** [LICENSE (`GPL-3.0`)](./LICENSE) · [TRADEMARKS](./TRADEMARKS.md) · [EULA (`ES`)](./legal/EULA_ES.txt) · [EULA (`EN`)](./legal/EULA_EN.txt) · [Términos (`ES`)](./legal/TERMS_ES.txt) · [Terms (`EN`)](./legal/TERMS_EN.txt) · [Privacidad (`ES`)](./legal/PRIVACY_ES.txt) · [Privacy (`EN`)](./legal/PRIVACY_EN.txt) · [Licencias de Terceros](./third_party/THIRD_PARTY_NOTICES.md).
