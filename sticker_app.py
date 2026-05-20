from __future__ import annotations

import subprocess
from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal, QSize
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from sticker_search import DEFAULT_WEB_OUTPUT_DIR, HOT_SOURCE_LABELS, HOT_UI_MAX_COUNT, grab_hot_stickers


SOURCE_MODE_OPTIONS = [
    ("rotate", "跨站轮换热门池"),
    ("fabiaoqing-hot", "发表情热门"),
    ("fabiaoqing-random", "发表情随机"),
    ("fabiaoqing-pool", "发表情翻页池"),
    ("soogif-hot", "SOOGIF热榜"),
    ("qudoutu-hot", "去斗图热门"),
]


class GrabWorker(QThread):
    success = Signal(object)
    error = Signal(str)

    def __init__(self, *, output_dir: str, count: int, source_mode: str) -> None:
        super().__init__()
        self.output_dir = output_dir
        self.count = count
        self.source_mode = source_mode

    def run(self) -> None:
        try:
            results = grab_hot_stickers(
                output_dir=Path(self.output_dir).expanduser().resolve(),
                count=self.count,
                source_mode=self.source_mode,
            )
            self.success.emit(results)
        except Exception as exc:
            self.error.emit(str(exc))


class StickerWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.worker: GrabWorker | None = None
        self.current_results: list[object] = []
        self.setWindowTitle("热门表情包抓取")
        self.resize(980, 760)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QWidget(self)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        header = QLabel("热门表情包抓取")
        header.setStyleSheet("font-size: 24px; font-weight: 700;")
        layout.addWidget(header)

        subtitle = QLabel("每次按你设置的数量抓热门表情包，只下载本地还没有的表情。")
        subtitle.setStyleSheet("color: #555;")
        layout.addWidget(subtitle)

        config_box = QGroupBox("抓取设置")
        config_layout = QGridLayout(config_box)
        self.output_dir_edit = QLineEdit(str((Path.cwd() / DEFAULT_WEB_OUTPUT_DIR).resolve()))
        self.output_pick_button = QPushButton("选择目录")
        self.output_pick_button.clicked.connect(self._choose_output_dir)
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, HOT_UI_MAX_COUNT)
        self.count_spin.setValue(10)
        self.source_mode_combo = QComboBox()
        for value, label in SOURCE_MODE_OPTIONS:
            self.source_mode_combo.addItem(label, userData=value)
        config_layout.addWidget(QLabel("输出目录"), 0, 0)
        config_layout.addWidget(self.output_dir_edit, 0, 1)
        config_layout.addWidget(self.output_pick_button, 0, 2)
        config_layout.addWidget(QLabel("本次抓取数量"), 1, 0)
        config_layout.addWidget(self.count_spin, 1, 1)
        config_layout.addWidget(QLabel("来源模式"), 1, 2)
        config_layout.addWidget(self.source_mode_combo, 1, 3)
        config_layout.setColumnStretch(1, 1)
        layout.addWidget(config_box)

        action_layout = QHBoxLayout()
        self.run_button = QPushButton("开始抓取热门表情包")
        self.run_button.clicked.connect(self._start_job)
        self.open_output_button = QPushButton("打开输出目录")
        self.open_output_button.clicked.connect(self._open_output_dir)
        self.status_label = QLabel("等待抓取")
        action_layout.addWidget(self.run_button)
        action_layout.addWidget(self.open_output_button)
        action_layout.addWidget(self.status_label)
        action_layout.addStretch(1)
        layout.addLayout(action_layout)

        stats_box = QGroupBox("抓取统计")
        stats_layout = QHBoxLayout(stats_box)
        self.new_count_label = QLabel("本次新增：0")
        self.total_count_label = QLabel("当前累计：0")
        self.source_label = QLabel("当前来源：跨站轮换热门池")
        stats_layout.addWidget(self.new_count_label)
        stats_layout.addWidget(self.total_count_label)
        stats_layout.addWidget(self.source_label)
        stats_layout.addStretch(1)
        layout.addWidget(stats_box)

        results_box = QGroupBox("结果")
        results_layout = QVBoxLayout(results_box)
        self.results_table = QTableWidget(0, 5)
        self.results_table.setHorizontalHeaderLabels(["序号", "来源", "分组", "新增数量", "累计总数"])
        self.results_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.results_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.results_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.results_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.results_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.results_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.results_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.results_table.doubleClicked.connect(self._open_selected_dir)
        self.results_table.currentCellChanged.connect(self._handle_result_row_changed)
        results_layout.addWidget(self.results_table)
        layout.addWidget(results_box)

        thumb_box = QGroupBox("缩略图预览")
        thumb_layout = QVBoxLayout(thumb_box)
        self.thumbnail_list = QListWidget()
        self.thumbnail_list.setViewMode(QListWidget.IconMode)
        self.thumbnail_list.setResizeMode(QListWidget.Adjust)
        self.thumbnail_list.setMovement(QListWidget.Static)
        self.thumbnail_list.setIconSize(QSize(132, 132))
        self.thumbnail_list.setSpacing(12)
        self.thumbnail_list.setWordWrap(True)
        self.thumbnail_list.itemDoubleClicked.connect(self._open_thumbnail_image)
        thumb_layout.addWidget(self.thumbnail_list)
        layout.addWidget(thumb_box, 1)

        self.setCentralWidget(root)

    def _choose_output_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择输出目录", self.output_dir_edit.text())
        if path:
            self.output_dir_edit.setText(path)

    def _start_job(self) -> None:
        self.run_button.setEnabled(False)
        self.status_label.setText("抓取中...")
        source_mode = self.source_mode_combo.currentData()
        self.source_label.setText(f"当前来源：{HOT_SOURCE_LABELS.get(source_mode, str(source_mode))}")
        self.worker = GrabWorker(output_dir=self.output_dir_edit.text().strip(), count=self.count_spin.value(), source_mode=str(source_mode))
        self.worker.success.connect(self._handle_success)
        self.worker.error.connect(self._handle_error)
        self.worker.finished.connect(lambda: self.run_button.setEnabled(True))
        self.worker.start()

    def _handle_success(self, results: object) -> None:
        self.current_results = list(results)
        self.results_table.setRowCount(0)
        new_total = sum(len(result.stickers) for result in self.current_results)
        total_count = max((result.total_count for result in self.current_results), default=0)
        for result in self.current_results:
            row = self.results_table.rowCount()
            self.results_table.insertRow(row)
            values = [str(result.index), result.source_name or HOT_SOURCE_LABELS.get("rotate", "轮换热门池"), result.provider_query, str(len(result.stickers)), str(result.total_count)]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (0, 3, 4):
                    item.setTextAlignment(Qt.AlignCenter)
                self.results_table.setItem(row, column, item)
        if self.results_table.rowCount() > 0:
            self.results_table.selectRow(0)
            self._update_thumbnail_preview(0)
        self.new_count_label.setText(f"本次新增：{new_total}")
        self.total_count_label.setText(f"当前累计：{total_count}")
        self.status_label.setText(f"抓取完成，本次新增 {new_total} 张")

    def _handle_error(self, message: str) -> None:
        self.current_results = []
        self.thumbnail_list.clear()
        self.status_label.setText("抓取失败")
        QMessageBox.critical(self, "抓取失败", message)

    def _handle_result_row_changed(self, current_row: int, *_args: object) -> None:
        self._update_thumbnail_preview(current_row)

    def _update_thumbnail_preview(self, row: int) -> None:
        self.thumbnail_list.clear()
        if row < 0 or row >= len(self.current_results):
            return
        result = self.current_results[row]
        for sticker in result.stickers:
            path = Path(str(sticker.get("path") or ""))
            if not path.exists():
                continue
            pixmap = QPixmap(str(path))
            if pixmap.isNull():
                continue
            icon = QIcon(pixmap.scaled(132, 132, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            item = QListWidgetItem(icon, str(sticker.get("title") or path.stem))
            item.setData(Qt.UserRole, str(path))
            self.thumbnail_list.addItem(item)

    def _open_thumbnail_image(self, item: QListWidgetItem | None) -> None:
        if item is None:
            return
        path = item.data(Qt.UserRole)
        if path:
            subprocess.run(["open", str(path)], check=False)

    def _open_output_dir(self) -> None:
        path = Path(self.output_dir_edit.text().strip()).expanduser()
        if path.exists():
            subprocess.run(["open", str(path)], check=False)

    def _open_selected_dir(self, *_args: object) -> None:
        row = self.results_table.currentRow()
        if row < 0 or row >= len(self.current_results):
            return
        subprocess.run(["open", self.current_results[row].segment_dir], check=False)


def main() -> int:
    app = QApplication([])
    window = StickerWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
