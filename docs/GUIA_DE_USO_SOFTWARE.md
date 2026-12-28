# Guía de Instalación y Uso — Pandora OS y Pandora Trinity

Este manual explica paso a paso cómo preparar **Pandora OS (`v0.3.3 Minimal Stable`)** en tu módulo **Pandora IVY MKIV**, conectarlo a tu red Wi-Fi, calibrar tus ojos y boca en **Pandora Trinity (`v1.5.4e R15`)** y enviar el seguimiento a **VRChat**.

---

## Parte 1 — Grabar y Configurar Pandora OS (`v0.3.3`)

### 1.1 Grabar la tarjeta microSD
1. Descarga el archivo de imagen de **Pandora OS (`v0.3.3 Minimal Stable`)** y su archivo `.sha256` desde la sección **Releases** de GitHub.
2. *(Recomendado)* Verifica el hash SHA-256 en PowerShell para confirmar que la descarga no está corrupta:
   ```powershell
   Get-FileHash .\Pandora_OS_IVY_MKIV_v0.3.3_MINIMAL_STABLE.img.xz -Algorithm SHA256
   ```
   *(Si tienes la imagen `.img` sin comprimir, su SHA-256 oficial es `124dfddae8094faa5c0769a73f892d0852d2899c65399b4d861be56d5bd25be6`).*
3. Inserta una tarjeta **microSD de 32 GB o superior** en tu lector USB.
4. Abre **balenaEtcher** o **Raspberry Pi Imager** (*Use custom image*), selecciona el archivo `.img.xz` (o `.img`), elige tu tarjeta microSD y pulsa **Flash**. *(Ambos programas aceptan `.img.xz` directamente sin descomprimir).*
5. Al terminar la verificación, expulsa la tarjeta de forma segura e insértala en la **Walnut Pi ZeroW** apagada.

### 1.2 Primer encendido y conexión al Wi-Fi doméstico (menos de 2 minutos)
1. Comprueba que las **3 cámaras USB** están conectadas en sus puertos físicos (`1.2` Boca, `1.3` Ojo 1, `1.4` Ojo 2) y que el disipador del SoC está instalado.
2. Conecta la alimentación **USB-C (5 V / 3 A o batería VR)** y espera **25 a 30 segundos**. En el primer arranque, Pandora OS genera automáticamente un identificador único (`IVY-MK4-...`) y sus claves locales.
3. En tu **teléfono móvil** (o portátil), abre los ajustes Wi-Fi y conéctate a la red abierta:
   - **`Pandora-Setup-Local`** *(no pide contraseña ni códigos)*.
   - Si tu teléfono avisa *"Esta red no tiene acceso a Internet"*, pulsa **Mantener conexión**.
4. Se abrirá el asistente **Pandora OS — Setup**. Si el portal cautivo no se abre solo, abre el navegador y entra en:
   - **`http://10.42.0.1`**
5. Selecciona tu **red Wi-Fi doméstica de 2.4 GHz**, escribe su contraseña y pulsa **Conectar**.
6. La unidad apagará `Pandora-Setup-Local` y se conectará automáticamente a tu router en cada encendido futuro. Reconecta tu teléfono a tu Wi-Fi habitual.

### 1.3 ¿Cómo cambiar de red Wi-Fi o corregir una contraseña equivocada? (Botón físico `KEY`)
Con la unidad encendida (al menos 20 s después de arrancar), mantén presionado el botón físico **`KEY`** de la placa observando el **LED verde**:
- **0 a 4 segundos:** Parpadeo **lento** (si sueltas ahora, se cancela sin borrar nada).
- **4 a 8 segundos:** Parpadeo **rápido** (aviso de seguridad).
- **8 segundos o más:** El LED queda **encendido fijo**.
- **Suelta el botón `KEY`:** Verás una ráfaga rápida de confirmación. En 5–15 segundos se borrará solo el Wi-Fi anterior (conservando la identidad y las 3 cámaras) y volverá a aparecer **`Pandora-Setup-Local`** (`http://10.42.0.1`).

---

## Parte 2 — Instalar e Iniciar Pandora Trinity en Windows

### 2.1 Instalación rápida (Recomendada para todos los usuarios)
No necesitas instalar Python ni comandos adicionales:

