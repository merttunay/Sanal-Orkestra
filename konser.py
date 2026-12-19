from time import monotonic

import cv2
import numpy as np
import sounddevice as sd

from calgilar import MODES, PIANO, Player
from gorunum import INK, draw
from kamera import detect_hands, open_camera, tracker
from klavye import TOP, H, W
from ornekler import RATE
from ses import Sound
from tuslar import Keyboard

WINDOW = "Sanal Orkestra"
HINTS = (
    "Boşluk ile hizala",
    "Çizgiyi aşağı geç   •   Hi-hat ve trampetin kenarını da dene",
    "Bir elinle akor tut, diğeriyle çal   •   Tek elle perde seçebilirsin",
)


class Concert:
    def __init__(self):
        self.keyboard = Keyboard()
        self.mode = PIANO
        self.timestamp = 0
        self.player = Player()
        self.sound = Sound()
        self.show_hand = True
        self.labels = True
        self.down = {}
        self.hands = []
        self.message("Parmaklarını tuşların üzerine getir   •   Boşluk ile hizala", 5)

    def process_frame(self, image, model, now):
        frame = cv2.resize(cv2.flip(image, 1), (W, H))
        self.timestamp = max(self.timestamp + 1, int(now * 1000))
        result = detect_hands(frame, model, self.timestamp)
        hands, hits = self.keyboard.detect(result, now, frame)
        self.perform(hands, hits, now)
        return frame

    def perform(self, hands, hits, now=None):
        self.hands = hands
        if self.mode == PIANO:
            self.play_piano(hits)
        else:
            self.player.play(hands, self.mode, monotonic() if now is None else now, self.sound)

    def play_piano(self, hits):
        pressed = {}
        for hand in sorted(self.keyboard.tracks, key=lambda hand: hand.color):
            for note, _ in hand.held.values():
                pressed.setdefault(note, hand.color)

        for note in self.down.keys() - pressed.keys():
            self.sound.release(note)
        for note, volume in hits.items():
            if note in pressed and note not in self.down:
                self.sound.play(note, volume)
        self.down = pressed

    def message(self, text, seconds=2):
        self.text = text
        self.until = monotonic() + seconds

    def stop(self):
        self.sound.mute()
        self.player = Player()
        self.keyboard.tracks.clear()
        self.hands = []
        self.down.clear()

    def switch(self, mode):
        if mode == self.mode:
            return
        self.stop()
        self.mode = mode
        self.keyboard.piano = mode == PIANO
        self.keyboard.calibration = None
        self.keyboard.prompt = ""
        self.message(HINTS[mode], 5)

    def move(self, offset):
        self.keyboard.move(offset)
        self.perform([], {})

    def key(self, ch):
        if ch in ("1", "2", "3"):
            self.switch(int(ch) - 1)
        elif ch == "x":
            self.stop()
        elif ch == "v":
            self.show_hand = not self.show_hand
        elif self.mode == PIANO:
            self.piano_key(ch)

    def piano_key(self, ch):
        if ch == " ":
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
            level = 1 + round((0.24 - self.keyboard.threshold) / 0.015)
            self.message(f"Hassasiyet   {level} / 12")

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


def open_audio(sound):
    stream = None
    try:
        stream = sd.OutputStream(samplerate=RATE, channels=1, callback=sound.audio, blocksize=256)
        stream.start()
        print(WINDOW, "ses", sound.sources, flush=True)
        return stream
    except sd.PortAudioError as error:
        if stream is not None:
            stream.close()
        print(error)
        return None


def main():
    app = Concert()
    camera = open_camera()
    stream = None
    try:
        stream = open_audio(app.sound)
        cv2.namedWindow(WINDOW)
        cv2.setMouseCallback(WINDOW, app.click)
        with tracker() as model:
            while True:
                ok, image = camera.read()
                now = monotonic()
                if ok:
                    calibrating = app.keyboard.calibration is not None
                    frame = app.process_frame(image, model, now)
                    if calibrating and app.keyboard.calibration is None:
                        app.message("El ayarlandı   •   Diğer el için C", 3)
                    warning = "" if stream else "Ses çıkışı açılamadı"
                else:
                    app.keyboard.step([], now)
                    app.perform([], {}, now)
                    frame = np.full((H, W, 3), INK, np.uint8)
                    warning = "Kamera açılamadı   •   R ile yeniden dene"

                draw(frame, app, app.hands, now, warning)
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
