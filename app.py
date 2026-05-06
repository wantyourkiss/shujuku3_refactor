import sys
from pathlib import Path

try:
    from PyQt5.QtGui import QIcon
    from PyQt5.QtWidgets import QApplication
except ModuleNotFoundError as exc:
    print("缺少运行依赖，请先执行: pip install -r requirements.txt")
    raise exc

from controllers.main_window import MainWindow


def main():
    # GUI 入口：初始化应用、加载图标并启动主窗口事件循环。
    app = QApplication(sys.argv)
    icon_path = Path(__file__).resolve().parent / "logo.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