- **Opción 1 — Instalador automático (`PandoraTrinity_v1.5.4e_R15_Setup_win-x64.exe`):**
  1. Descarga `PandoraTrinity_v1.5.4e_R15_Setup_win-x64.exe` desde **GitHub Releases**.
  2. Haz doble clic en el instalador *(si Windows SmartScreen muestra un aviso por ser un ejecutable nuevo sin certificado EV comercial, pulsa **Más información → Ejecutar de todas formas**)*.
  3. Elige el idioma del asistente, acepta los términos de uso y pulsa **Instalar** *(se instala en tu carpeta de usuario `%LOCALAPPDATA%\Programs\PandoraTrinity` sin pedir permisos de administrador y crea el acceso directo **Pandora Trinity** en el Escritorio y Menú Inicio)*.
- **Opción 2 — Versión Portable (`PandoraTrinity_v1.5.4e_R15_Portable_win-x64.zip`):**
  1. Descarga y extrae el archivo `.zip` completo en cualquier carpeta de tu disco (por ejemplo `C:\PandoraTrinity`).
  2. Abre la carpeta extraída y haz doble clic en **`PandoraTrinity.exe`** *(no muevas `PandoraTrinity.exe` fuera de su carpeta junto a `_internal`)*.
- **Opción 3 — Desde código fuente (solo desarrolladores):**
  1. Con **Python 3.11 (64 bits)** y drivers NVIDIA actualizados, ejecuta `PREPARAR_PANDORA_TRINITY.bat` o lanza `python main.py`.

> [!NOTE]
> **Tiempo del primer arranque en GPU NVIDIA:**  
> La primera vez que ONNX Runtime compila los kernels CUDA en tu tarjeta gráfica (o tras actualizar el driver de NVIDIA), la inicialización de Babble 2.0.5 y RITNet FP16 puede tardar **entre 45 y 65 segundos**. En las siguientes inferencias el tiempo baja a **~4.6 ms (boca)** y **~9.1 ms (ojos)**.

### 2.2 Detectar las cámaras (`↗ Conexión`)
1. Abre la pestaña **`↗ Conexión`**.
2. En **Sistema de cámaras**, selecciona **`Trinity`** *(o `IVY` si utilizas módulos ESP32 individuales)*.
3. Con el PC conectado al mismo router que tu unidad IVY MKIV, Pandora Trinity la descubrirá automáticamente en la red local sin introducir direcciones IP y mostrará las 3 cámaras disponibles (`Ojo 1`, `Ojo 2` y `Boca`).

---

## Parte 3 — Configurar y Calibrar Ojos y Boca (`◉ Seguimiento`)

Abre la pestaña **`◉ Seguimiento`**, donde puedes alternar entre **Ojos** y **Boca**:

### 3.1 Ojos y Calibración en el Observatorio VR
1. **Revisar encuadre y rotación:** Antes de ponerte el visor o con él colocado, verifica que `Ojo 1` y `Ojo 2` muestran claramente cada ojo y ajusta la **Rotación de cámara** (`0°`, `90°`, `180°`, `270°`) si alguna imagen aparece girada. Puedes regular la **Opacidad de máscara RITNet** para inspeccionar la segmentación de pupila, iris y esclerótica.
2. **Preparar el visor VR:** Inicia tu entorno OpenXR (SteamVR / Quest Link / Virtual Desktop), verifica que **escuchas el audio del visor** y enciende **al menos un mando VR**. *(Cierra VRChat o sesiones VR pesadas antes de calibrar si compiten por la escena OpenXR).*
3. **Paso A — `Calibrar parpadeos` (Obligatorio primero):**
   - Pulsa **`Calibrar parpadeos`** y colócate el visor. Se abrirá el **Observatorio VR**.
   - Sigue las instrucciones en pantalla (disponibles en tu idioma): mirada relajada al frente, cierre lento de ambos ojos (**espera siempre a oír el tono de sonido antes de volver a abrirlos**), entrecerrado suave, parpadeos naturales y **guiño izquierdo / guiño derecho**.
   - Con estos guiños, Pandora identifica automáticamente qué cámara física corresponde a tu ojo izquierdo y cuál al derecho, además de calcular el ROI automático de pupila y tus umbrales reales de apertura.
   - Mantén pulsado el **gatillo** del mando cuando te lo indique para guardar y salir.
