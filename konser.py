from time import monotonic

import cv2
import numpy as np
import sounddevice as sd

from calgilar import MODES, Player
from gorunum import INK, draw
from kamera import fingers, open_camera, tracker
from klavye import TOP, H, W
from ornekler import RATE
from ses import Sound
from tuslar import Keyboard

WINDOW = "Sanal Orkestra"


class Concert:
    def __init__(self):
        self.keyboard = Keyboard()
        self.mode = 0
        self.player = Player()
        self.sound = Sound()
        self.show_hand = True
        self.labels = True
        self.down = {}
        self.hands = []
        self.message("Parmaklarını tuşların üzerine getir   •   Boşluk ile hizala", 5)

    def message(self, text, seconds=2):
        self.text = text
        self.until = monotonic() + seconds

    def switch(self, mode):
        if mode == self.mode:
            return
        self.key("x")
        self.mode = mode
        self.keyboard.piano = mode == 0
        self.keyboard.calibration = None
        self.keyboard.prompt = ""
        self.message(
            (
                "Boşluk ile hizala",
                "Çizgiyi aşağı geç   •   Hi-hat ve trampetin kenarını da dene",
                "Bir elinle akor tut, diğeriyle çal   •   Tek elle perde seçebilirsin",
            )[mode],
            5,
        )

    def perform(self, hands, hits, now=None):
        self.hands = hands
        if self.mode:
            self.player.play(hands, self.mode, monotonic() if now is None else now, self.sound)
            return
        pressed = {}
        for hand in sorted(self.keyboard.tracks, key=lambda h: h.color):
            for note, _ in hand.held.values():
                pressed.setdefault(note, hand.color)
        for n in self.down.keys() - pressed.keys():
            self.sound.release(n)
        for n, gain in hits.items():
            if n in pressed and n not in self.down:
                self.sound.play(n, gain)
        self.down = pressed

    def move(self, offset):
        self.keyboard.move(offset)
        self.perform([], {})

    def key(self, ch):
        if ch in ("1", "2", "3"):
            self.switch(int(ch) - 1)
        elif ch == "x":
            self.player = Player()
            self.hands = []
            self.sound.mute()
            self.keyboard.tracks.clear()
            self.down.clear()
        elif ch == "v":
            self.show_hand = not self.show_hand
        elif self.mode:
            return
        elif ch == " ":
            if self.hands:
                tips = np.vstack([h.tips for h in self.hands])
                self.move(round(np.median(tips[:, 1]) - TOP - 161))
                self.message("Klavye hizalandı   •   8 yukarı   5 aşağı   0 sıfırla")
            else:
                self.message("Hizalamak için ellerini kameraya göster")
        elif ch in ("8", "5", "0"):
            self.move(0 if ch == "0" else self.keyboard.shift + (-12 if ch == "8" else 12))
        elif ch == "c":
            self.keyboard.calibrate()
            self.perform([], {})
            self.message("Ayar iptal edildi" if not self.keyboard.calibration else "Bir elini göster")
        elif ch == "n":
            self.labels = not self.labels
        elif ch in ("+", "=", "-"):
            step = 0.015 if ch == "-" else -0.015
            self.keyboard.threshold = max(0.075, min(0.24, self.keyboard.threshold + step))
            self.message(
                "Hassasiyet   " + str(round((0.24 - self.keyboard.threshold) / 0.015) + 1) + " / 12"
            )

    def click(self, event, x, y, *args):
        if event != cv2.EVENT_LBUTTONDOWN:
            return
        if 16 <= y < 50:
            for i in range(len(MODES)):
                if abs(x - (W // 2 + (i - 1) * 140)) < 62:
                    self.switch(i)
                    return
        if H - 55 <= y < H - 21:
            if abs(x - 100) < 76:
                self.key(" ")
            elif abs(x - (W - 110)) < 85:
                self.key("v")
        elif x < 145 and 16 <= y < 50:
            self.key("c")


def main():
    app = Concert()
    camera = open_camera()
    stream = None
    try:
        try:
            stream = sd.OutputStream(
                samplerate=RATE, channels=1, callback=app.sound.audio, blocksize=256
            )
            stream.start()
        except sd.PortAudioError as error:
            print(error)
            stream = None
        cv2.namedWindow(WINDOW)
        cv2.setMouseCallback(WINDOW, app.click)
        stamp = 0
        with tracker() as model:
            while True:
                ok, image = camera.read()
                now = monotonic()
                warning = "" if stream else "Ses çıkışı açılamadı"
                if ok:
                    frame = cv2.resize(cv2.flip(image, 1), (W, H))
                    if not stamp:
                        print(
                            WINDOW,
                            "kamera",
                            image.shape,
                            "ses",
                            app.sound.sources if stream else "kapalı",
                            flush=True,
                        )
                    stamp = max(stamp + 1, int(now * 1000))
                    learning = app.keyboard.calibration is not None
                    hands, hits = app.keyboard.detect(fingers(frame, model, stamp), now, frame)
                    if learning and app.keyboard.calibration is None:
                        app.message("El ayarlandı   •   Diğer el için C", 3)
                else:
                    hands, hits = app.keyboard.step([], now)
                    frame = np.full((H, W, 3), INK, np.uint8)
                    warning = "Kamera açılamadı   •   R ile yeniden dene"
                app.perform(hands, hits, now)
                draw(frame, app, hands, now, warning)
                cv2.imshow(WINDOW, frame)
                key = cv2.waitKey(3 if ok else 50) & 255
                if key == 27 or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
                if key in (ord("r"), ord("R")) and not ok:
                    camera.release()
                    camera = open_camera()
                elif key != 255:
                    app.key(chr(key).lower())
    finally:
        camera.release()
        if stream:
            stream.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
