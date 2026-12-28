# Guía de Contribución (`CONTRIBUTING.md`)

¡Gracias por interesarte en mejorar **Pandora Trinity**! Este proyecto es de código abierto bajo licencia **GNU GPL v3.0 (`GPL-3.0`)**, mantenido por **Descendant (México)**.

---

## 1. Cómo preparar el entorno de desarrollo local (Windows 10/11 x64)

1. Instala **Python 3.11 (64 bits)** y controladores recientes para tu GPU NVIDIA (opcional si pruebas en CPU).
2. Descarga los modelos ONNX verificados (`babble_205.onnx`, `ritnet_original_fp16.onnx`) y el reproductor `PandoraObservatory.exe` desde el último [Release oficial](https://github.com/LuoX1a/Pandora-Trinity/releases/latest) (o compila `unity/ObservatorioVR` con Unity `2022.3.22f1`) y colócalos bajo `runtime/`:
   - `runtime/models/babble_205.onnx`
   - `runtime/models/ritnet_original_fp16.onnx`
   - `runtime/observatory_vr/PandoraObservatory.exe`
3. Ejecuta `PREPARAR_PANDORA_TRINITY.bat` o instala dependencias en un entorno virtual:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-trinity-runtime.txt -r requirements-trinity-gpu.txt
   ```
4. Ejecuta la suite de pruebas antes de abrir un Pull Request:
   ```powershell
   python -B -m unittest discover -s tests
   python -B tools/check_release_languages.py
   ```

---

## 2. Normas para Pull Requests e Issues

- **Sin datos privados ni credenciales:** Nunca incluyas direcciones IP privadas de red personal, contraseñas Wi-Fi, claves de firma (`.pfx`/`.key`), grabaciones biométricas ni fotografías de ojos/boca sin anonimizar en Issues ni commits.
- **Compatibilidad multilingüe (`ES`, `EN`, `JA`, `ZH`, `DE`):** Cualquier texto nuevo visible en la interfaz debe registrarse en los 5 idiomas y pasar `tools/check_release_languages.py`.
- **Seguridad óptica IR:** Las contribuciones sobre hardware DIY o documentación óptica deben respetar [`legal/DIY_SAFETY_ES.txt`](./legal/DIY_SAFETY_ES.txt) y evitar recomendaciones no verificadas de corriente o potencia IR.
- **Licencia de las aportaciones:** Al enviar un Pull Request, aceptas que tus contribuciones de código queden licenciadas bajo **GNU GPL v3.0** conforme al archivo [`LICENSE`](./LICENSE).
