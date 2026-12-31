# ScanSnap Native component notices

Original project code and additions to the Fujitsu driver are licensed under GPL-3.0-or-later. There is no warranty. See the project LICENSE or GPL-3.0.txt in the app's Contents/Resources/Licenses directory. That directory also contains versions.txt and the upstream notices listed below.

| Component | Licence and included materials |
| --- | --- |
| SANE 1.4.0 scanimage, loader and Fujitsu backend | Upstream GPL-2.0-or-later terms apply to these components, subject to individual file notices. See SANE-COPYING.txt, SANE-LICENSE.txt and SANE-AUTHORS.txt. Some library files have a linking exception. The project does not rely on extending that exception to its changes. |
| libusb | LGPL-2.1-or-later. See libusb-COPYING.txt and libusb-AUTHORS.txt. The USB helper and backend load the shared library dynamically. |
| libpng | PNG Reference Library License version 2 and historical notices in libpng-LICENSE.txt. |
| libjpeg-turbo | The app bundles the libjpeg API library. See README.ijg and jpeg-turbo-LICENSE.md for the IJG terms and associated notices. |

This software is based in part on the work of the Independent JPEG Group.

The project modifies SANE for iX2500 USB acquisition, duplex handling and colour decoding. See ix2500.patch and build-ix2500.sh for the changes, including the native build's isolated configuration and backend search paths. The bundling script relocates Mach-O dependencies and signs the local copies. The Swift executable uses macOS system frameworks, including Vision, SwiftUI and PDFKit.

Project source and build instructions are maintained at [MickFurby/scanner](https://github.com/MickFurby/scanner). For a distributed build, use the corresponding source supplied with that version.
