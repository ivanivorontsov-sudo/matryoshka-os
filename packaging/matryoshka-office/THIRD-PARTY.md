# Сторонние библиотеки «Матрёшки Офис»

Свой код пакета — GPL-3.0-only, copyright Иван Воронцов, 2026.
LibreOffice не является основой редактора и не вызывается из этих программ.
Ниже только открытые библиотеки, совместимые с GPL-3.0. Их лицензии сохраняются за ними.

## Python и настольные зависимости (Linux .deb и Windows .exe)

| Библиотека | Зачем | Лицензия | Как попадает в пакет |
|---|---|---|---|
| PyQt6, PyQt6-Qt6, PyQt6-sip, PyQt6-WebEngine | окна, таблицы, сцена слайдов, встроенный веб-просмотр | GPL-3.0 (привязки) / LGPL-3.0 (Qt) | пакеты Debian / wheels в установщике Windows |
| lxml | правка XML OOXML на месте, без переписывания чужих частей | BSD-3-Clause | `python3-lxml` / wheel |
| python-docx | новый документ .docx и вставка рисунков (DrawingML) | MIT | `python3-docx` / wheel |
| openpyxl, et-xmlfile | книга .xlsx: ячейки, стили, фильтры, формулы, диаграммы | MIT | `python3-openpyxl` / wheel |
| python-pptx 1.0.2 | слайды, макеты, фигуры, таблицы, диаграммы, заметки | MIT | `vendor` / wheel |
| XlsxWriter 3.3.1 | зависимость python-pptx | BSD-2-Clause | `vendor` / wheel |
| formulas 1.3.4 | вычисление формул .xlsx | EUPL-1.1+ (совместима с GPL-3.0) | `vendor` / wheel |
| schedula 1.6.15 | зависимость formulas | EUPL-1.1+ | `vendor` / wheel |
| numpy, scipy, numpy-financial 1.0.0 | массивы, статистика и финансовые функции для formulas | BSD-3-Clause | Debian / `vendor` / wheel |
| python-dateutil | даты в формулах | Apache-2.0 / BSD-3-Clause | Debian / wheel |
| regex | регулярные выражения formulas | Apache-2.0 | Debian / wheel |
| tqdm | зависимость formulas | MPL-2.0 / MIT | Debian / wheel |
| Pillow | обработка изображений в документах | HPND / MIT-CMU | Debian / wheel |
| reportlab | экспорт PDF с открытыми кириллическими шрифтами | BSD-3-Clause | Debian / wheel |
| odfpy | чтение и запись ODT, ODS, ODP | Apache-2.0 / GPL-2.0+ | Debian / wheel / APK |
| olefile, xlrd, xlwt | потоки старых бинарных форматов .doc/.xls/.ppt | BSD-2-Clause / BSD-3-Clause | Debian / wheel / APK |
| oletools 0.60.2, pcodedmp 1.2.6 | извлечение текста макросов | BSD-2-Clause / GPL-3.0 | `vendor` / wheel |
| pyparsing, colorclass, msoffcrypto-tool | зависимости oletools и расшифровки | MIT | `vendor` / wheel |
| cryptography, cffi, pycparser | криптография для зашифрованных файлов | Apache-2.0 / BSD-3-Clause / MIT | Debian / wheel |
| certifi, defusedxml, typing_extensions, six, chardet, charset-normalizer, pytz, tzdata, colorama, click, easygui | вспомогательные зависимости Python-стека | MPL-2.0 / PSF-2.0 / MIT / BSD-3-Clause / Apache-2.0 | wheels в установщике Windows |
| pynsist, NSIS | сборка установщика Windows | MIT / zlib-libpng | инструменты сборки |

## Зависимости Android APK

| Компонент | Зачем | Лицензия |
|---|---|---|
| Chaquopy | встроенная среда Python 3.12 в Android | MIT |
| AndroidX AppCompat, Activity, WebKit | системная оболочка и WebView | Apache-2.0 |
| Kotlin Standard Library | код оболочки MainActivity.kt | Apache-2.0 |
| lxml, certifi, python-docx, openpyxl, python-pptx, XlsxWriter, Pillow, olefile, xlrd, xlwt, python-dateutil, et-xmlfile, typing_extensions, defusedxml, odfpy | обработка документов на устройстве | BSD / MIT / MPL-2.0 / HPND / Apache-2.0 / PSF-2.0 |

Геометрия фигур (`slidegeom.py`) и отрисовка диаграмм (`slidechart.py`, `slidepaint.py`, `index.html`) написаны самостоятельно по открытой спецификации ECMA-376 / ISO/IEC 29500 без заимствования закрытого кода.

Исходники библиотек из Debian: https://sources.debian.org/ и https://snapshot.debian.org/.
Исходники Python-пакетов: https://pypi.org/.
Текст лицензии GPL-3.0-only прилагается в файле `LICENSE`.

Телеметрии нет: приложение само никуда не обращается.

## Открытые шрифты в комплекте

Тексты лицензий лежат в каталоге `matryoshka_office/fonts/licenses/`. Закрытые шрифты не включаются.

| Семейство | Назначение | Лицензия | Первоисточник |
|---|---|---|---|
| Liberation Sans, Liberation Serif, Liberation Mono | основные открытые шрифты с кириллицей | SIL Open Font License 1.1 | https://github.com/liberationfonts/liberation-fonts/blob/main/LICENSE |
| Carlito | открытый шрифт с кириллицей по умолчанию | SIL Open Font License 1.1 | https://github.com/google/fonts/blob/main/ofl/carlito/OFL.txt |
| PT Sans, PT Serif | открытые кириллические шрифты ParaType | SIL Open Font License 1.1 | https://github.com/google/fonts/blob/main/ofl/ptsans/OFL.txt |
| DejaVu Sans, DejaVu Serif, DejaVu Sans Mono | открытые шрифты с кириллицей и математическими символами | Bitstream Vera / DejaVu License | https://github.com/dejavu-fonts/dejavu-fonts/blob/master/LICENSE |
