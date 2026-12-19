# Third-party notices

Code in this repository that was not written for it. Each keeps the licence it
came with; `LICENSE` (MIT) covers our code only.

| Component | Version | Licence | Licence text |
|---|---|---|---|
| [ECharts](https://github.com/apache/echarts) | 5.4.3 | `Apache-2.0` | `viewer/lib/echarts.min.js.LICENSE.txt` |
| [ZRender](https://github.com/ecomfe/zrender) | 5.4.4, bundled inside ECharts | `BSD-3-Clause` | same file, after the Apache text |
| Microsoft helper notice | bundled inside ECharts | permissive, no SPDX id given | same file, at the end |
| [marked](https://github.com/markedjs/marked) | 18.4.1 | `MIT` | `viewer/lib/marked.esm.js.LICENSE.txt` |

Both licence texts were added beside their files rather than linked: the
Apache licence requires the text to travel with the work, and neither minified
file carried more than a header pointing at a URL.

marked's own licence file is listed by GitHub as `NOASSERTION` because it holds
two notices: MIT for marked itself, and John Gruber's original Markdown notice,
which is BSD-style. Both are reproduced.

## What is not here

**No font is vendored.** `viewer/tokens.css` names Manrope first and falls back
to `system-ui`, and the repository holds no font file and no `@font-face` rule,
so a reader without Manrope installed sees their system font. Nothing is
redistributed, so nothing is licensed here.

Nothing else in the repository is copied code. Every tracked source file
outside `viewer/lib/` was checked for a copyright notice, an SPDX tag or a
licence header, and none carries one.
