# Política de Seguridad (`SECURITY.md`)

## 1. Reporte Privado de Vulnerabilidades

Si descubres una vulnerabilidad de seguridad en **Pandora Trinity** o **Pandora OS**, por favor **no abras un Issue público** con detalles explotables.

Envía un reporte privado a **Descendant (México)** mediante:
- **GitHub Private Vulnerability Reporting** en la pestaña **Security → Report a vulnerability** de este repositorio oficial *(recomendado)*, o el canal oficial de contacto directo publicado en el perfil del repositorio.

Incluye, en la medida de lo posible, la versión exacta (`Pandora Trinity v1.5.4e R15`, `Pandora OS v0.3.3`), pasos para reproducir el problema y el impacto observado. No adjuntes credenciales Wi-Fi reales, perfiles personales ni capturas de cámara de usuarios.

---

## 2. Modelo de Seguridad de Red Local (Pandora OS & Cámaras MJPEG)

- **Uso exclusivo en redes domésticas privadas de confianza:** Cuando Pandora OS se encuentra en estado `CONNECTED`, transmite los tres flujos de vídeo (`/api/v1/public/streams/mouth.mjpeg`, `eye1.mjpeg`, `eye2.mjpeg`) por **HTTP local sin cifrado TLS ni tokens** para minimizar la latencia y el calor en el SoC H618, rechazando conexiones fuera de la subred LAN privada o durante el modo `Pandora-Setup-Local`.
- **Nunca expongas la Walnut Pi a Internet** (no abras puertos / *port forwarding* ni DMZ hacia el dispositivo en tu router) y evita conectarla a redes Wi-Fi públicas o compartidas con desconocidos, ya que otros equipos dentro de la misma subred local podrían abrir las URLs de cámara.
- **Descubrimiento estricto en Windows:** `Pandora Trinity` valida estrictamente los anuncios LAN (`PANDORA_HELLO`) usando únicamente la IP privada de origen observada y rutas fijas `/api/v1/public/streams/{mouth,eye1,eye2}.mjpeg`, ignorando URLs arbitrarias o credenciales externas anunciadas en paquetes UDP.

---

## 3. Controles de Privacidad en Pandora Trinity R15

- **OSC desactivado por defecto:** Ningún dato real de ojos o boca se envía por OSC tras instalar la aplicación hasta que el usuario activa explícitamente el permiso en **Ajustes** (y la casilla del perfil ocular validado en Trinity).
- **Emisor PEP por sesión:** La retransmisión del *Pandora Expression Protocol* en *Expression Studio* nunca hereda el estado activado entre sesiones; debe habilitarse manualmente en cada sesión.
- **Capturas diagnósticas de un solo uso:** Los volcados automáticos ante fallos nunca toman fotografías de las cámaras. Adjuntar una imagen en el *Panel de Diagnóstico* requiere marcar la casilla expresamente para la siguiente marca manual (`F8`), restableciéndose de inmediato.

---

## 4. Seguridad Física, Térmica y Óptica (DIY / Infrarrojos)

- **Protección térmica en Pandora OS:** El servicio de vídeo monitoriza todas las zonas térmicas del SoC cada 2 segundos y detiene las cámaras automáticamente si se alcanzan **`80.0 °C`** (`THERMAL_STOP`). Es obligatorio instalar un disipador pasivo adecuado sobre el SoC Allwinner H618.
- **Radiación infrarroja (IR):** La luz infrarroja cercana a los ojos puede ser invisible y aun así peligrosa si carece de limitación adecuada de corriente e irradiancia. Todo constructor DIY o fabricante de terceros debe cumplir las advertencias de `legal/DIY_SAFETY_ES.txt` / `legal/DIY_SAFETY_EN.txt`.
