# -*- coding: utf-8 -*-
import os, math
from qgis.PyQt import uic, QtWidgets
from qgis.core import *

FORM_CLASS, _ = uic.loadUiType(os.path.join(
    os.path.dirname(__file__), 'quick_sector_dialog_base.ui'))

class QuickSectorDialog(QtWidgets.QDialog, FORM_CLASS):
    def __init__(self):
        super().__init__()
        self.setupUi(self)

        self.combo_count.addItems([str(i) for i in range(1,7)])
        self.radio_single.setChecked(True)

        self.azimuth_inputs = []
        self.toggle_mode()

        self.radio_single.toggled.connect(self.toggle_mode)
        self.combo_count.currentTextChanged.connect(self.update_multi_fields)

        self.btn_auto.clicked.connect(self.auto_generate)
        self.btn_preview.clicked.connect(self.preview)
        self.btn_add.clicked.connect(self.add_layer)
        self.btn_copy.clicked.connect(self.copy_excel)
        self.btn_export_shp.clicked.connect(self.export_shp)
        self.btn_export_kml.clicked.connect(self.export_kml)

        self.btn_bw_33.clicked.connect(lambda: self.input_bw.setText("33"))
        self.btn_bw_65.clicked.connect(lambda: self.input_bw.setText("65"))
        self.btn_bw_90.clicked.connect(lambda: self.input_bw.setText("90"))

        self.update_multi_fields()

    def toggle_mode(self):
        self.group_single.setVisible(self.radio_single.isChecked())
        self.group_multi.setVisible(self.radio_multi.isChecked())

    def clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self.clear_layout(item.layout())

    def update_multi_fields(self):
        layout = self.azimuth_container.layout()
        self.clear_layout(layout)
        self.azimuth_inputs = []

        count = int(self.combo_count.currentText())

        for i in range(count):
            row = QtWidgets.QHBoxLayout()

            lbl = QtWidgets.QLabel(f"{i+1}")
            az = QtWidgets.QLineEdit()
            bw = QtWidgets.QLineEdit()

            az.setPlaceholderText("Az")
            bw.setPlaceholderText("BW")

            row.addWidget(lbl)
            row.addWidget(az)
            row.addWidget(bw)

            layout.addLayout(row)
            self.azimuth_inputs.append({"az": az, "bw": bw})

    def auto_generate(self):
        count = int(self.combo_count.currentText())
        step = 360/count
        for i, item in enumerate(self.azimuth_inputs):
            item["az"].setText(str(round(i*step)))
            item["bw"].setText("65")

    def create_geom(self, lat, lon, az, bw, r):
        pts = [QgsPointXY(lon, lat)]
        for a in range(int(az-bw/2), int(az+bw/2), 2):
            rad = math.radians(a)
            dx = r*math.sin(rad)/111320
            dy = r*math.cos(rad)/110540
            pts.append(QgsPointXY(lon+dx, lat+dy))
        pts.append(QgsPointXY(lon, lat))
        return QgsGeometry.fromPolygonXY([pts])

    def get_inputs(self):
        lat = float(self.input_lat.text())
        lon = float(self.input_lon.text())
        r = float(self.input_radius.text())

        if self.radio_single.isChecked():
            return lat, lon, r, [(float(self.input_azimuth.text()),
                                 float(self.input_bw.text()))]

        data = []
        for i in self.azimuth_inputs:
            data.append((float(i["az"].text()), float(i["bw"].text())))
        return lat, lon, r, data

    def preview(self):
        QgsProject.instance().removeMapLayers(
            [l.id() for l in QgsProject.instance().mapLayers().values()
             if l.name() == "__preview__"]
        )

        layer = QgsVectorLayer("Polygon?crs=EPSG:4326", "__preview__", "memory")
        pr = layer.dataProvider()

        lat, lon, r, data = self.get_inputs()

        for az, bw in data:
            f = QgsFeature()
            f.setGeometry(self.create_geom(lat, lon, az, bw, r))
            pr.addFeature(f)

        QgsProject.instance().addMapLayer(layer)

    def add_layer(self):
        name, ok = QtWidgets.QInputDialog.getText(self, "Layer Name", "Enter name:")
        if not ok:
            return

        layer = QgsVectorLayer("Polygon?crs=EPSG:4326", name, "memory")
        pr = layer.dataProvider()

        lat, lon, r, data = self.get_inputs()

        for az, bw in data:
            f = QgsFeature()
            f.setGeometry(self.create_geom(lat, lon, az, bw, r))
            pr.addFeature(f)

        QgsProject.instance().addMapLayer(layer)

    def copy_excel(self):
        lat, lon, r, data = self.get_inputs()

        rows = ["latitude\tlongitude\tazimuth\tbeamwidth\tradius"]
        for az, bw in data:
            rows.append(f"{lat}\t{lon}\t{az}\t{bw}\t{r}")

        QtWidgets.QApplication.clipboard().setText("\n".join(rows))

    def export_shp(self):
        layer = QgsProject.instance().mapLayersByName("__preview__")
        if not layer:
            return

        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save SHP", "", "*.shp")
        if path:
            QgsVectorFileWriter.writeAsVectorFormat(
                layer[0], path, "utf-8", layer[0].crs(), "ESRI Shapefile"
            )

    def export_kml(self):
        layer = QgsProject.instance().mapLayersByName("__preview__")
        if not layer:
            return

        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save KML", "", "*.kml")
        if not path:
            return

        QgsVectorFileWriter.writeAsVectorFormat(
            layer[0], path, "utf-8", layer[0].crs(), "KML"
        )