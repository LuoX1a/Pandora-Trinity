# Catálogo Completo de Funciones — Pandora Trinity (`v1.5.4e R15`) & Pandora OS (`v0.3.3`)

**Autor y Titular:** **Descendant** · México  
**Arquitectura:** Procesamiento 100 % local en Windows x64 + captura inalámbrica en Walnut Pi ZeroW (sin nube ni cuentas externas).

---

## 1. Seguimiento Ocular Híbrido (`Pandora Trinity`)

1. **Arquitectura Dual de Seguimiento Ocular (`Classic + ROI Automático` + `RITNet FP16`):**
   - **Detección rápida de pupila y mirada (`Classic + Auto-ROI`):** Localización geométrica de pupila con recorte automático de región de interés (ROI) y ajuste adaptativo de umbral guiado por segmentación semántica.
   - **Segmentación neuronal de párpados (`RITNet FP16 ONNX`):** Inferencia en GPU NVIDIA (`CUDA 12.9` / `cuDNN 9.29`, con respaldo automático en CPU) sobre el fotograma completo orientado con preservación de relación de aspecto, corrección `Gamma 0.8` y mejora de contraste local `CLAHE 1.5`, clasificando 4 regiones (*Fondo, Esclerótica, Iris y Pupila*).
2. **Dinámica Ocular Natural (`OcularRuntime` & `PersonalRuntime`):**
   - Fusión binocular ponderada por calidad en tiempo real y conmutación limpia a seguimiento monocular si un ojo pierde visibilidad temporalmente.
   - Distinción precisa entre **parpadeo bilateral natural**, **cierre lento**, **entrecerrado (`squint`)**, **apertura amplia (`wide`)** y **guiño independiente izquierdo o derecho** (`wink_left` / `wink_right`).
   - Retención segura de mirada durante el cierre palpebral para evitar saltos bruscos de pupila al parpadear.
3. **Controles Visuales por Ojo:**
   - Rotación independiente por cámara (`0°`, `90°`, `180°`, `270°`) y espejo horizontal persistentes.
   - Control deslizante de opacidad para la superposición semántica RITNet en tiempo real.
   - Gestión de perfiles oculares locales validados por equipo/montaje.
4. **Compatibilidad Dual de Sistemas de Cámara (`Trinity` e `IVY Modular`):**
   - **Modo `Trinity`:** Recepción simultánea de 3 cámaras USB `GC0308` (`Ojo 1`, `Ojo 2` y `Boca`) desde un único módulo **Pandora IVY MKIV** con Pandora OS.
   - **Modo `IVY` (Modular):** Compatibilidad retroactiva con módulos individuales ESP32 por ojo/boca, incluyendo selectores clásicos (*Classic v2*, *JEO*, *Hybrid*), ajuste de umbral manual y calibración rápida en pantalla de 5 pasos.

---

## 2. Calibración Inmersiva en Realidad Virtual (`Observatorio VR`)

1. **Cliente Nativo OpenXR (`PandoraObservatory.exe` — Unity 2022.3):**
   - Comunicación local autenticada por token efímero (`127.0.0.1`) entre Pandora Trinity y el visor PCVR (compatible con SteamVR, Meta Quest Link y Virtual Desktop VDXR).
   - Detección preventiva de sesiones inmersivas activas de VRChat para evitar conflictos de escena OpenXR.
2. **Flujo Independiente en Dos Etapas:**
   - **Etapa 1 — `Calibrar parpadeos`:**
     - Captura mirada relajada al frente, entrecerrado suave, cierre bilateral lento y guiños individuales guiados por **señales auditivas** (`cue_ok.wav` / `cue_retry.wav`) para que el usuario sepa exactamente cuándo volver a abrir los ojos.
     - **Asignación anatómica automática Izquierdo/Derecho:** Identifica qué cámara física apunta a cada ojo real mediante la respuesta al guiño, sin depender del orden en que se conectaron los cables ni obligar al usuario a adivinar puertos USB.
     - Calcula automáticamente el ROI de pupila y las referencias personales de apertura ocular.
   - **Etapa 2 — `Calibrar mirada`:**
     - **Barrido de compensación de cabeza:** Registra pequeños giros de cabeza (*izquierda, derecha, arriba, abajo*) mirando un objetivo fijo para descontar desplazamientos mecánicos del visor.
     - **Seguimiento de orbe 3D:** Ajusta el modelo espacial binocular siguiendo un orbe luminoso únicamente con la mirada.
     - **Verificación interactiva en vivo:** Permite mover libremente el orbe con los ojos dentro del Observatorio antes de confirmar y guardar el perfil con el gatillo del mando VR.