4. **Paso B — `Calibrar mirada`:**
   - Una vez guardados los parpadeos, pulsa **`Calibrar mirada`**.
   - Primero realizarás suaves giros de cabeza (*izquierda, derecha, arriba, abajo*) manteniendo la vista fija en el punto central (puedes centrar el punto con el gatillo al comenzar).
   - Después, **sigue el orbe únicamente con los ojos** sin mover la cabeza.
   - Al terminar podrás mover libremente el orbe con tu mirada para comprobar la precisión. Mantén presionado el **gatillo** para guardar tu perfil ocular local y salir.
   - *(Si en cualquier momento necesitas cancelar la sesión en VR, mantén pulsado `A` / `X` o el gatillo según indique la pantalla).*

### 3.2 Boca (`Project Babble 2.0.5` — 45 canales)
1. Cambia a la sub-sección **Boca** dentro de **`◉ Seguimiento`**.
2. Comprueba que la cámara muestra nariz, labios, comisuras y barbilla con buena iluminación uniforme. Ajusta rotación o espejo horizontal si fuera necesario.
3. Babble 2.0.5 procesa automáticamente los **45 canales** (mandíbula, labios, mejillas, nariz y movimientos de lengua).
4. Opcionalmente puedes delimitar un área ROI sobre la boca o utilizar la **calibración personal adaptativa** para ajustar el rango a tus expresiones faciales. Puedes pausar o reanudar Babble en cualquier momento desde este panel.

---

## Parte 4 — Activar el Seguimiento en VRChat (`OSC`)

Por privacidad, **Pandora Trinity R15 nunca envía datos reales por OSC al instalarse** hasta que tú lo autorices:

1. **En VRChat:** Abre el **Menú Radial (Action Menu) → Options → OSC → Enabled** *(si acabas de actualizar parámetros de tu avatar, pulsa también `Reset Config`)*.
2. **En Pandora Trinity → `⚙ Ajustes`:** Activa la casilla principal:
   - **`☑ Permitir el envío de seguimiento a VRChat por OSC local`**
   - *(Al activarla, Pandora ya enviará las expresiones de boca de Babble —y ojos si usas modo IVY— adaptándose automáticamente a los parámetros `v2` / Unified Expressions / ARKit de tu avatar).*
3. **Para activar los ojos de Trinity:** Ve a **`◉ Seguimiento → Ojos`** y, con tu perfil ocular validado, marca también:
   - **`☑ Enviar ojos a VRChat por OSC`**
4. Para detener cualquier transmisión real al instante, basta con desmarcar el permiso general en **`⚙ Ajustes`**.

---

## Parte 5 — Herramientas Avanzadas y Bandeja del Sistema

Si activas **Opciones avanzadas** en **`⚙ Ajustes`**, aparecerá la pestaña **`≡ Avanzado`** con utilidades adicionales:

- **Monitor de Parpadeo Flotante (`F9`):** Ventana compacta superpuesta para ver apertura `RAW`, estado interpretado y salida `OSC` de cada ojo. Si marcas **Ignorar clics**, los clics pasan directamente a VRChat; pulsa **`F9`** o el botón amarillo flotante **`RECUPERAR MONITOR · F9`** para recuperar el control.
- **Simulador FT y Benchmark:** Prueba cualquier avatar de VRChat sin cámaras ni visor mediante una secuencia visual lenta o un benchmark completo (con su propio interruptor independiente de envío OSC de prueba).
- **Pandora Expression Studio:** Inspecciona los canales en vivo, graba sesiones de captura de movimiento facial en **CSV** o **JSONL**, o transmite por red mediante **PEP v1** *(el emisor PEP requiere reactivarse manualmente en cada sesión por seguridad)*.
- **Panel de Diagnóstico (`F8`):** Registra trazas técnicas solo mientras el panel está abierto y exporta un archivo `.zip` local en `Documents\PandoraDiagnostics`.
  - **Privacidad de capturas:** Los errores automáticos **nunca** guardan fotos. Si deseas adjuntar una captura de tus cámaras/máscaras para depuración, marca `Adjuntar fotos de ojos y boca a la próxima marca y al ZIP local` y pulsa **`F8`**; la casilla se desmarca sola inmediatamente después de esa única captura. Revisa siempre el ZIP antes de compartirlo.
- **Cierre completo vs. Segundo plano:** Si está activa la opción de minimizar a la **bandeja del sistema**, pulsar la `X` de la ventana oculta la interfaz pero mantiene activo el seguimiento y OSC para ahorrar recursos mientras juegas en VR. Para cerrar completamente Pandora y detener cámaras y OSC, haz clic derecho en el icono de Pandora en la bandeja de Windows y elige **Salir**.
