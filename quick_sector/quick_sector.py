# -*- coding: utf-8 -*-
"""
QuickSector — QGIS Plugin (main entry point)
V2: QDockWidget (ติดข้าง QGIS เหมือน Processing Toolbox)

วิธีใช้:
    ไฟล์นี้คือ quick_sector.py (main plugin class)
    วาง quick_sector_panel.py ไว้ในโฟลเดอร์ plugin เดียวกัน
    ลบ quick_sector_dialog.py และ quick_sector_dialog_base.ui ออกได้เลย
"""

import os
from qgis.PyQt import QtWidgets, QtCore, QtGui
from qgis.PyQt.QtCore import Qt
from qgis.core import QgsApplication

# import panel ที่ refactor แล้ว
from .quick_sector_panel import QuickSectorPanel


class QuickSector:
    """Main plugin class — จัดการ lifecycle และ DockWidget"""

    DOCK_OBJECT_NAME = "QuickSectorDockPanel"   # ใช้ restore position ข้าม session

    def __init__(self, iface):
        self.iface = iface
        self.dock   = None
        self.panel  = None
        self.action = None

    # ══════════════════════════════════════════
    #  QGIS Plugin Interface
    # ══════════════════════════════════════════

    def initGui(self):
        """เรียกโดย QGIS ตอน load plugin"""

        # ── สร้าง Action (toolbar + menu) ─────────
        icon_path = os.path.join(os.path.dirname(__file__), "icon.png")
        icon = QtGui.QIcon(icon_path) if os.path.exists(icon_path) else QtGui.QIcon()

        self.action = QtWidgets.QAction(icon, "QuickSector", self.iface.mainWindow())
        self.action.setCheckable(True)          # ปุ่ม toggle (pressed = panel แสดง)
        self.action.setToolTip("Open QuickSector Panel")
        self.action.triggered.connect(self.toggle_panel)

        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu("&QuickSector", self.action)

        # ── สร้าง DockWidget ───────────────────────
        self._create_dock()

    def unload(self):
        """เรียกโดย QGIS ตอน unload / ปิด QGIS"""
        if self.dock:
            self.iface.mainWindow().removeDockWidget(self.dock)
            self.dock.deleteLater()
            self.dock = None

        self.iface.removePluginMenu("&QuickSector", self.action)
        self.iface.removeToolBarIcon(self.action)

    # ══════════════════════════════════════════
    #  Dock Management
    # ══════════════════════════════════════════

    def _create_dock(self):
        """
        สร้าง QDockWidget แล้วฝัง QuickSectorPanel ไว้ข้างใน

        ทำไมถึงใช้ QDockWidget:
        - dock ซ้าย/ขวาได้ตามใจ user
        - ไม่บัง map canvas
        - QGIS จำตำแหน่งไว้ให้ข้าม session (ผ่าน objectName)
        - resize ได้โดยลาก divider
        """
        mw = self.iface.mainWindow()

        self.dock = QtWidgets.QDockWidget("QuickSector", mw)
        self.dock.setObjectName(self.DOCK_OBJECT_NAME)   # สำคัญ: QGIS restore position จากชื่อนี้

        # อนุญาตให้ dock ได้เฉพาะซ้าย/ขวา (ไม่ลอย หรือ top/bottom)
        self.dock.setAllowedAreas(
            Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea
        )

        # กำหนด minimum width (panel จะ scroll แนวตั้ง ไม่ต้องกว้างมาก)
        self.dock.setMinimumWidth(260)

        # ── panel widget ───────────────────────────
        self.panel = QuickSectorPanel(self.iface, parent=self.dock)
        self.dock.setWidget(self.panel)

        # เพิ่มเข้า main window ที่ฝั่งขวา (default)
        mw.addDockWidget(Qt.RightDockWidgetArea, self.dock)

        # sync สถานะปุ่ม toolbar กับ visibility ของ dock
        self.dock.visibilityChanged.connect(self.action.setChecked)

    def toggle_panel(self, checked):
        """toggle dock visible/hidden"""
        if not self.dock:
            return
        if checked:
            self.dock.show()
            self.dock.raise_()
        else:
            self.dock.hide()