---

## 3. Seguimiento Facial y Lingual de 45 Canales (`Project Babble v2.0.5`)

1. **Motor Neuronal Local `babble_205.onnx` (`256×256`):**
   - Inferencia acelerada por GPU NVIDIA (ONNX Runtime CUDA / respaldo CPU) sin dependencia de PyTorch.
2. **Cobertura Completa de 45 Expresiones Faciales y de Lengua:**
   - **Mandíbula y Boca (23 canales):** `JawOpen`, `JawForward`, `JawLeft`, `JawRight`, `MouthClose`, `MouthFunnel`, `MouthPucker`, `MouthLeft`, `MouthRight`, `MouthRollUpper`, `MouthRollLower`, `MouthShrugUpper`, `MouthShrugLower`, `MouthSmileLeft`, `MouthSmileRight`, `MouthFrownLeft`, `MouthFrownRight`, `MouthDimpleLeft`, `MouthDimpleRight`, `MouthUpperUpLeft`, `MouthUpperUpRight`, `MouthLowerDownLeft`, `MouthLowerDownRight`, `MouthPressLeft`, `MouthPressRight`, `MouthStretchLeft`, `MouthStretchRight`.
   - **Mejillas y Nariz (6 canales):** `CheekPuffLeft`, `CheekPuffRight`, `CheekSuckLeft`, `CheekSuckRight`, `NoseSneerLeft`, `NoseSneerRight`.
   - **Lengua Completa (12 canales):** `TongueOut`, `TongueUp`, `TongueDown`, `TongueLeft`, `TongueRight`, `TongueRoll`, `TongueBendDown`, `TongueCurlUp`, `TongueSquish`, `TongueFlat`, `TongueTwistLeft`, `TongueTwistRight`.
3. **Procesamiento de Imagen y Adaptación Personal:**
   - Rotación, espejo horizontal, recorte ROI ajustable sobre la boca, brillo, contraste, exposición, normalización automática de iluminación, reducción de ruido y nitidez.
   - Calibración facial adaptativa personal, pausa/reanudación instantánea del motor y carga de vídeos locales para pruebas.

---

## 4. Integración Automática con VRChat (`OSC` & `AvatarParameterAdapter`)

1. **Detección y Traducción Automática por Avatar:**
   - Inspecciona los archivos JSON locales de configuración OSC de VRChat y las respuestas OSC activas para detectar qué estándar usa cada avatar y guardar su perfil en caché local.
   - Traduce automáticamente el estado canónico de Pandora a:
     - **VRCFaceTracking v5 / Unified Expressions (`/avatar/parameters/v2/...`)**, soportando prefijos personalizados (`FT/v2/...`, etc.).
     - **Rutas simplificadas combinadas:** `EyeX`, `EyeY`, `EyeLid`, `SmileFrown`, `CheekPuffSuck`, `LipSuck`, `TongueX`, `TongueY`.
     - **Parámetros clásicos / estilo ARKit** y ejes divididos (`EyeLookIn`, `EyeLookOut`, `EyeLookUp`, `EyeLookDown`).
     - **Codificación binaria `Bool`** (`1/2/4/8` + `Negative`) para avatares optimizados en bits de memoria de parámetros.
2. **Privacidad y Consentimiento Explícito (`Opt-In`):**
   - El interruptor maestro **`Permitir el envío de seguimiento a VRChat por OSC local`** inicia **desactivado por defecto** tras instalar.
   - En modo Trinity, el envío ocular cuenta además con un interruptor propio vinculado a tener un perfil ocular calibrado y válido.
   - Al revocar el permiso, Pandora envía un estado neutro limpio de cierre y detiene la transmisión de inmediato.

---

## 5. Herramientas Avanzadas para Creadores, Pruebas y Diagnóstico

1. **Pandora Expression Studio:**
   - Monitor multipanel en tiempo real con filtrado por grupos anatómicos y visualización simultánea de valores `RAW`, `FILTRADO`, `FINAL` y nivel de confianza.
   - **Grabador Mocap Facial:** Exportación de sesiones completas de expresiones a archivos **CSV** o **JSONL**.
   - **Emisor `Pandora Expression Protocol (PEP v1)`:** Retransmisión OSC estructurada hacia software externo de animación o VTubing (con reactivación explícita por sesión por seguridad).
