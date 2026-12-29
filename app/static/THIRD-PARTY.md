# Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
#
# This file is part of the paiku project.
#
# paiku is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# paiku is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with paiku. If not, see <https://www.gnu.org/licenses/>.

<!--
Read with `scripts/check_third_party.py`, which enforces it. This is the only file that says
which of these came from where; a table nothing checks drifts, and a notice nobody can locate is
indistinguishable from no notice at all.

One thing this file must not be read as saying: that any of these licences is incompatible with
paiku's. None of them is. MIT, BSD and Apache-2.0 are one-way compatible with AGPL-3.0 — you may
combine AGPL code with them and distribute the combined work under AGPL-3.0, and the vendored
parts keep their own terms and their own copyright. What those licences require is that their
copyright and permission notices travel with the code, which is what the "notice" column below
is about and what the gate checks.

A licence-incompatible bundle would be a different table entirely: the point of this one is that
every entry is compatible, and the obligation on each is attribution.
-->

## Vendored code

| File | What | Version | Licence | Notice |
| --- | --- | --- | --- | --- |
| `script/apexcharts.js` | [ApexCharts](https://apexcharts.com/) | 3.45.0 | MIT, and MPL 2.0 for the parts derived from Mozilla code | in file, first 8 lines |
| `script/bootstrap-table.min.js` | [bootstrap-table](https://github.com/wenzhuo42/bootstrap-table) | 1.21.4 | MIT | in file, first line |
| `script/cookiealert.js` | [Bootstrap Cookie Alert](https://github.com/Wruczek/Bootstrap-Cookie-Alert) | — | MIT | in file |
| `script/daterangepicker.js` | [daterangepicker](https://github.com/dangranger/daterangepicker) | 3.1 | MIT | in file, first 7 lines |
| `script/moment.min.js` | [Moment.js](https://momentjs.com/) | 2.24.0 | MIT | **added 0.11.0** — see below |
| `script/index.js` | [Start Bootstrap Grayscale](https://startbootstrap.com/theme/grayscale) | 7.0.5 | MIT | in file, first 5 lines |
| `script/paiku.js` | Start Bootstrap SB Admin, modified | 7.0.5 | MIT | in file, first 5 lines |
| `style/bootstrap-table.min.css` | bootstrap-table | 1.21.4 | MIT | in file, first line |
| `style/cookiealert.css` | Bootstrap Cookie Alert | — | MIT | in file, first 5 lines |
| `style/daterangepicker.css` | daterangepicker | 3.1 | MIT | **added 0.11.0** — see below |
| `style/paiku.css` | Start Bootstrap SB Admin, modified | 7.0.5 | MIT | in file, first 6 lines |
| `style/styles.css` | [Bootstrap](https://getbootstrap.com/) | 5.1.3 | MIT | in file, lines 5-11 |

The two Start Bootstrap derivatives are paiku's own edits of an MIT template. The upstream notice
is kept, which is what MIT asks for; paiku's changes to them are paiku's, and the AGPL covers
the file as a whole.

### The two notices that were missing

`moment.min.js` and `daterangepicker.css` carried **no licence notice at all** — no copyright, no
licence identifier, no version, nothing anywhere in either file. Everything else in the table above
had one.

`moment.min.js` was not stripped by paiku. The file is byte-for-byte identical to
`moment@2.24.0/min/moment.min.js` as published, sha256 `e22419e8…`, and Moment.js 2.24.0 ships
**no in-file notice in either build** — its licence exists only in the package's `LICENSE` file.
So this is Moment.js's packaging, not a mistake here. It does not change the obligation: MIT
requires the notice in all copies, and the distributor is whoever redistributes, which is paiku.

`daterangepicker.css` is paiku's own omission. Its JavaScript sibling in the same directory
carries a full `@version` / `@author` / `@copyright` / `@license` block; the stylesheet, which
comes from the same upstream project and is shipped to the same browsers, carried nothing.

Both files now open with the upstream copyright line and the MIT permission notice in full. The
code below each banner is unchanged — `scripts/check_third_party.py` verifies the Moment.js bytes
still hash to `e22419e8…`, which is what makes "we only added a banner" a checkable claim rather
than an assurance.

## First-party files under `app/static/`

These are paiku's own and carry the AGPL header, like every other source file. They live under
`app/static/` because that is where the browser looks for them, not because they are vendored.

| File | What |
| --- | --- |
| `script/admin.js` | tenant administration confirmations |
| `script/bills.js` | bill-estimate form behaviour |
| `script/login.js` | demo-login button |
| `script/paiku-datepicker.js` | the Polish date-range picker wrapping Moment.js |
| `style/admin.css` | tenant administration styles |
| `style/colors.css` | the `c-*` colour classes |
| `style/index.css` | landing page styles |

`colors.css` carries a one-line credit to <https://rgbcolorcode.com/> for the colour values'
names. That is a courtesy credit, not a licence: the hex values are not copyrightable.

## Images

| File | Credit | Licence |
| --- | --- | --- |
| `img/crab-nebula-energy-crop.png` | NASA Goddard Photo and Video, *Satellites Find High-Energy Surprises in 'Constant' Crab Nebula* | CC BY 2.0 |
| `img/bulb-art.jpg` | NeoGaboX, *Bombillos de Bajo Consumo // Energy Efficient Light Bulbs* | CC BY 2.0 |
| `img/energy-saving-bulbs.jpg` | Paul Keller, *energy saving lightbulbs* | CC BY 2.0 |
| `img/greener-energy.jpg` | *Energy saving can be easy* | CC0 1.0 |
| `img/bg-sunflowers.jpg` | paiku's own original hero artwork (generated for paiku with Gemini / Nano Banana 3) | AGPL-3.0-or-later |
| `img/cubes.png` | paiku's own; unreferenced | AGPL-3.0-or-later with the project |
| `img/paiku-pickle.png` | paiku's own; unreferenced | AGPL-3.0-or-later with the project |
| `img/paiku-logo-*.png` | paiku's own, generated from `src/img/*.svg` by `setup/compile_svg.sh` | AGPL-3.0-or-later with the project |
| `img/error-404-monochrome.svg` | generated by `setup/compile_svg.sh` | AGPL-3.0-or-later with the project |

The first four carry their credit in the `alt` attribute of the image that uses them, on the
landing page, and `README.md` repeats all four. They came from Openverse and the licence stated
there is the licence stated here. `img/bg-sunflowers.jpg` replaced an earlier uncredited photograph
in 0.19.0 with original artwork generated specifically for paiku and redistributed under
`AGPL-3.0-or-later`.

`cubes.png` and `paiku-pickle.png` are referenced by nothing in the tree. They are kept rather
than deleted because deleting a file is a decision about the design and not a licensing one, and
because `paiku-pickle.png` is plausibly artwork worth keeping.

## Checking it

```sh
python scripts/check_third_party.py
```

Three things, each a failure mode of its own:

1. Every vendored file above carries the notice its entry claims. An entry that stops matching
   its file is the failure this exists to catch — a re-minified bundle, an upgrade that drops the
   banner.
2. Every first-party file under `app/static/` carries the AGPL header.
3. Every image under `app/static/img/` is either credited above or named as first-party, so a new
   uncredited asset is a failure rather than an omission nobody notices.

The gate needs no network. It reads the files and this one.