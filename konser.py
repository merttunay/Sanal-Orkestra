from time import monotonic
import cv2
import numpy as np
import sounddevice as sd
from klavye import W, H, TOP
from kamera import tracker, fingers
from tuslar import Keyboard
from gorunum import View, INK
from ses import Sound

WINDOW = "Hava Piyano"


class Concert:
    def __init__(self):
        self.keyboard = Keyboard()
        self.sound = Sound()
        self.view = View()
        self.show_hand = True
        self.flash = {}
        self.labels = True
        self.down = set()
        self.hands = []
        self.message("Parmaklarını tuşların üzerine getir   •   Boşluk ile hizala", 5)

    def message(self, text, seconds=2):
        self.text = text
        self.until = monotonic() + seconds

    def perform(self, hands, hits):
        self.hands = hands
        pressed = {h.targets[i]: h.color for h in self.keyboard.tracks for i in h.played}
        pressed.update({h.targets[i]: h.color for h in hands for i in h.played})
        for n in self.down - pressed.keys():
            self.sound.release(n)
        for n, gain in hits.items():
            if n in pressed and n not in self.down:
                self.flash[n] = (monotonic(), pressed[n])
                self.sound.play(n, gain)
        self.down = set(pressed)

    def move(self, offset):
        self.keyboard.move(offset)
        self.view.locations.clear()
        self.perform([], {})

    def key(self, ch):
        if ch == "x":
            self.sound.mute()
            self.flash.clear()
        elif ch == "v":
            self.show_hand = not self.show_hand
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
        if H - 55 <= y < H - 21:
            if abs(x - 100) < 76:
                self.key(" ")
            elif abs(x - (W - 110)) < 85:
                self.key("v")
        elif x < 145 and 16 <= y < 50:
            self.key("c")

    def draw(self, frame, hands, now, warning=""):
        self.view.draw(frame, self, hands, now, warning)


def main():
    app = Concert()
    camera = cv2.VideoCapture(0)
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    stream = None
    try:
        try:
            stream = sd.OutputStream(
                samplerate=44100, channels=1, callback=app.sound.audio, blocksize=256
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
                            "Serbest tuşlar / kamera", image.shape, "ses", stream is not None, flush=True
                        )
                    stamp = max(stamp + 1, int(now * 1000))
                    learning = app.keyboard.calibration is not None
                    hands, hits = app.keyboard.detect(fingers(frame, model, stamp), now, frame)
                    if learning and app.keyboard.calibration is None:
                        app.message("El ayarlandı   •   Diğer el için C", 3)
                else:
                    app.keyboard.tracks.clear()
                    hands, hits = [], {}
                    frame = np.full((H, W, 3), INK, np.uint8)
                    warning = "Kamera açılamadı   •   R ile yeniden dene"
                app.perform(hands, hits)
                app.draw(frame, hands, monotonic(), warning)
                cv2.imshow(WINDOW, frame)
                key = cv2.waitKey(3 if ok else 50) & 255
                if key == 27 or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
                if key in (ord("r"), ord("R")) and not ok:
                    camera.release()
                    camera = cv2.VideoCapture(0)
                elif key != 255:
                    app.key(chr(key).lower())
    finally:
        camera.release()
        if stream:
            stream.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
