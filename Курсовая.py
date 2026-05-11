from __future__ import annotations
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

class AppError(Exception):
    """Ошибка приложения."""

class PngLSB:
    END_MARKER = "<END>"

    @staticmethod
    def _bytes_to_bits(data: bytes) -> str:
        return "".join(f"{byte:08b}" for byte in data)

    @staticmethod
    def _bits_to_bytes(bits: list[str]) -> bytes:
        result = bytearray()

        for i in range(0, len(bits), 8):
            byte = bits[i:i + 8]

            if len(byte) == 8:
                result.append(int("".join(byte), 2))

        return bytes(result)

    @staticmethod
    def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        font_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/System/Library/Fonts/Arial.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "C:/Windows/Fonts/arial.ttf",
        ]

        for font_path in font_paths:
            try:
                return ImageFont.truetype(font_path, size)
            except OSError:
                continue

        return ImageFont.load_default()

    @classmethod
    def get_payload_bytes(cls, message: str) -> bytes:
        return (message + cls.END_MARKER).encode("utf-8")

    @classmethod
    def get_capacity_bits(cls, input_path: str) -> int:
        image = Image.open(input_path).convert("RGBA")
        width, height = image.size
        return width * height * 3

    @classmethod
    def get_capacity_bytes(cls, input_path: str) -> int:
        capacity_bits = cls.get_capacity_bits(input_path)
        marker_size = len(cls.END_MARKER.encode("utf-8"))
        return max(0, capacity_bits // 8 - marker_size)

    @classmethod
    def get_image_info(cls, input_path: str) -> tuple[int, int, int, int, int]:
        image = Image.open(input_path).convert("RGBA")

        width, height = image.size
        total_pixels = width * height
        capacity_bits = cls.get_capacity_bits(input_path)
        capacity_bytes = cls.get_capacity_bytes(input_path)

        return width, height, total_pixels, capacity_bits, capacity_bytes

    @classmethod
    def get_used_pixel_count(cls, message: str) -> int:
        payload = cls.get_payload_bytes(message)
        bit_count = len(cls._bytes_to_bits(payload))
        return (bit_count + 2) // 3

    @classmethod
    def get_fill_percent(cls, used_pixels: int, input_path: str) -> float:
        image = Image.open(input_path).convert("RGBA")
        total_pixels = image.size[0] * image.size[1]

        if total_pixels == 0:
            return 0.0

        return used_pixels / total_pixels * 100

    @classmethod
    def get_capacity_analysis(cls, input_path: str, message: str) -> dict[str, int | float]:
        width, height, total_pixels, capacity_bits, capacity_bytes = cls.get_image_info(input_path)

        message_bytes = len(message.encode("utf-8"))
        payload_bytes = len(cls.get_payload_bytes(message))
        required_bits = payload_bytes * 8
        used_pixels = cls.get_used_pixel_count(message)
        fill_percent = cls.get_fill_percent(used_pixels, input_path)
        free_bytes = max(0, capacity_bytes - payload_bytes)

        return {
            "width": width,
            "height": height,
            "total_pixels": total_pixels,
            "capacity_bits": capacity_bits,
            "capacity_bytes": capacity_bytes,
            "message_bytes": message_bytes,
            "payload_bytes": payload_bytes,
            "required_bits": required_bits,
            "used_pixels": used_pixels,
            "fill_percent": fill_percent,
            "free_bytes": free_bytes,
        }

    @classmethod
    def create_capacity_chart(
            cls,
            input_path: str,
            message: str,
            output_path: str,
    ) -> tuple[int, int, float]:
        if not message.strip():
            raise AppError("Введите текст для построения гистограммы.")

        analysis = cls.get_capacity_analysis(input_path, message)

        capacity_bits = int(analysis["capacity_bits"])
        capacity_bytes = int(analysis["capacity_bytes"])

        message_bytes = len(message.encode("utf-8"))
        marker_bytes = len(cls.END_MARKER.encode("utf-8"))

        parts = [0.25, 0.50, 0.75, 1.00]

        labels = []
        values = []
        payload_sizes = []

        for part in parts:
            current_message_bytes = max(1, int(message_bytes * part))
            payload_bytes = current_message_bytes + marker_bytes
            fill_percent = (payload_bytes / capacity_bytes * 100) if capacity_bytes else 0.0

            labels.append(f"{int(part * 100)}%")
            values.append(fill_percent)
            payload_sizes.append(payload_bytes)

        chart_width = 1200
        chart_height = 780

        image = Image.new("RGB", (chart_width, chart_height), "white")
        draw = ImageDraw.Draw(image)

        title_font = cls._load_font(30)
        text_font = cls._load_font(20)
        small_font = cls._load_font(17)

        title = "Гистограмма зависимости заполнения контейнера от размера сообщения"
        draw.text((120, 35), title, fill="black", font=title_font)

        draw.text(
            (650, 125),
            f"Емкость контейнера: {capacity_bits} бит / {capacity_bytes} байт",
            fill="black",
            font=text_font,
        )

        draw.text(
            (650, 155),
            f"Размер текущего сообщения: {message_bytes} байт",
            fill="black",
            font=text_font,
        )

        x0 = 170
        y0 = 610
        x1 = 1080
        y1 = 250

        draw.line((x0, y0, x1, y0), fill="black", width=3)
        draw.line((x0, y0, x0, y1), fill="black", width=3)

        # Читаемая вертикальная подпись оси Y
        y_label = "Заполнение, %"
        label_image = Image.new("RGBA", (260, 45), (255, 255, 255, 0))
        label_draw = ImageDraw.Draw(label_image)
        label_draw.text((0, 0), y_label, fill="black", font=text_font)

        rotated_label = label_image.rotate(90, expand=True)
        image.paste(rotated_label, (45, 330), rotated_label)

        draw.text(
            (360, 705),
            "Размер сообщения относительно введенного текста",
            fill="black",
            font=text_font,
        )

        max_value = max(values) if max(values) > 0 else 1
        max_scale = max(1, max_value * 1.3)

        steps = 5

        for step in range(steps + 1):
            value = max_scale * step / steps
            y = y0 - int((value / max_scale) * (y0 - y1))

            draw.line((x0 - 7, y, x0, y), fill="black", width=2)
            draw.text((x0 - 90, y - 12), f"{value:.3f}", fill="black", font=small_font)

            if step > 0:
                draw.line((x0, y, x1, y), fill=(220, 220, 220), width=1)

        bar_width = 130
        gap = 95
        start_x = 250

        for i, value in enumerate(values):
            bar_height = int((value / max_scale) * (y0 - y1))

            x_left = start_x + i * (bar_width + gap)
            x_right = x_left + bar_width
            y_top = y0 - bar_height

            draw.rectangle(
                (x_left, y_top, x_right, y0),
                fill=(90, 140, 220),
                outline="black",
                width=2,
            )

            draw.text(
                (x_left + 35, y0 + 15),
                labels[i],
                fill="black",
                font=text_font,
            )

            draw.text(
                (x_left + 5, y0 + 45),
                f"{payload_sizes[i]} байт",
                fill="black",
                font=small_font,
            )

            draw.text(
                (x_left + 10, y_top - 32),
                f"{value:.4f}%",
                fill="black",
                font=small_font,
            )

        image.save(output_path, "PNG")

        payload_bytes_100 = payload_sizes[-1]
        fill_percent_100 = values[-1]

        return payload_bytes_100, capacity_bytes, fill_percent_100

    @classmethod
    def encode(cls, input_path: str, output_path: str, message: str) -> int:
        """Скрывает сообщение в PNG-изображении."""
        if not message.strip():
            raise AppError("Введите текст для сокрытия.")

        image = Image.open(input_path).convert("RGBA")
        pixels = list(image.getdata())

        payload = cls.get_payload_bytes(message)
        bits = cls._bytes_to_bits(payload)

        capacity_bits = len(pixels) * 3

        if len(bits) > capacity_bits:
            max_bytes = capacity_bits // 8 - len(cls.END_MARKER.encode("utf-8"))
            raise AppError(f"Сообщение слишком большое. Максимум примерно {max_bytes} байт.")

        new_pixels = []
        bit_index = 0
        used_pixels = 0

        for r, g, b, a in pixels:
            channels = [r, g, b]
            pixel_used = False

            for i in range(3):
                if bit_index >= len(bits):
                    break

                channels[i] = (channels[i] & 0b11111110) | int(bits[bit_index])
                bit_index += 1
                pixel_used = True

            if pixel_used:
                used_pixels += 1

            new_pixels.append((channels[0], channels[1], channels[2], a))

        result = Image.new("RGBA", image.size)
        result.putdata(new_pixels)
        result.save(output_path, "PNG")

        return used_pixels

    @classmethod
    def decode(cls, input_path: str) -> str:
        """Извлекает скрытое сообщение из PNG-изображения."""
        image = Image.open(input_path).convert("RGBA")
        marker = cls.END_MARKER.encode("utf-8")

        bits: list[str] = []

        for r, g, b, _ in image.getdata():
            bits.extend([str(r & 1), str(g & 1), str(b & 1)])

            if len(bits) % 8 == 0:
                data = cls._bits_to_bytes(bits)
                marker_pos = data.find(marker)

                if marker_pos != -1:
                    try:
                        return data[:marker_pos].decode("utf-8")
                    except UnicodeDecodeError as exc:
                        raise AppError("Скрытые данные повреждены.") from exc

        raise AppError("В этом PNG скрытое сообщение не найдено.")

    @classmethod
    def create_difference_map(
        cls,
        original_path: str,
        encoded_path: str,
        output_path: str,
    ) -> tuple[int, int, float]:
        """Создает карту разницы между исходным и измененным PNG."""
        original = Image.open(original_path).convert("RGBA")
        encoded = Image.open(encoded_path).convert("RGBA")

        if original.size != encoded.size:
            raise AppError("Размеры изображений не совпадают.")

        width, height = original.size
        total_pixels = width * height
        changed_pixels = 0

        overlay = Image.new("RGBA", original.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        for index, (p1, p2) in enumerate(zip(original.getdata(), encoded.getdata())):
            if p1[:3] != p2[:3]:
                x = index % width
                y = index // width
                draw.point((x, y), fill=(255, 0, 0, 220))
                changed_pixels += 1

        result = Image.alpha_composite(encoded, overlay)
        result.save(output_path, "PNG")

        percent = changed_pixels / total_pixels * 100 if total_pixels else 0.0

        return changed_pixels, total_pixels, percent


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()

        self.setWindowTitle("Стеганография в PNG")
        self.resize(950, 740)

        self.original_path = ""
        self.encoded_path = ""
        self.current_preview_path = ""
        self.last_used_pixels = 0
        self.difference_map_path = ""
        self.capacity_chart_path = ""

        self.preview = QLabel("Предпросмотр изображения")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumHeight(280)
        self.preview.setStyleSheet("border: 1px solid #999; background: #fafafa;")

        self.input_path_edit = QLineEdit()
        self.input_path_edit.setReadOnly(True)

        self.output_path_edit = QLineEdit()
        self.output_path_edit.setPlaceholderText("Путь для сохранения PNG")

        self.info_label = QLabel("Информация об изображении появится после выбора PNG")
        self.info_label.setWordWrap(True)
        self.info_label.setStyleSheet("padding: 6px; background: #f3f3f3; border: 1px solid #ccc;")

        self.message_edit = QTextEdit()
        self.message_edit.setPlaceholderText("Введите текст, который нужно скрыть...")

        self.result_edit = QTextEdit()
        self.result_edit.setReadOnly(True)
        self.result_edit.setPlaceholderText("Здесь появится извлеченный текст...")

        self._build_ui()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)

        file_group = QGroupBox("PNG-файл")
        file_layout = QGridLayout(file_group)

        open_button = QPushButton("Открыть PNG")
        open_button.clicked.connect(self.open_image)

        save_button = QPushButton("Куда сохранить")
        save_button.clicked.connect(self.choose_output_path)

        file_layout.addWidget(QLabel("Выбранный файл:"), 0, 0)
        file_layout.addWidget(self.input_path_edit, 0, 1)
        file_layout.addWidget(open_button, 0, 2)

        file_layout.addWidget(QLabel("Сохранить результат:"), 1, 0)
        file_layout.addWidget(self.output_path_edit, 1, 1)
        file_layout.addWidget(save_button, 1, 2)

        preview_buttons = QHBoxLayout()

        show_original_button = QPushButton("Показать выбранный PNG")
        show_original_button.clicked.connect(lambda: self.show_preview(self.original_path))

        preview_buttons.addWidget(show_original_button)

        tabs = QTabWidget()
        tabs.addTab(self._create_hide_tab(), "Скрыть данные")
        tabs.addTab(self._create_extract_tab(), "Извлечь данные")

        main_layout.addWidget(file_group)
        main_layout.addWidget(self.info_label)
        main_layout.addWidget(self.preview)
        main_layout.addLayout(preview_buttons)
        main_layout.addWidget(tabs)

    def _create_hide_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        message_group = QGroupBox("Сообщение")
        message_layout = QVBoxLayout(message_group)
        message_layout.addWidget(self.message_edit)

        buttons = QHBoxLayout()

        encode_button = QPushButton("Скрыть сообщение")
        encode_button.clicked.connect(self.encode_message)

        capacity_button = QPushButton("Проверить вместимость")
        capacity_button.clicked.connect(self.show_capacity_info)

        chart_button = QPushButton("Построить гистограмму")
        chart_button.clicked.connect(self.save_capacity_chart)

        diff_button = QPushButton("Показать режим разницы")
        diff_button.clicked.connect(self.show_difference_map)

        clear_button = QPushButton("Очистить все")
        clear_button.clicked.connect(self.clear_all_fields)

        buttons.addWidget(encode_button)
        buttons.addWidget(capacity_button)
        buttons.addWidget(chart_button)
        buttons.addWidget(diff_button)
        buttons.addWidget(clear_button)

        layout.addWidget(message_group)
        layout.addLayout(buttons)

        return tab

    def _create_extract_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        result_group = QGroupBox("Результат")
        result_layout = QVBoxLayout(result_group)
        result_layout.addWidget(self.result_edit)

        buttons = QHBoxLayout()

        check_button = QPushButton("Проверить PNG")
        check_button.clicked.connect(self.check_hidden_message)

        decode_button = QPushButton("Извлечь сообщение")
        decode_button.clicked.connect(self.decode_message)

        clear_button = QPushButton("Очистить все")
        clear_button.clicked.connect(self.clear_all_fields)

        buttons.addWidget(check_button)
        buttons.addWidget(decode_button)
        buttons.addWidget(clear_button)

        layout.addWidget(result_group)
        layout.addLayout(buttons)

        return tab

    def open_image(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите PNG",
            "",
            "PNG Images (*.png)",
        )

        if not file_path:
            return

        self.original_path = file_path
        self.encoded_path = ""
        self.last_used_pixels = 0
        self.difference_map_path = ""

        self.input_path_edit.setText(file_path)
        self.show_preview(file_path)

        src = Path(file_path)
        self.output_path_edit.setText(str(src.with_name(f"{src.stem}_encoded.png")))

        self.update_image_info_label(file_path)

    def choose_output_path(self) -> None:
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить PNG",
            self.output_path_edit.text().strip() or "encoded.png",
            "PNG Images (*.png)",
        )

        if file_path:
            if not file_path.lower().endswith(".png"):
                file_path += ".png"

            self.output_path_edit.setText(file_path)

    def show_preview(self, path: str) -> None:
        if not path:
            self.show_error("Файл еще не выбран или не создан.")
            return

        if not Path(path).exists():
            self.show_error("Файл не найден.")
            return

        pixmap = QPixmap(path)

        if pixmap.isNull():
            self.show_error("Не удалось открыть изображение.")
            return

        self.current_preview_path = path
        self.preview.setPixmap(
            pixmap.scaled(
                self.preview.size(),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )
        )

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)

        if self.current_preview_path:
            self.show_preview(self.current_preview_path)

    def encode_message(self) -> None:
        input_path = self.input_path_edit.text().strip()
        output_path = self.output_path_edit.text().strip()
        text = self.message_edit.toPlainText()

        if not input_path:
            self.show_error("Сначала выберите PNG-файл.")
            return

        if not output_path:
            self.show_error("Укажите путь для сохранения результата.")
            return

        try:
            used_pixels = PngLSB.encode(input_path, output_path, text)
            fill_percent = PngLSB.get_fill_percent(used_pixels, input_path)

            self.encoded_path = output_path
            self.last_used_pixels = used_pixels

            self.show_preview(output_path)
            self.update_image_info_label(input_path, used_pixels, fill_percent)

            QMessageBox.information(
                self,
                "Готово",
                f"Сообщение скрыто.\n"
                f"Файл сохранен:\n{output_path}\n\n"
                f"Использовано пикселей: {used_pixels}.\n"
                f"Заполнено изображения: {fill_percent:.4f}%.",
            )

        except Exception as exc:
            self.show_error(str(exc))

    def decode_message(self) -> None:
        input_path = self.get_stego_path()

        if not input_path:
            self.show_error("Сначала выберите PNG-файл со скрытым сообщением.")
            return

        try:
            text = PngLSB.decode(input_path)
            self.result_edit.setPlainText(text)

            QMessageBox.information(
                self,
                "Готово",
                "Сообщение успешно извлечено.",
            )

        except Exception as exc:
            self.show_error(str(exc))

    def check_hidden_message(self) -> None:
        input_path = self.get_stego_path()

        if not input_path:
            self.show_error("Сначала выберите PNG-файл для проверки.")
            return

        try:
            hidden_text = PngLSB.decode(input_path)
            used_pixels = PngLSB.get_used_pixel_count(hidden_text)
            fill_percent = PngLSB.get_fill_percent(used_pixels, input_path)

            QMessageBox.information(
                self,
                "Проверка PNG",
                f"В PNG найдено скрытое сообщение.\n"
                f"Использовано пикселей: {used_pixels}.\n"
                f"Занято примерно: {fill_percent:.4f}% изображения.\n",
            )

        except Exception:
            QMessageBox.information(
                self,
                "Проверка PNG",
                "Скрытое сообщение в выбранном PNG не найдено.",
            )

    def save_capacity_chart(self) -> None:
        input_path = self.input_path_edit.text().strip()
        text = self.message_edit.toPlainText()

        if not input_path:
            self.show_error("Сначала выберите PNG-файл.")
            return

        if not text.strip():
            self.show_error("Введите текст для построения гистограммы.")
            return

        try:
            src = Path(self.output_path_edit.text().strip() or input_path)
            chart_path = src.with_name(f"{src.stem}_capacity_histogram.png")

            payload_bytes, capacity_bytes, fill_percent = PngLSB.create_capacity_chart(
                input_path,
                text,
                str(chart_path),
            )

            self.capacity_chart_path = str(chart_path)

            QMessageBox.information(
                self,
                "Гистограмма сохранена и построена",
                f"Практическая вместимость контейнера: {capacity_bytes} байт\n"
                f"Заполнение при текущем сообщении: {fill_percent:.4f}%.",
            )

        except Exception as exc:
            self.show_error(str(exc))

    def show_capacity_info(self) -> None:
        input_path = self.input_path_edit.text().strip()

        if not input_path:
            self.show_error("Сначала выберите PNG-файл.")
            return

        try:
            width, height, total_pixels, capacity_bits, capacity_bytes = PngLSB.get_image_info(input_path)
            text_bytes = len(self.message_edit.toPlainText().encode("utf-8"))

            QMessageBox.information(
                self,
                "Вместимость PNG",
                f"Размер изображения: {width} × {height}\n"
                f"Всего пикселей: {total_pixels}\n"
                f"Емкость в битах: {capacity_bits}\n"
                f"Примерная вместимость: {capacity_bytes} байт\n"
                f"Текущий текст: {text_bytes} байт",
            )

        except Exception as exc:
            self.show_error(str(exc))

    def show_difference_map(self) -> None:
        if not self.original_path:
            self.show_error("Сначала выберите исходный PNG-файл.")
            return

        if not self.encoded_path or not Path(self.encoded_path).exists():
            self.show_error("Сначала скройте сообщение, чтобы создать измененный PNG.")
            return

        try:
            src = Path(self.encoded_path)
            diff_path = src.with_name(f"{src.stem}_difference_map.png")

            changed, total, percent = PngLSB.create_difference_map(
                self.original_path,
                self.encoded_path,
                str(diff_path),
            )

            self.difference_map_path = str(diff_path)
            self.show_preview(self.difference_map_path)

            QMessageBox.information(
                self,
                "Режим разницы",
                f"Карта разницы сохранена:\n{diff_path}\n\n"
                f"Красным цветом отмечены пиксели, которые изменились.\n\n"
                f"Изменённых пикселей: {changed} из {total}.\n"
                f"Процент изменений: {percent:.4f}%.",
            )

        except Exception as exc:
            self.show_error(str(exc))

    def update_image_info_label(
        self,
        path: str,
        used_pixels: int = 0,
        fill_percent: float = 0.0,
    ) -> None:
        try:
            width, height, total_pixels, _, capacity_bytes = PngLSB.get_image_info(path)

            text = (
                f"Изображение: {width} × {height} px | "
                f"Пикселей: {total_pixels} | "
                f"Каналы: R, G, B | "
                f"Вместимость: примерно {capacity_bytes} байт"
            )

            if used_pixels > 0:
                text += (
                    f" | Использовано пикселей: {used_pixels} "
                    f"| Заполнено: {fill_percent:.4f}%"
                )

            self.info_label.setText(text)

        except Exception:
            self.info_label.setText("Не удалось получить информацию об изображении")

    def get_stego_path(self) -> str:
        if self.encoded_path and Path(self.encoded_path).exists():
            return self.encoded_path

        selected_path = self.input_path_edit.text().strip()

        if selected_path and Path(selected_path).exists():
            return selected_path

        return ""

    def clear_all_fields(self) -> None:
        self.original_path = ""
        self.encoded_path = ""
        self.current_preview_path = ""
        self.last_used_pixels = 0
        self.difference_map_path = ""
        self.capacity_chart_path = ""

        self.input_path_edit.clear()
        self.output_path_edit.clear()
        self.message_edit.clear()
        self.result_edit.clear()

        self.preview.clear()
        self.preview.setText("Предпросмотр изображения")

        self.info_label.setText("Информация об изображении появится после выбора PNG")

    def show_error(self, message: str) -> None:
        QMessageBox.critical(self, "Ошибка", message)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())