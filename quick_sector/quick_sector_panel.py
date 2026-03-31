# -*- coding: utf-8 -*-
import math
from qgis.PyQt import QtWidgets, QtCore
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtGui import QColor
from qgis.gui import QgsMapToolEmitPoint, QgsRubberBand
from qgis.core import (
    QgsPointXY, QgsGeometry, QgsFeature, QgsWkbTypes,
    QgsVectorLayer, QgsProject, QgsVectorFileWriter,
    QgsField
)
from qgis.PyQt.QtCore import QVariant


class QuickSectorPanel(QtWidgets.QWidget):

    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface          = iface
        self.azimuth_inputs = []
        self.map_tool       = None
        self.prev_tool      = None
        self._flash_band    = None
        self._flash_timer   = QTimer()
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self._clear_flash)

        self._build_ui()
        self._connect_signals()
        self.toggle_mode()
        self.update_multi_fields()
        self.refresh_export_layers()

    # ══════════════════════════════════════════
    #  BUILD UI
    # ══════════════════════════════════════════

    def _build_ui(self):
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)

        inner = QtWidgets.QWidget()
        self.vbox = QtWidgets.QVBoxLayout(inner)
        self.vbox.setContentsMargins(8, 8, 8, 8)
        self.vbox.setSpacing(5)

        self._build_location_section()
        self._build_mode_section()
        self._build_single_group()
        self._build_multi_group()
        self._build_action_buttons()
        self._build_export_buttons()

        self.vbox.addStretch()
        scroll.setWidget(inner)
        outer.addWidget(scroll)

    def _section_label(self, text):
        lbl = QtWidgets.QLabel(text)
        lbl.setStyleSheet(
            "font-weight: bold; color: #444; font-size: 9px;"
            "padding-top: 4px; padding-bottom: 1px;"
        )
        return lbl

    def _hr(self):
        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.HLine)
        line.setFrameShadow(QtWidgets.QFrame.Sunken)
        return line

    def _small_btn(self, text):
        btn = QtWidgets.QPushButton(text)
        btn.setFixedHeight(24)
        btn.setStyleSheet("QPushButton { font-size:11px; padding:0 6px; }")
        return btn

    def _build_location_section(self):
        self.vbox.addWidget(self._section_label("SITE"))

        self.input_site = QtWidgets.QLineEdit()
        self.input_site.setPlaceholderText("Site Name")
        self.input_site.setFixedHeight(24)
        self.vbox.addWidget(self.input_site)

        ll_row = QtWidgets.QHBoxLayout()
        ll_row.setSpacing(4)
        self.input_lat = QtWidgets.QLineEdit()
        self.input_lat.setPlaceholderText("Latitude")
        self.input_lat.setFixedHeight(24)
        self.input_lon = QtWidgets.QLineEdit()
        self.input_lon.setPlaceholderText("Longitude")
        self.input_lon.setFixedHeight(24)
        ll_row.addWidget(self.input_lat)
        ll_row.addWidget(self.input_lon)
        self.vbox.addLayout(ll_row)

        self.input_radius = QtWidgets.QLineEdit()
        self.input_radius.setPlaceholderText("Radius (m)")
        self.input_radius.setFixedHeight(24)
        self.vbox.addWidget(self.input_radius)

        self.btn_zoom = QtWidgets.QPushButton("🔍  Zoom to Location")
        self.btn_zoom.setFixedHeight(24)
        self.btn_zoom.setStyleSheet(
            "QPushButton { font-size:11px; background:#e8f0fe;"
            " border:1px solid #aac4f5; border-radius:3px; }"
            "QPushButton:hover { background:#c5d8fb; }"
        )
        self.vbox.addWidget(self.btn_zoom)

        self.btn_pick = QtWidgets.QPushButton("📍  Pick Location from Map")
        self.btn_pick.setFixedHeight(24)
        self.btn_pick.setCheckable(True)
        self.btn_pick.setStyleSheet(
            "QPushButton { font-size:11px; background:#e6f4ea;"
            " border:1px solid #93c5a0; border-radius:3px; }"
            "QPushButton:hover { background:#c8e6ce; }"
            "QPushButton:checked { background:#34a853; color:white;"
            " border:1px solid #2d8e47; }"
        )
        self.vbox.addWidget(self.btn_pick)
        self.vbox.addWidget(self._hr())

    def _build_mode_section(self):
        self.vbox.addWidget(self._section_label("MODE"))
        mode_row = QtWidgets.QHBoxLayout()
        self.radio_single = QtWidgets.QRadioButton("Single")
        self.radio_multi  = QtWidgets.QRadioButton("Multi")
        self.radio_single.setChecked(True)
        mode_row.addWidget(self.radio_single)
        mode_row.addWidget(self.radio_multi)
        self.vbox.addLayout(mode_row)

    def _build_single_group(self):
        self.group_single = QtWidgets.QGroupBox("Single Sector")
        self.group_single.setStyleSheet("QGroupBox { font-size:11px; }")
        gl = QtWidgets.QVBoxLayout(self.group_single)
        gl.setSpacing(4)
        gl.setContentsMargins(6, 8, 6, 6)

        gl.addWidget(QtWidgets.QLabel("Azimuth (deg)"))
        self.input_azimuth = QtWidgets.QLineEdit()
        self.input_azimuth.setPlaceholderText("0 - 359")
        self.input_azimuth.setFixedHeight(24)
        gl.addWidget(self.input_azimuth)

        gl.addWidget(QtWidgets.QLabel("Beamwidth (deg)"))
        bw_row = QtWidgets.QHBoxLayout()
        bw_row.setSpacing(3)
        self.btn_bw_33 = self._small_btn("33")
        self.btn_bw_65 = self._small_btn("65")
        self.btn_bw_90 = self._small_btn("90")
        for b in [self.btn_bw_33, self.btn_bw_65, self.btn_bw_90]:
            bw_row.addWidget(b)
        gl.addLayout(bw_row)

        self.input_bw = QtWidgets.QLineEdit()
        self.input_bw.setPlaceholderText("e.g. 65")
        self.input_bw.setFixedHeight(24)
        gl.addWidget(self.input_bw)

        gl.addWidget(QtWidgets.QLabel("Label / Remark"))
        self.input_label_single = QtWidgets.QLineEdit()
        self.input_label_single.setPlaceholderText("Label / Remark")
        self.input_label_single.setFixedHeight(24)
        gl.addWidget(self.input_label_single)

        self.vbox.addWidget(self.group_single)

    def _build_multi_group(self):
        self.group_multi = QtWidgets.QGroupBox("Multi Sector")
        self.group_multi.setStyleSheet("QGroupBox { font-size:11px; }")
        gl = QtWidgets.QVBoxLayout(self.group_multi)
        gl.setSpacing(4)
        gl.setContentsMargins(6, 8, 6, 6)

        ctrl_row = QtWidgets.QHBoxLayout()
        ctrl_row.setSpacing(4)
        ctrl_row.addWidget(QtWidgets.QLabel("No. of Sectors:"))

        self.combo_count = QtWidgets.QComboBox()
        self.combo_count.setEditable(True)
        self.combo_count.addItems([str(i) for i in range(1, 13)])
        self.combo_count.setCurrentIndex(2)
        self.combo_count.setFixedHeight(24)
        self.combo_count.setFixedWidth(50)
        self.combo_count.setStyleSheet("font-size:11px;")

        self.btn_auto = self._small_btn("Auto Generate")
        ctrl_row.addWidget(self.combo_count)
        ctrl_row.addWidget(self.btn_auto)
        ctrl_row.addStretch()
        gl.addLayout(ctrl_row)

        hdr = QtWidgets.QHBoxLayout()
        hdr.setSpacing(3)
        sp = QtWidgets.QLabel("")
        sp.setFixedWidth(24)
        for txt, stretch in [("Az", 1), ("BW", 1), ("Label / Remark", 2)]:
            lbl = QtWidgets.QLabel(txt)
            lbl.setStyleSheet("color:#777; font-size:9px;")
            hdr.addWidget(lbl, stretch)
        hdr.insertWidget(0, sp)
        gl.addLayout(hdr)

        self.az_container = QtWidgets.QWidget()
        self.az_layout = QtWidgets.QVBoxLayout(self.az_container)
        self.az_layout.setContentsMargins(0, 0, 0, 0)
        self.az_layout.setSpacing(2)
        gl.addWidget(self.az_container)

        self.vbox.addWidget(self.group_multi)

    def _build_action_buttons(self):
        self.vbox.addWidget(self._hr())
        self.vbox.addWidget(self._section_label("ACTIONS"))
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(4)

        self.btn_preview      = self._small_btn("Preview")
        self.btn_hide_preview = self._small_btn("Hide Preview")
        self.btn_add          = self._small_btn("Add to Layer")

        self.btn_hide_preview.setStyleSheet(
            "QPushButton { font-size:11px; padding:0 6px;"
            " background:#fff; border:1px solid #ccc; border-radius:3px; }"
            "QPushButton:hover { background:#f5f5f5; }"
        )
        self.btn_add.setStyleSheet(
            "QPushButton { font-size:11px; padding:0 6px;"
            " background:#fff; border:1px solid #93c5a0; border-radius:3px; }"
            "QPushButton:hover { background:#e6f4ea; }"
        )

        row.addWidget(self.btn_preview)
        row.addWidget(self.btn_hide_preview)
        row.addWidget(self.btn_add)
        self.vbox.addLayout(row)

    def _build_export_buttons(self):
        self.vbox.addWidget(self._hr())
        self.vbox.addWidget(self._section_label("EXPORT"))

        sel_row = QtWidgets.QHBoxLayout()
        sel_row.setSpacing(4)

        self.combo_export_layer = QtWidgets.QComboBox()
        self.combo_export_layer.setFixedHeight(24)
        self.combo_export_layer.setStyleSheet("font-size:11px;")

        self.btn_refresh_layers = self._small_btn("↻")
        self.btn_refresh_layers.setFixedWidth(28)
        self.btn_refresh_layers.setToolTip("Refresh layer list")

        sel_row.addWidget(self.combo_export_layer, 1)
        sel_row.addWidget(self.btn_refresh_layers)
        self.vbox.addLayout(sel_row)

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(4)
        self.btn_copy       = self._small_btn("Copy Excel")
        self.btn_export_shp = self._small_btn("SHP")
        self.btn_export_kml = self._small_btn("KML")
        for b in [self.btn_copy, self.btn_export_shp, self.btn_export_kml]:
            row.addWidget(b)
        self.vbox.addLayout(row)

    # ══════════════════════════════════════════
    #  SIGNALS
    # ══════════════════════════════════════════

    def _connect_signals(self):
        self.radio_single.toggled.connect(self.toggle_mode)
        self.combo_count.currentTextChanged.connect(self._on_count_changed)

        self.btn_zoom.clicked.connect(self.zoom_to_location)
        self.btn_pick.clicked.connect(self.toggle_map_pick)

        self.btn_auto.clicked.connect(self.auto_generate)
        self.btn_preview.clicked.connect(self.preview)
        self.btn_hide_preview.clicked.connect(self.hide_preview)
        self.btn_add.clicked.connect(self.add_layer)

        self.btn_refresh_layers.clicked.connect(self.refresh_export_layers)
        self.btn_copy.clicked.connect(self.copy_excel)
        self.btn_export_shp.clicked.connect(self.export_shp)
        self.btn_export_kml.clicked.connect(self.export_kml)

        self.btn_bw_33.clicked.connect(lambda: self.input_bw.setText("33"))
        self.btn_bw_65.clicked.connect(lambda: self.input_bw.setText("65"))
        self.btn_bw_90.clicked.connect(lambda: self.input_bw.setText("90"))

        QgsProject.instance().layersAdded.connect(self.refresh_export_layers)
        QgsProject.instance().layersRemoved.connect(self.refresh_export_layers)

    # ══════════════════════════════════════════
    #  UI LOGIC
    # ══════════════════════════════════════════

    def toggle_mode(self):
        is_single = self.radio_single.isChecked()
        self.group_single.setVisible(is_single)
        self.group_multi.setVisible(not is_single)

    def _on_count_changed(self, text):
        try:
            n = int(text)
            if 1 <= n <= 12:
                self.update_multi_fields()
        except ValueError:
            pass

    def _get_count(self):
        try:
            n = int(self.combo_count.currentText())
            return max(1, min(12, n))
        except ValueError:
            return 3

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

    def update_multi_fields(self):
        saved = [
            {
                "az":     item["az"].text(),
                "bw":     item["bw"].text(),
                "remark": item["remark"].text()
            }
            for item in self.azimuth_inputs
        ]

        self._clear_layout(self.az_layout)
        self.azimuth_inputs = []

        count = self._get_count()
        h  = 20 if count > 6 else 22
        fs = "10px" if count > 6 else "11px"

        for i in range(count):
            row_layout = QtWidgets.QHBoxLayout()
            row_layout.setSpacing(3)

            lbl = QtWidgets.QLabel(f"S{i + 1}")
            lbl.setFixedWidth(24)
            lbl.setStyleSheet("font-weight:bold; font-size:10px;")

            az     = QtWidgets.QLineEdit()
            bw     = QtWidgets.QLineEdit()
            remark = QtWidgets.QLineEdit()

            az.setPlaceholderText("Az")
            bw.setPlaceholderText("BW")
            remark.setPlaceholderText("Label / Remark")

            for w in [az, bw, remark]:
                w.setFixedHeight(h)
                w.setStyleSheet(f"font-size:{fs};")

            if i < len(saved):
                az.setText(saved[i]["az"])
                bw.setText(saved[i]["bw"])
                remark.setText(saved[i]["remark"])

            row_layout.addWidget(lbl)
            row_layout.addWidget(az,     1)
            row_layout.addWidget(bw,     1)
            row_layout.addWidget(remark, 2)

            self.az_layout.addLayout(row_layout)
            self.azimuth_inputs.append({"az": az, "bw": bw, "remark": remark})

    def auto_generate(self):
        count = self._get_count()
        step  = 360 / count
        for i, item in enumerate(self.azimuth_inputs):
            item["az"].setText(str(round(i * step)))
            item["bw"].setText("65")

    # ══════════════════════════════════════════
    #  EXPORT LAYER SELECTOR
    #  แสดงเฉพาะ QuickSector layer (มี field site + azimuth)
    # ══════════════════════════════════════════

    def refresh_export_layers(self, *args):
        prev_id = self.combo_export_layer.currentData()
        self.combo_export_layer.blockSignals(True)
        self.combo_export_layer.clear()

        layers = [
            l for l in QgsProject.instance().mapLayers().values()
            if isinstance(l, QgsVectorLayer)
            and l.geometryType() == QgsWkbTypes.PolygonGeometry
            and "site" in [f.name() for f in l.fields()]
            and "azimuth" in [f.name() for f in l.fields()]
        ]

        if not layers:
            self.combo_export_layer.addItem("— no QuickSector layers —", None)
        else:
            for l in layers:
                self.combo_export_layer.addItem(l.name(), l.id())

        if prev_id:
            for i in range(self.combo_export_layer.count()):
                if self.combo_export_layer.itemData(i) == prev_id:
                    self.combo_export_layer.setCurrentIndex(i)
                    break

        self.combo_export_layer.blockSignals(False)

    def _get_export_layer(self):
        layer_id = self.combo_export_layer.currentData()
        if not layer_id:
            QtWidgets.QMessageBox.warning(
                self, "No Layer",
                "No QuickSector layer found.\nPlease use Add to Layer first."
            )
            return None
        layer = QgsProject.instance().mapLayer(layer_id)
        if not layer:
            QtWidgets.QMessageBox.warning(self, "Error", "Layer not found.")
            return None
        return layer

    # ══════════════════════════════════════════
    #  VALIDATION
    # ══════════════════════════════════════════

    def _validate(self):
        missing = []

        try:
            float(self.input_lat.text())
        except ValueError:
            missing.append("Latitude")
        if not self.input_site.text().strip():
            missing.append("Site Name")

        try:
            float(self.input_lon.text())
        except ValueError:
            missing.append("Longitude")

        try:
            float(self.input_radius.text())
        except ValueError:
            missing.append("Radius")

        if missing:
            return False, missing

        if self.radio_single.isChecked():
            try:
                float(self.input_azimuth.text())
            except ValueError:
                missing.append("Azimuth")
            try:
                float(self.input_bw.text())
            except ValueError:
                missing.append("Beamwidth")
        else:
            valid_count = sum(
                1 for item in self.azimuth_inputs
                if self._row_is_valid(item)
            )
            if valid_count == 0:
                missing.append("At least 1 sector with Azimuth + Beamwidth")

        return (len(missing) == 0), missing

    def _row_is_valid(self, item):
        try:
            float(item["az"].text())
            float(item["bw"].text())
            return True
        except ValueError:
            return False

    def _show_missing(self, missing):
        fields = "\n".join(f"  • {f}" for f in missing)
        QtWidgets.QMessageBox.warning(
            self, "Missing Fields",
            f"Please fill in the following fields:\n\n{fields}"
        )

    # ══════════════════════════════════════════
    #  FLASH PIN
    # ══════════════════════════════════════════

    def _show_flash_pin(self, lat, lon, duration_ms=2000):
        self._clear_flash()
        canvas = self.iface.mapCanvas()
        band = QgsRubberBand(canvas, QgsWkbTypes.PointGeometry)
        band.setColor(QColor(220, 50, 50, 220))
        band.setIcon(QgsRubberBand.ICON_CIRCLE)
        band.setIconSize(14)
        band.setWidth(3)
        band.addPoint(QgsPointXY(lon, lat))
        self._flash_band = band
        self._flash_timer.start(duration_ms)

    def _clear_flash(self):
        if self._flash_band:
            self._flash_band.reset(QgsWkbTypes.PointGeometry)
            self._flash_band = None

    # ══════════════════════════════════════════
    #  ZOOM TO LOCATION
    # ══════════════════════════════════════════

    def zoom_to_location(self):
        missing = []
        try:
            lat = float(self.input_lat.text())
        except ValueError:
            missing.append("Latitude")
        try:
            lon = float(self.input_lon.text())
        except ValueError:
            missing.append("Longitude")

        if missing:
            self._show_missing(missing)
            return

        canvas = self.iface.mapCanvas()
        canvas.setCenter(QgsPointXY(lon, lat))
        canvas.zoomScale(50000)
        canvas.refresh()
        self._show_flash_pin(lat, lon, duration_ms=2000)

    # ══════════════════════════════════════════
    #  MAP CLICK
    # ══════════════════════════════════════════

    def toggle_map_pick(self, checked):
        if checked:
            self._activate_map_click()
        else:
            self._deactivate_map_click()

    def _activate_map_click(self):
        canvas = self.iface.mapCanvas()
        self.prev_tool = canvas.mapTool()
        self.map_tool  = QgsMapToolEmitPoint(canvas)
        self.map_tool.canvasClicked.connect(self._on_map_clicked)
        canvas.setMapTool(self.map_tool)
        self.btn_pick.setText("📍  Click on map...")

    def _deactivate_map_click(self):
        canvas = self.iface.mapCanvas()
        if self.prev_tool:
            canvas.setMapTool(self.prev_tool)
        self.map_tool = None
        self.btn_pick.setText("📍  Pick Location from Map")
        self.btn_pick.setChecked(False)

    def _on_map_clicked(self, point, button):
        if button == Qt.LeftButton:
            lat = round(point.y(), 6)
            lon = round(point.x(), 6)
            self.input_lat.setText(str(lat))
            self.input_lon.setText(str(lon))
            self._show_flash_pin(lat, lon, duration_ms=2000)
        self._deactivate_map_click()

    # ══════════════════════════════════════════
    #  GEOMETRY
    # ══════════════════════════════════════════

    def _create_geom(self, lat, lon, az, bw, r):
        pts = [QgsPointXY(lon, lat)]
        start = int(az - bw / 2)
        end   = int(az + bw / 2)
        for a in range(start, end + 1, 2):
            rad = math.radians(a)
            dx  = r * math.sin(rad) / 111320
            dy  = r * math.cos(rad) / 110540
            pts.append(QgsPointXY(lon + dx, lat + dy))
        pts.append(QgsPointXY(lon, lat))
        return QgsGeometry.fromPolygonXY([pts])

    def _get_inputs(self):
        lat  = float(self.input_lat.text())
        lon  = float(self.input_lon.text())
        r    = float(self.input_radius.text())
        site = self.input_site.text().strip() or "SITE"

        if self.radio_single.isChecked():
            az     = float(self.input_azimuth.text())
            bw     = float(self.input_bw.text())
            remark = self.input_label_single.text().strip()
            return lat, lon, r, site, [(az, bw, remark)]

        data = []
        for item in self.azimuth_inputs:
            if self._row_is_valid(item):
                data.append((
                    float(item["az"].text()),
                    float(item["bw"].text()),
                    item["remark"].text().strip()
                ))
        return lat, lon, r, site, data

    # ══════════════════════════════════════════
    #  LAYER
    # ══════════════════════════════════════════

    LAYER_URI = (
        "Polygon?crs=EPSG:4326"
        "&field=site:string"
        "&field=sector:integer"
        "&field=azimuth:double"
        "&field=beamwidth:double"
        "&field=radius:double"
        "&field=latitude:double"
        "&field=longitude:double"
        "&field=remark:string"
    )

    def _make_features(self, lat, lon, r, site, data, start_sector=1):
        layer_tmp = QgsVectorLayer(self.LAYER_URI, "_tmp_", "memory")
        features  = []
        for idx, (az, bw, remark) in enumerate(data):
            f = QgsFeature(layer_tmp.fields())
            f.setGeometry(self._create_geom(lat, lon, az, bw, r))
            f.setAttribute("site",      site)
            f.setAttribute("sector",    start_sector + idx)
            f.setAttribute("azimuth",   az)
            f.setAttribute("beamwidth", bw)
            f.setAttribute("radius",    r)
            f.setAttribute("latitude",  lat)
            f.setAttribute("longitude", lon)
            f.setAttribute("remark",    remark)
            features.append(f)
        return features

    def _make_new_layer(self, name):
        lat, lon, r, site, data = self._get_inputs()
        layer = QgsVectorLayer(self.LAYER_URI, name, "memory")
        pr    = layer.dataProvider()
        pr.addFeatures(self._make_features(lat, lon, r, site, data))
        return layer

    def _get_existing_polygon_layers(self):
        return [
            l for l in QgsProject.instance().mapLayers().values()
            if (isinstance(l, QgsVectorLayer)
                and l.geometryType() == QgsWkbTypes.PolygonGeometry
                and l.name() != "Preview")
        ]

    # ══════════════════════════════════════════
    #  ACTIONS
    # ══════════════════════════════════════════

    def preview(self):
        ok, missing = self._validate()
        if not ok:
            self._show_missing(missing)
            return
        try:
            QgsProject.instance().removeMapLayers([
                l.id() for l in QgsProject.instance().mapLayers().values()
                if l.name() == "Preview"
            ])
            layer = self._make_new_layer("Preview")
            QgsProject.instance().addMapLayer(layer)
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "Preview Error", str(e))

    def hide_preview(self):
        root   = QgsProject.instance().layerTreeRoot()
        layers = QgsProject.instance().mapLayersByName("Preview")
        for l in layers:
            node = root.findLayer(l.id())
            if node:
                node.setItemVisibilityChecked(False)

    def add_layer(self):
        ok, missing = self._validate()
        if not ok:
            self._show_missing(missing)
            return

        existing = self._get_existing_polygon_layers()

        if existing:
            dialog = QtWidgets.QDialog(self)
            dialog.setWindowTitle("Add to Layer")
            dialog.setMinimumWidth(280)
            vl = QtWidgets.QVBoxLayout(dialog)

            vl.addWidget(QtWidgets.QLabel("Where do you want to add the sectors?"))

            rb_new    = QtWidgets.QRadioButton("Create new layer")
            rb_append = QtWidgets.QRadioButton("Append to existing layer:")
            rb_new.setChecked(True)
            vl.addWidget(rb_new)
            vl.addWidget(rb_append)

            combo_layers = QtWidgets.QComboBox()
            combo_layers.setEnabled(False)
            for l in existing:
                combo_layers.addItem(l.name(), l.id())
            vl.addWidget(combo_layers)

            rb_append.toggled.connect(combo_layers.setEnabled)

            btn_row = QtWidgets.QDialogButtonBox(
                QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
            )
            btn_row.accepted.connect(dialog.accept)
            btn_row.rejected.connect(dialog.reject)
            vl.addWidget(btn_row)

            if dialog.exec_() != QtWidgets.QDialog.Accepted:
                return

            if rb_append.isChecked():
                layer_id = combo_layers.currentData()
                target   = QgsProject.instance().mapLayer(layer_id)
                if not target:
                    QtWidgets.QMessageBox.warning(self, "Error", "Layer not found.")
                    return
                try:
                    lat, lon, r, site, data = self._get_inputs()

                    new_site, ok_site = QtWidgets.QInputDialog.getText(
                        self, "Site Name for This Group",
                        "Enter site name for these sectors:",
                        text=site
                    )
                    if not ok_site or not new_site.strip():
                        return
                    site = new_site.strip()

                    feats = self._make_features(lat, lon, r, site, data, start_sector=1)
                    target.dataProvider().addFeatures(feats)
                    target.triggerRepaint()
                    QtWidgets.QMessageBox.information(
                        self, "Done",
                        f"{len(feats)} sector(s) added as '{site}' to '{target.name()}'"
                    )
                except Exception as e:
                    QtWidgets.QMessageBox.warning(self, "Append Error", str(e))
                return

        name, ok2 = QtWidgets.QInputDialog.getText(
            self, "Layer Name", "Enter layer name:"
        )
        if not ok2 or not name.strip():
            return
        try:
            layer = self._make_new_layer(name.strip())
            QgsProject.instance().addMapLayer(layer)
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "Add Layer Error", str(e))

    # ══════════════════════════════════════════
    #  EXPORT
    # ══════════════════════════════════════════

    def copy_excel(self):
        layer = self._get_export_layer()
        if not layer:
            return
        try:
            rows = ["site\tlatitude\tlongitude\tazimuth\tbeamwidth\tradius\tremark"]
            for feat in layer.getFeatures():
                rows.append(
                    f"{feat['site']}\t"
                    f"{feat['latitude']}\t"
                    f"{feat['longitude']}\t"
                    f"{feat['azimuth']}\t"
                    f"{feat['beamwidth']}\t"
                    f"{feat['radius']}\t"
                    f"{feat['remark']}"
                )
            QtWidgets.QApplication.clipboard().setText("\n".join(rows))
            QtWidgets.QMessageBox.information(
                self, "Copied",
                f"{layer.featureCount()} row(s) from '{layer.name()}' copied."
            )
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "Copy Error", str(e))

    def export_shp(self):
        layer = self._get_export_layer()
        if not layer:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save Shapefile", "", "Shapefile (*.shp)"
        )
        if not path:
            return
        QgsVectorFileWriter.writeAsVectorFormat(
            layer, path, "utf-8", layer.crs(), "ESRI Shapefile"
        )
        QtWidgets.QMessageBox.information(
            self, "Exported",
            f"SHP saved ({layer.featureCount()} features):\n{path}"
        )

    def export_kml(self):
        layer = self._get_export_layer()
        if not layer:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save KML", "", "KML (*.kml)"
        )
        if not path:
            return
        try:
            self._write_styled_kml_from_layer(layer, path)
            QtWidgets.QMessageBox.information(
                self, "Exported",
                f"Styled KML saved ({layer.featureCount()} features):\n{path}"
            )
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "KML Error", str(e))

    # ══════════════════════════════════════════
    #  KML WRITER
    #  KML color = AABBGGRR
    #  Yellow outline 100% → ff00ffff
    #  Yellow fill 50%     → 7f00ffff
    #  Site pin: yellow circle icon + label
    # ══════════════════════════════════════════

    def _write_styled_kml_from_layer(self, layer, path):

        style_block = """  <Style id="sector_poly">
    <LineStyle>
      <color>ff00ffff</color>
      <width>2</width>
    </LineStyle>
    <PolyStyle>
      <color>7f00ffff</color>
      <fill>1</fill>
      <outline>1</outline>
    </PolyStyle>
  </Style>
  <Style id="site_pin">
    <IconStyle>
      <color>ff00ffff</color>
      <scale>0.6</scale>
      <Icon>
        <href>http://maps.google.com/mapfiles/kml/shapes/placemark_circle.png</href>
      </Icon>
    </IconStyle>
    <LabelStyle>
      <color>ffffffff</color>
      <scale>1.0</scale>
    </LabelStyle>
    <BalloonStyle>
      <text>$[description]</text>
    </BalloonStyle>
  </Style>\n"""

        poly_placemarks = ""
        site_centers    = {}

        for feat in layer.getFeatures():
            geom = feat.geometry()
            poly = geom.asPolygon()
            if not poly:
                continue

            site   = str(feat["site"])
            sector = feat["sector"]
            az     = feat["azimuth"]
            bw     = feat["beamwidth"]
            r      = feat["radius"]
            lat    = feat["latitude"]
            lon    = feat["longitude"]
            remark = str(feat["remark"]) if feat["remark"] else ""

            remark_row = (
                f"<tr style='background:#fff8e1'>"
                f"<td style='padding:4px 8px;color:#666'>Remark</td>"
                f"<td style='padding:4px 8px'><b>{remark}</b></td></tr>"
                if remark else ""
            )

            description = f"""<![CDATA[
<table style="font-family:Arial;font-size:12px;border-collapse:collapse;min-width:220px">
  <tr style="background:#f5c518">
    <td colspan="2" style="padding:6px 10px;font-weight:bold;font-size:14px">{site} — Sector {sector}</td>
  </tr>
  <tr><td style="padding:4px 8px;color:#666">Azimuth</td><td style="padding:4px 8px"><b>{az}°</b></td></tr>
  <tr style="background:#f9f9f9"><td style="padding:4px 8px;color:#666">Beamwidth</td><td style="padding:4px 8px"><b>{bw}°</b></td></tr>
  <tr><td style="padding:4px 8px;color:#666">Radius</td><td style="padding:4px 8px"><b>{r} m</b></td></tr>
  <tr style="background:#f9f9f9"><td style="padding:4px 8px;color:#666">Latitude</td><td style="padding:4px 8px">{lat}</td></tr>
  <tr><td style="padding:4px 8px;color:#666">Longitude</td><td style="padding:4px 8px">{lon}</td></tr>
  {remark_row}
</table>]]>"""

            coords = " ".join(f"{p.x()},{p.y()},0" for p in poly[0])
            poly_placemarks += f"""  <Placemark>
    <name>{site} S{sector} (Az {az})</name>
    <description>{description}</description>
    <styleUrl>#sector_poly</styleUrl>
    <Polygon>
      <tessellate>1</tessellate>
      <outerBoundaryIs>
        <LinearRing>
          <coordinates>{coords}</coordinates>
        </LinearRing>
      </outerBoundaryIs>
    </Polygon>
  </Placemark>\n"""

            if site not in site_centers:
                site_centers[site] = {"lat": lat, "lon": lon, "sectors": []}
            site_centers[site]["sectors"].append((sector, az, bw, remark))

        # center point per site
        center_placemarks = ""
        for site_name, info in site_centers.items():
            sectors_html = "".join([
                f"<tr{'  style=\"background:#f9f9f9\"' if i % 2 else ''}>"
                f"<td style='padding:3px 8px'>S{s[0]}</td>"
                f"<td style='padding:3px 8px'>{s[1]}°</td>"
                f"<td style='padding:3px 8px'>{s[2]}°</td>"
                f"<td style='padding:3px 8px'>{s[3]}</td></tr>"
                for i, s in enumerate(sorted(info["sectors"], key=lambda x: x[0]))
            ])
            center_desc = f"""<![CDATA[
<table style="font-family:Arial;font-size:12px;border-collapse:collapse;min-width:260px">
  <tr style="background:#1a73e8">
    <td colspan="4" style="padding:6px 10px;font-weight:bold;font-size:15px;color:white">{site_name}</td>
  </tr>
  <tr style="background:#e8f0fe">
    <td style="padding:4px 8px;color:#555">Lat, Lon</td>
    <td colspan="3" style="padding:4px 8px">{info['lat']}, {info['lon']}</td>
  </tr>
  <tr style="background:#e8f0fe">
    <th style="padding:4px 8px;color:#555">Sector</th>
    <th style="padding:4px 8px;color:#555">Az</th>
    <th style="padding:4px 8px;color:#555">BW</th>
    <th style="padding:4px 8px;color:#555">Remark</th>
  </tr>
  {sectors_html}
</table>]]>"""

            center_placemarks += f"""  <Placemark>
    <name>{site_name}</name>
    <description>{center_desc}</description>
    <styleUrl>#site_pin</styleUrl>
    <Point>
      <coordinates>{info['lon']},{info['lat']},0</coordinates>
    </Point>
  </Placemark>\n"""

        kml = f"""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
  <n>{layer.name()}</n>
{style_block}
{poly_placemarks}
{center_placemarks}
</Document>
</kml>"""

        with open(path, "w", encoding="utf-8") as f:
            f.write(kml)