2. **Monitor Flotante de Parpadeo (`F9`):**
   - Superposición compacta siempre visible encima de VRChat o del escritorio para comparar apertura `RAW`, estado interpretado y salida `OSC` de ambos ojos.
   - Modo **`Ignorar clics` (*click-through*)** para no robar el foco del ratón en el juego, con botón amarillo flotante de emergencia y atajo **`F9`** para recuperar la ventana al instante.
3. **Simulador FT y Benchmark Determinista:**
   - Permite probar cualquier avatar de VRChat sin cámaras ni visor VR mediante secuencias suaves de expresiones o pruebas de estrés de parpadeo, guiños y recuperación de señal (con interruptor independiente de envío OSC de prueba).
4. **Panel de Diagnóstico Estructurado (`F8`) y Laboratorio Semántico por Ojo:**
   - Ventana de inspección de fotograma de entrada, máscara segmentada y métricas por ojo.
   - Grabación bajo demanda de trazas técnicas con exportación a paquete `.zip` local en `Documents\PandoraDiagnostics`.
   - **Protección estricta de imágenes:** Los errores automáticos jamás capturan fotografías; adjuntar una captura de cámaras/máscaras requiere activar una casilla de **un solo uso** para la siguiente marca manual (`F8`).

---

## 6. Experiencia de Escritorio, Idiomas y Temas

1. **5 Idiomas Completos Verificados (790 claves UI + 62 indicaciones VR + asistente + diálogos legales):**
   - **Español (`es`)**, **English (`en`)**, **日本語 (`ja`)**, **简体中文 (`zh`)** y **Deutsch (`de`)**, con detección automática del idioma de Windows o selección manual al vuelo sin reiniciar.
2. **6 Temas Visuales Ilustrados:**
   - *Pandora*, *Obsidian*, *Nightshade*, *Defeated*, *Sakura* y *Arctic*, con pantalla de bienvenida minimalista (*Pandora Fox*), asistente interactivo de primeros pasos (4 pasos en Trinity / 6 en IVY) y lector legal integrado en `Ajustes → Legal`.
3. **Ejecución Eficiente en Segundo Plano:**
   - Minimizado opcional a la **bandeja del sistema de Windows**: al ocultar la ventana deja de gastar recursos de renderizado de vídeo en la interfaz mientras mantiene activos los flujos de cámara, la inferencia neuronal y el envío OSC hacia VRChat.
   - Monitor integrado de recursos (uso de CPU, RAM, FPS recibidos y tiempos de inferencia en milisegundos).

---

## 7. Sistema Operativo `Pandora OS v0.3.3 Minimal Stable` (Walnut Pi ZeroW)

1. **Descubrimiento Automático Cero-IP:**
   - Anuncio automático en red local por **mDNS / DNS-SD** y **UDP Discovery (`5005/5006`)** optimizado por eventos D-Bus/udev (< 1 % de un núcleo CPU en reposo).
2. **Streaming Simultáneo de 3 Cámaras sin Recodificación:**
   - Transmisión directa de fotogramas nativos **MJPEG `640×480` (~25–30 FPS por cámara)** desde las tres cámaras USB `GC0308` con mapeo físico invariable por puerto del hub Terminus (`USB 1.2` Boca, `USB 1.3` Ojo 1, `USB 1.4` Ojo 2 via `/dev/v4l/by-path`).
3. **Configuración Wi-Fi desde el Teléfono sin Contraseñas ni Códigos (`Pandora-Setup-Local`):**
   - Primer encendido automático en punto de acceso abierto con portal cautivo minimalista (`http://10.42.0.1`), transacciones Wi-Fi seguras con *rollback* automático ante contraseñas erróneas y diario persistente resistente a cortes eléctricos.
4. **Recuperación Física mediante Botón `KEY` (8 segundos):**
   - Pulsación guiada por patrones del LED verde (`0–4 s` lento, `4–8 s` rápido, `≥ 8 s` fijo) para restablecer únicamente la red Wi-Fi y reabrir `Pandora-Setup-Local` sin borrar la identidad del módulo ni el mapeo de cámaras.
5. **Perfil Térmico Minimalista y Protección de microSD:**
   - Solo 14 servicios esenciales activos sobre Debian 12 ARM64 (`Linux 6.1.31`), registros `journald` en memoria RAM volátil y vigilancia térmica continua cada 2 segundos con corte preventivo de seguridad en **`80.0 °C`** (`THERMAL_STOP`), validado durante más de 60 minutos continuos con batería VR a ~`67.8 °C`.
