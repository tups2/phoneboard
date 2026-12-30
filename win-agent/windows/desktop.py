"""Chụp màn hình, chuột, bàn phím và hộp thoại trên Windows."""
import ctypes
import os
import time

user32 = ctypes.windll.user32
# Phải gọi trước khi nạp mss/pyautogui, nếu không click sẽ lệch khi màn hình phóng to 125-150%.
user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
if not user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
    user32.SetProcessDPIAware()
user32.GetForegroundWindow.restype = ctypes.c_void_p
user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]

import mss  # noqa: E402
import pyautogui  # noqa: E402
from PIL import Image  # noqa: E402
from pynput import keyboard  # noqa: E402

pyautogui.FAILSAFE = True  # đẩy chuột vào góc màn hình để dừng
pyautogui.PAUSE = 0.05
MODIFIERS = ("ctrl", "alt", "shift", "win")
EDGE = 3  # không để AI tự chạm góc failsafe


class Desktop:
    keys = frozenset(pyautogui.KEYBOARD_KEYS)

    def __init__(self):
        self.width, self.height = pyautogui.size()
        self._typer = keyboard.Controller()
        keyboard.GlobalHotKeys({"<ctrl>+<alt>+q": self._panic}).start()

    @staticmethod
    def _panic():
        """Dừng ngay cả khi đang chờ mô hình trả lời."""
        try:
            pyautogui.FAILSAFE = False
            pyautogui.mouseUp()
            for key in MODIFIERS:
                pyautogui.keyUp(key)
        finally:
            os._exit(130)

    def hide_console(self):
        user32.ShowWindow(user32.GetForegroundWindow(), 6)
        time.sleep(0.5)

    def screenshot(self):
        with mss.mss() as grabber:
            shot = grabber.grab({"left": 0, "top": 0, "width": self.width, "height": self.height})
        return Image.frombytes("RGB", shot.size, shot.rgb)

    def _inside(self, x, y):
        return (min(max(x, EDGE), self.width - 1 - EDGE),
                min(max(y, EDGE), self.height - 1 - EDGE))

    def click(self, x, y, button="left", count=1):
        pyautogui.moveTo(*self._inside(x, y), duration=0.2)
        pyautogui.click(button=button, clicks=count, interval=0.08)

    def drag(self, x, y, x2, y2):
        pyautogui.moveTo(*self._inside(x, y), duration=0.2)
        pyautogui.dragTo(*self._inside(x2, y2), duration=0.6, button="left")

    def scroll(self, x, y, amount):
        pyautogui.moveTo(*self._inside(x, y))
        pyautogui.scroll(amount * 120)

    def type_text(self, text):
        # pynput gửi thẳng Unicode nên gõ được tiếng Việt có dấu.
        for char in text:
            pyautogui.failSafeCheck()
            self._typer.type(char)
            time.sleep(0.01)

    def press(self, keys):
        pyautogui.hotkey(*keys)

    def ask(self, message):
        """Hộp Yes/No (mặc định No). Trả False nếu không đưa được cửa sổ cũ trở lại."""
        window = user32.GetForegroundWindow()
        # YESNO | ICONWARNING | DEFBUTTON2 | SETFOREGROUND | TOPMOST
        yes = user32.MessageBoxW(None, message, "AI xin phép", 0x4 | 0x30 | 0x100 | 0x10000 | 0x40000) == 6
        if yes and window:
            user32.SetForegroundWindow(window)
            time.sleep(0.3)
            if user32.GetForegroundWindow() != window:
                self.tell("Cửa sổ đang dùng đã thay đổi nên thao tác bị huỷ.")
                return False
        return yes

    def tell(self, message):
        user32.MessageBoxW(None, message, "AI điều khiển máy tính", 0x40 | 0x10000 | 0x40000)
