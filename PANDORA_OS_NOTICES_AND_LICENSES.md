# Pandora OS (`v0.3.3 Minimal Stable`) — Open Source Notices & Source Code Offer

`Pandora OS` for the **Pandora IVY MKIV** hardware module (Walnut Pi ZeroW / Allwinner H616–H618 ARM64) is a specialized operating system image built upon **Debian GNU/Linux 12 (Bookworm)** and the **Walnut Pi Linux 6.1.31 BSP**.

---

## 1. Pandora / IVY User-Space Services (Descendant)

The user-space management, discovery, setup portal, physical recovery button (`KEY`), and MJPEG camera streaming daemons located under `/opt/ivy/` and `/etc/pandora/` are original components developed by **Descendant** (Mexico) for the Pandora / IVY ecosystem.

They execute as independent user-space Python processes communicating over standard operating system interfaces (HTTP, V4L2 user-space ioctls, D-Bus, and sysfs) and are governed by the **Pandora Trinity / IVY Terms and Usage Policy** (or the explicit license header accompanying those files if published separately).

---

## 2. Linux Kernel, Bootloader, and Debian GNU/Linux System Components

`Pandora_OS_IVY_MKIV_v0.3.3_MINIMAL_STABLE.img` redistributes unmodified open-source system packages from Debian 12 (`arm64`) and the Walnut Pi board support package, which remain governed by their respective free and open-source licenses, including:

- **Linux Kernel `6.1.31` (sun50i-h616 / Walnut Pi BSP):** Licensed under the **GNU General Public License v2.0 only (`GPL-2.0-only`)** with the Linux-syscall-note exception.
- **Das U-Boot Bootloader:** Licensed under **`GPL-2.0-or-later`**.
- **Video4Linux Utilities (`v4l-utils 1.22.1-5`, `v4l2-ctl`, `libv4l-0`, `libv4lconvert0`, `libv4l2rds0`):** Tools licensed under **`GPL-2.0-or-later`**; libraries licensed under **`LGPL-2.1-or-later`**.
- **System & Networking Daemons:**
  - `systemd` / `udev` (**`LGPL-2.1-or-later`**)
  - `NetworkManager` (**`GPL-2.0-or-later`**)
  - `dnsmasq` (**`GPL-2.0-only` or `GPL-3.0-only`**)
  - `wpa_supplicant` (**`BSD-3-Clause`**)
  - `avahi-daemon` (**`LGPL-2.1-or-later`**)
  - `dbus` (**`AFL-2.1` or `GPL-2.0-or-later`**)
  - `OpenSSH` (**BSD / OpenSSH License**)
  - `Python 3.11` (**PSF-2.0**)

Full license texts and per-package copyright notices are installed inside the image under `/usr/share/doc/*/copyright` and `/usr/share/common-licenses/`.

---

## 3. Corresponding Source Code & Written Offer (GPLv2 / GPLv3 / LGPL)

In compliance with the GNU General Public License (GPL v2 / v3) and GNU Lesser General Public License (LGPL v2.1 / v3):

1. **Upstream Debian 12 (Bookworm) Sources:** Available from the official Debian archive (`https://deb.debian.org/debian/pool/` and `https://snapshot.debian.org/`).
2. **Walnut Pi Linux `6.1.31` & Bootloader Sources:** Derived from the official Walnut Pi V2.6.0 Debian 12 Server BSP (`https://github.com/walnutpi`).
3. **Written Offer for Complete Corresponding Source:**  
   For a period of at least **three (3) years** from the date of distribution of `Pandora_OS_IVY_MKIV_v0.3.3_MINIMAL_STABLE`, **Descendant (Mexico)** will provide, upon request, a complete machine-readable copy of the corresponding source code for all GPL/LGPL-licensed packages included in the image.  
   - **Contact for source code requests:** Open a `"GPL Source Request"` issue or use the official contact channel listed on the official Pandora Trinity GitHub repository by **Descendant**.
