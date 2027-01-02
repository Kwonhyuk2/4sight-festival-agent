# Third-Party Notices

4Sight v0.5 includes the following open-source components in its native desktop bundle.

## Calendar thumbnail references

The references below identify optional thumbnails used in local previews only. These image files are not included in the public repository or its builds. The original images remain subject to the source's terms; no open redistribution license is asserted for them.

- 2026 어천절 대제전, 현장 사진: [고향신문](https://m.ghcyy.kr/view.php?idx=20142).
- 2026 S1472 어린이주간, 공식 포스터: [관악문화재단](https://gfac.or.kr/site/main/performance/FESTIVAL/view/310).
- 2026 관악 책빵축제, 현장 사진: [관악문화재단](https://gfac.or.kr/site/main/content/festival_spring01_2026?tab=01&tab2=01).
- 2026 D.FESTA 거리공연축제, 공식 홍보 이미지: [한국소극장협회](https://www.d-festa.com/).
- 2026 평창송어축제, 현장 사진: 평창군 제공, [뉴시스 보도](https://www.newsis.com/view/NISX20260109_0003471572).
- 2026 홍천강 꽁꽁축제, 현장 사진: 신미식, [홍천문화재단 사진공모전](https://www.hccf.or.kr/Home/H40000/H40500/H40504/boardView?board_key=2305&page=1).
- 2026 얼음나라화천 산천어축제, 현장 사진: 김진환, [뉴스1](https://www.news1.kr/society/general-society/6035053).

## QtAwesome 1.4.2

- Project: https://github.com/spyder-ide/qtawesome
- Copyright: © 2015 The Spyder development team and contributors
- License: MIT
- Use in 4Sight: native navigation, action, metric, and workflow icons

QtAwesome bundles the icon-font files listed below. 4Sight copies those files unchanged because QtAwesome validates and loads the complete bundled set at runtime.

| Bundled font | Copyright / attribution | License |
|---|---|---|
| Font Awesome 5.15.4 and 6.7.2 | Fonticons, Inc. and Font Awesome contributors | SIL Open Font License 1.1 |
| Elusive Icons 2.0 | © 2015–2016 Team Redux | SIL Open Font License 1.1 |
| Material Design Icons 5.9.55 and 6.9.96 | Pictogrammers / Material Design Icons contributors | Apache License 2.0 |
| Phosphor 1.3.0 | Helena Zhang, Tobias Fried, and Phosphor contributors | MIT License |
| Remix Icon 2.5.0 | Remix Design contributors | Apache License 2.0 |
| Microsoft Codicons 0.0.36 | Microsoft Corporation and contributors | Creative Commons Attribution 4.0 International |

4Sight currently renders only Font Awesome 5 Solid glyphs, but preserves notices for the complete QtAwesome font payload. No bundled font has been modified. Full license texts are included beside this notice in `licenses/SIL-OFL-1.1.txt`, `licenses/Apache-2.0.txt`, and `licenses/CC-BY-4.0.txt`. QtAwesome's upstream attribution is available at https://github.com/spyder-ide/qtawesome#license.

### QtAwesome MIT License

Copyright (c) 2015 The Spyder development team

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.

## pyqtgraph 0.13.7

- Project: https://github.com/pyqtgraph/pyqtgraph
- Copyright: © 2012 University of North Carolina at Chapel Hill; Luke Campagnola
- License: MIT
- Use in 4Sight: native low–point–high demand range and operating-capacity visualization

### pyqtgraph MIT License

Copyright (c) 2012 University of North Carolina at Chapel Hill
Luke Campagnola

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.

## PySide6 / Qt 6.8.3 and shiboken6 6.8.3

- Projects: https://wiki.qt.io/Qt_for_Python and https://www.qt.io/
- Copyright: The Qt Company Ltd. and other contributors
- License options in the distributed wheel: GNU Lesser General Public License v3, GNU General Public License v2, or GNU General Public License v3
- Use in 4Sight: native application framework, widgets, charts, platform integration, and Python/C++ binding runtime

4Sight uses the dynamically linked framework files supplied by the official PySide6 wheels and does not modify Qt or shiboken. Full relevant license texts are included in `licenses/LGPL-3.0.txt`, `licenses/GPL-2.0.txt`, and `licenses/GPL-3.0.txt`. Qt source and license information is available from https://www.qt.io/download-open-source and https://code.qt.io/.

## Python 3.9

- Project: https://www.python.org/
- Copyright: Python Software Foundation and contributors
- License: Python Software Foundation License 2.0
- Use in 4Sight: embedded Python runtime and standard library

The full license text is included in `licenses/Python-2.0.txt`.

## NumPy 2.0.2

- Project: https://numpy.org/
- Copyright: NumPy Developers and third-party numerical-library contributors listed in the supplied license file
- License: BSD-3-Clause with bundled third-party notices
- Use in 4Sight: numerical array runtime used by pyqtgraph

The complete upstream wheel license, including third-party attributions, is included in `licenses/NumPy-LICENSE.txt`.

## QtPy 2.4.3

- Project: https://github.com/spyder-ide/qtpy
- Copyright: Spyder Project Contributors
- License: MIT
- Use in 4Sight: Qt binding compatibility layer loaded by QtAwesome

The full license text is included in `licenses/QtPy-LICENSE.txt`.

## PyInstaller 6.22.3 bootloader

- Project: https://pyinstaller.org/
- Copyright: PyInstaller Development Team and contributors
- License: GNU General Public License v2 with the PyInstaller bootloader exception
- Use in 4Sight: native executable bootloader and application bundle assembly

The complete upstream `COPYING.txt`, including the bootloader exception, is included in `licenses/PyInstaller-COPYING.txt`.

## Report benchmark photography · Wikimedia Commons

The report viewer includes three photographs of real Korean festivals as planning benchmarks. They are not photographs of the event currently being planned by 4Sight and must not be used as evidence of that event, its location, participants, or operating results.

| Asset | Photographer | Source | License |
|---|---|---|---|
| Andong Mask Dance Festival 2006 / Hahoe Folk Village | Robert | https://commons.wikimedia.org/wiki/File:Andong_Mask_Dance_Festival_2006-01.jpg | CC BY 3.0 |
| Jinju Namgang Lantern Festival | Asfreeas | https://commons.wikimedia.org/wiki/File:Jinju_namgang_lantern_festival_castle_Beacon_lantern.jpg | CC BY-SA 3.0 |
| Seoul Lantern Festival 2014 | travel oriented | https://commons.wikimedia.org/wiki/File:Seoul_Lantern_Festival_2014.jpg | CC BY-SA 2.0 |

- Use in 4Sight: report cover and clearly labelled actual-festival benchmark gallery
- Modifications: originals were resized for offline application display; no substantive content edits were made.

The complete license texts are included in `licenses/CC-BY-3.0.txt`, `licenses/CC-BY-SA-3.0.txt`, and `licenses/CC-BY-SA-2.0.txt`.

## 4Sight application source

The application source is licensed under the MIT License. A copy is included in `licenses/4Sight/LICENSE` inside the native bundle.
