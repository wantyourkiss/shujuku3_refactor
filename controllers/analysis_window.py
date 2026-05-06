from pathlib import Path

import librosa.display
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.style as mpl_style
from matplotlib.backends.backend_qt5agg import FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from PyQt5.QtCore import QDir, Qt
from PyQt5.QtWidgets import QFileDialog, QFileSystemModel, QMainWindow, QMessageBox, QSplitter

from services.analysis_service import AnalysisService
from ui.ui_PicAnaly import Ui_PicAnaly


class AnalysisWindow(QMainWindow):
    def __init__(self, folder_path: Path, parent=None):
        super().__init__(parent)
        self.ui = Ui_PicAnaly()
        self.ui.setupUi(self)

        self.folder_path = folder_path
        self.current_file = None
        self.analysis_service = AnalysisService()
        self.figure = plt.figure()

        self._setup_plot_style()
        self._setup_tree()
        self._setup_canvas()
        self._wire_events()

    def _setup_plot_style(self):
        mpl_style.use("classic")
        mpl.rcParams["font.sans-serif"] = ["KaiTi", "SimHei"]
        mpl.rcParams["axes.unicode_minus"] = False

    def _setup_tree(self):
        # 文件树只展示名称列，减少非技术用户的干扰信息。
        self.model = QFileSystemModel(self)
        self.model.setRootPath(str(self.folder_path))
        self.ui.treeFiles.setModel(self.model)
        self.ui.treeFiles.setRootIndex(self.model.index(str(self.folder_path)))
        self.ui.treeFiles.setColumnHidden(1, True)
        self.ui.treeFiles.setColumnHidden(2, True)
        self.ui.treeFiles.setColumnHidden(3, True)

    def _setup_canvas(self):
        canvas = FigureCanvas(self.figure)
        toolbar = NavigationToolbar(canvas, self)
        self.addToolBar(toolbar)

        splitter = QSplitter(self)
        splitter.setOrientation(Qt.Horizontal)
        splitter.addWidget(self.ui.toolBox)
        splitter.addWidget(canvas)
        self.setCentralWidget(splitter)

    def _wire_events(self):
        self.ui.pushButton.clicked.connect(self._choose_folder)
        self.ui.treeFiles.clicked.connect(self._on_tree_clicked)
        self.ui.btn_timeAly.clicked.connect(self._draw_time)
        self.ui.btn_freAly.clicked.connect(self._draw_freq)

    def _choose_folder(self):
        target = QFileDialog.getExistingDirectory(self, "选择分析目录", QDir.currentPath())
        if not target:
            return
        self.folder_path = Path(target).resolve()
        self._setup_tree()

    def _on_tree_clicked(self, index):
        path = Path(self.model.filePath(index))
        self.current_file = path

    def _validate_audio_file(self) -> bool:
        # 仅允许对 WAV 做分析，避免后续库调用报错。
        if not self.current_file or not self.current_file.exists() or self.current_file.suffix.lower() != ".wav":
            QMessageBox.information(self, "提示", "请选择 WAV 音频文件")
            return False
        return True

    def _draw_time(self):
        if not self._validate_audio_file():
            return
        y, sr = self.analysis_service.load_audio(self.current_file)
        self.ui.edit_hits.setText(str(sr))

        self.figure.clear()
        ax = self.figure.add_subplot(1, 1, 1)
        librosa.display.waveplot(y, sr=sr, ax=ax)
        ax.set_title("时域分析图")
        self.figure.canvas.draw_idle()

    def _draw_freq(self):
        if not self._validate_audio_file():
            return

        try:
            n_fft = int(self.ui.edit_nfft.text())
            win_len = int(self.ui.edit_winLeng.text())
            hop_len = int(self.ui.edit_hopLeng.text())
        except ValueError:
            QMessageBox.warning(self, "错误", "FFT/窗长/帧移必须为整数")
            return

        spec, sr = self.analysis_service.stft_db(self.current_file, n_fft, win_len, hop_len)
        self.ui.edit_hits.setText(str(sr))

        # 频谱图绘制与颜色条使用同一坐标轴对象，避免多次绘制残留。
        self.figure.clear()
        ax = self.figure.add_subplot(1, 1, 1)
        librosa.display.specshow(spec, sr=sr, x_axis="time", y_axis="linear", ax=ax)
        ax.set_title("频域分析图")
        self.figure.colorbar(ax.images[0], ax=ax, format="%+2.0f dB")
        self.figure.canvas.draw_idle()
