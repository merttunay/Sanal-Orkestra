from pathlib import Path

import cv2
import mediapipe as mp


def open_camera():
    camera = cv2.VideoCapture(0)
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    return camera


def tracker():
    path = Path(__file__).with_name("hand_landmarker.task")
    options = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_hands=2,
        min_hand_detection_confidence=0.45,
        min_hand_presence_confidence=0.46,
        min_tracking_confidence=0.45,
    )
    return mp.tasks.vision.HandLandmarker.create_from_options(options)


def fingers(frame, hands, timestamp):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    return hands.detect_for_video(image, timestamp)
