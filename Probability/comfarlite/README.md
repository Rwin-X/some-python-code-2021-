
# COMFAR Lite

Independent, educational feasibility-analysis tool in the style of UNIDO's COMFAR III
(not affiliated with UNIDO, no COMFAR code or data used). English UI with a full Persian
(RTL) mode and a side-by-side English | Persian report.

Run:      pip install -r requirements.txt && python -m comfar_lite
Test:     QT_QPA_PLATFORM=offscreen python -m pytest
Persian:  install the Vazirmatn font for best rendering (falls back to Tahoma / system fonts).

Layout: comfar_lite/core (no Qt: model, calc, finance, sensitivity, i18n, report),
comfar_lite/ui (kit + views). License note: PyQt6 is GPLv3 or commercial; license this
project GPL-3.0 if you distribute it, or port to PySide6 (LGPL).
