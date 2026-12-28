# Pandora Trinity · R15 RC1

**Inventario de revisión / Review inventory**

Trinity usa Classic para pupila, RITNet para párpados y Babble para boca. Los avisos del código heredado se conservan aunque no sea el motor activo. El alcance final depende de los archivos efectivamente distribuidos.

Trinity uses Classic for pupil tracking, RITNet for eyelids and Babble for the mouth. Legacy code retains its notices. Final scope depends on the files actually shipped.

## RITNet

[Aayush Kr Chaudhary and contributors](https://github.com/AayushKrChaudhary/RITnet) · MIT. See licenses/MIT_RITNET.txt for attribution and terms. The application runs a converted FP16 ONNX model with aspect-preserving input. The original checkpoint and the converted model are different files. Conversion provenance and redistribution scope remain under review.

## Project Babble 2.0.5

[Project Babble](https://github.com/Project-Babble/ProjectBabble/tree/v2.0.5) · the bundled license file BABBLE_205_LICENSE.txt reproduces the project's Apache-2.0 text. Pandora adapted preprocessing and mapping of 45 outputs for ONNX Runtime and OSC. The original ONNX file matches the tagged upstream file. The project metadata also references MIT. Confirmation of the terms for the weights and adapted portions is pending.

## Legacy code

JEOresearch/EyeTracker · MIT. See JEO_EyeTracker_NOTICE.md and JEO_EyeTracker_LICENSE.txt. Legacy references and code for GazeML and XVERSE retain notices under licenses/MIT_GAZEML.txt and licenses/APACHE_2_0_XVERSE.txt. Their model weights are excluded from R15 RC1.

## Libraries and VR

Python, PySide6, Qt, NumPy, OpenCV and its third-party codecs, ONNX Runtime GPU, NVIDIA runtime libraries, zeroconf, python-osc, pySerial and supporting libraries have separate terms. License texts gathered for review are under licenses/Python, licenses/Qt, licenses/numpy and licenses/opencv-python. Qt is under review for use on the LGPLv3 path. No commercial Qt entitlement or final compliance is asserted.

The Observatory uses Unity 2022.3.22f1, Input System 1.7.0, OpenXR 1.14.1, XR Management 4.4.0, Core Utilities 2.3.0 and Legacy Input Helpers 2.1.10. See licenses/Unity for package licenses and corresponding notices. Unity player redistribution and assets require separate verification.

La licencia de Pandora respeta los derechos que otorgue cada componente. Este inventario interno no constituye autorización de distribución. / Pandora's terms preserve each component's rights. This internal inventory does not constitute clearance for distribution.
