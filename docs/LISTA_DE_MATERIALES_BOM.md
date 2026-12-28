# Lista de Materiales (BOM) — Pandora IVY MKIV (Trinity)

Esta lista detalla los componentes físicos necesarios para ensamblar una unidad **Pandora IVY MKIV** compatible con **Pandora OS `v0.3.3 Minimal Stable`** y **Pandora Trinity `v1.5.4e R15`**, así como el equipamiento necesario en el PC y visor VR.

---

## 1. Electrónica Principal y Almacenamiento

| Cant. | Componente | Especificación Verificada | Notas Críticas de Montaje |
| :---: | :--- | :--- | :--- |
| **1** | **SBC Walnut Pi ZeroW** *(o Walnut Pi 1B compatible H616/H618)* | SoC **Allwinner H618** Quad-Core Cortex-A53, **1 GiB LPDDR4**, módulo Wi-Fi 2.4 GHz **Quectel FCS950U**, botón integrado `KEY` (`PC12` / GPIO 76) y LED verde de estado | Placa base principal que ejecuta Pandora OS. No ejecuta redes neuronales; captura y transmite los 3 flujos MJPEG sin recodificar. |
| **1** | **Tarjeta microSD ≥ 32 GB** | Capacidad **32 GB o superior** (clase A1 / U1 / V10 o superior de marca fiable: SanDisk, Samsung, Kingston) | **Obligatorio ≥ 32 GB:** la imagen `Pandora_OS_IVY_MKIV_v0.3.3_MINIMAL_STABLE.img` mide exactamente `16.0 GiB` binarios (`17,179,869,184` bytes), lo que supera la capacidad real (~14.4–15.0 GiB) de las tarjetas comerciales etiquetadas como "16 GB". |
| **1** | **Disipador pasivo para SoC** | Disipador metálico (aluminio o cobre de perfil bajo, ~14×14 mm o medida del encapsulado H618) con almohadilla o adhesivo térmico conductor | **Obligatorio:** el kernel opera los núcleos a 1,008 MHz fijos y Pandora OS detiene las cámaras por seguridad a `80.0 °C` (`THERMAL_STOP`). Con disipación pasiva se mantiene estable alrededor de `67–70 °C`. |
| **1** | **Hub USB 2.0 de 4 puertos** | Controlador **Terminus Technology (`FE1.1s` USB 2.0 Hub)** compacto / placa desnuda para integración | Conecta las 3 cámaras al bus USB Host de la Walnut Pi manteniendo rutas físicas persistentes en `/dev/v4l/by-path`:<br>• **Puerto físico 1 (`USB 1.2`) → Boca (`mouth`)**<br>• **Puerto físico 2 (`USB 1.3`) → Ojo 1 (`eye1`)**<br>• **Puerto físico 3 (`USB 1.4`) → Ojo 2 (`eye2`)** |

---

## 2. Cámaras e Iluminación Infrarroja (IR)

| Cant. | Componente | Especificación Verificada | Notas Críticas de Montaje |
| :---: | :--- | :--- | :--- |
| **3** | **Módulos de cámara USB UVC GC0308** | Sensor **GalaxyCore GC0308** con puente USB UVC Microdia (`VID:PID 0c45:6366`), salida nativa **MJPEG `640×480`** (~25–30 FPS reales), tamaño micro para visor VR | • **2 cámaras oculares (`USB 1.3` y `1.4`):** versión sensible a infrarrojos (sin filtro de corte IR).<br>• **1 cámara facial/boca (`USB 1.2`):** lente orientada a nariz, labios, mandíbula y mejillas. |
| **Set** | **Iluminación Infrarroja (IR) ~850 nm + Limitación de Corriente Verificada** | En el prototipo de referencia se emplean cámaras USB **`GC0308` con emisores LED IR de `~850 nm`** *(el valor exacto de la resistencia limitadora SMD varía según el proveedor/lote de la placa y **no debe presuponerse sin medirlo**)* | **SEGURIDAD ÓPTICA OBLIGATORIA:** Antes de usar cualquier cámara o anillo IR cerca de los ojos, inspecciona la hoja de datos del emisor y **mide físicamente con multímetro la resistencia limitadora real y la corriente directa ($I_F$)** para verificar que cumple límites seguros de exposición fotobiológica ocular (IEC 62471). Nunca sustituyas ni puentees resistencias para subir brillo a ojo. Consulta `legal/DIY_SAFETY_ES.txt`. |

---

## 3. Alimentación y Cableado

| Cant. | Componente | Especificación Verificada | Notas Críticas de Montaje |
| :---: | :--- | :--- | :--- |
| **1** | **Fuente de alimentación 5 V USB-C o Batería VR** | Salida regulada **5 V DC / mínimo 2.5 A – 3.0 A** (compatible con baterías de correa VR como **BOBOVR**, validada en prueba continua) | Usar un cable USB-C de buena sección y baja caída de tensión. Evitar cables excesivamente largos o finos que provoquen subtensión en el hub USB. |
| **1** | **Cable USB-C de alimentación** | USB-C macho en ángulo o recto según encaminamiento en la correa del visor | Asegurar alivio de tensión (*strain relief*) para que un tirón del cable no desprenda la cápsula magnética. |
| **Varios** | **Hilos finos siliconados / FPC y aislamiento** | Conductores flexibles AWG 28–30 para USB interno (5V, GND, D+, D−), tubo termorretráctil y cinta Kapton | Trenzar los pares diferenciales `D+` / `D−` de cada cámara USB 2.0 y aislar completamente la PCB del hub y la Walnut Pi. |

---

## 4. Carcasa Impresa en 3D y Herrajes Mecánicos (`Revisión R2`)

Piezas diseñadas para el sistema de cápsula cerrada con microSD protegida y anclaje por cuña fija + cierre magnético liberable:

| Cant. | Pieza / Herraje | Archivo / Medida Exacta | Notas de Impresión y Montaje |
| :---: | :--- | :--- | :--- |
| **1** | **Cápsula principal** | `CAPSULA_SD_R2.stl` (`73.70 × 36.15 × 15.45 mm` cerrada) | Común para Quest 2 y Quest 3. Imprimir con la base plana sobre la cama e interior hacia arriba (4 perímetros, capa `0.16–0.20 mm`). Insertar la microSD en la Walnut Pi **antes** de cerrar la cápsula. |
| **1** | **Tapa superior** | `TAPA_SD_R2.stl` | Imprimir con la cara exterior plana sobre la cama y postes hacia arriba (4 perímetros). |
| **1** | **Bracket de anclaje al visor** | `BRACKET_Q3_R2.stl` *(Meta Quest 3)* **o** `BRACKET_Q2_R2.stl` *(Meta Quest 2)* | Imprimir apoyado sobre su cara lateral plana (5 perímetros recomendados, boquilla `0.4 mm`, PLA de buena adherencia entre capas o PETG/PLA+). No mezclar piezas R1 con R2. |
| **4** *(o 6)* | **Imanes de neodimio** | Cilíndricos **Ø6 × 2 mm** *(alojamientos diseñados a Ø6.2 × 2.1 mm)* | **4 imanes** para un conjunto (2 en la cápsula + 2 en el bracket). **6 imanes** si imprimes ambos brackets (Q2 y Q3) para compartir la misma cápsula. **Verificar polaridad antes de pegar** con una película fina de cianoacrilato/epoxi sin invadir la superficie de asiento. |
| **4** | **Tornillos de cierre de tapa** | Tornillería fina para plástico según los 4 postes originales de la tapa | No apretar en exceso para no pasar la rosca en el termoplástico. |
| **2–3** | **Soportes/monturas internas de cámaras** | Soportes oculares (L/R) y soporte inferior de cámara de boca compatibles con tu interfaz facial de Quest 2 / Quest 3 | Deben quedar firmes sin rozar los párpados ni bloquear el ajuste IPD de las lentes del visor. |

---

## 5. Herramientas Necesarias y Equipo del Usuario

- **Para grabar Pandora OS:**
  - Lector USB de tarjetas microSD.
  - Software gratuito de grabación: **balenaEtcher**, **Raspberry Pi Imager** o **Rufus** (modo *DD*).
- **Para ejecutar Pandora Trinity:**
  - **PC Windows 10/11 x64** conectado al mismo router doméstico que la Walnut Pi (Wi-Fi de **2.4 GHz** disponible en el router para la Walnut Pi; redes empresariales WPA-Enterprise/802.1X o portales cautivos de hotel no están soportados).
  - **Tarjeta gráfica NVIDIA** compatible con **CUDA 12.9 / cuDNN 9** (recomendada; incluye respaldo en CPU).
  - **Visor PCVR** con sesión OpenXR activa, sonido habilitado en el visor (necesario para las señales auditivas de calibración con ojos cerrados) y al menos **1 mando VR** encendido.
