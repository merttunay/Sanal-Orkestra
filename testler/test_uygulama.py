from contextlib import ExitStack
from unittest.mock import MagicMock, call, patch

import numpy as np

import konser


def check_frame():
    app = konser.Concert()
    model = MagicMock()
    model.detect_for_video.return_value.hand_landmarks = []
    image = np.zeros((630, 1120, 3), np.uint8)
    image[:, 0] = [10, 20, 30]

    for timestamp in (1000, 1001):
        frame = app.process_frame(image, model, 1.0)
        model_image, time = model.detect_for_video.call_args.args
        assert time == timestamp
        assert tuple(frame[0, -1]) == (10, 20, 30)
        assert tuple(model_image.numpy_view()[0, -1]) == (30, 20, 10)
        assert not app.hands and not app.down and not app.sound.events
    print("OK: mirrored frame, RGB conversion, increasing timestamps and silence without hands")


def run():
    blank = np.full((720, 1280, 3), 77, np.uint8)
    keys = [ord(key) for key in "rawsedftgyhujk1231v 850n+-cc"] + [27]
    with ExitStack() as stack:
        cv = konser.cv2
        devices = stack.enter_context(patch.object(cv, "VideoCapture"))
        camera = devices.return_value
        camera.read.side_effect = [(False, None)] + [(True, blank)] * (len(keys) - 1)
        stream = stack.enter_context(patch.object(konser, "sd", MagicMock())).OutputStream
        for method in ("namedWindow", "setMouseCallback", "destroyAllWindows"):
            stack.enter_context(patch.object(cv, method))
        stack.enter_context(patch.object(cv, "getWindowProperty", return_value=1))
        stack.enter_context(patch.object(cv, "waitKey", side_effect=keys))
        frames = stack.enter_context(patch.object(cv, "imshow"))
        stack.enter_context(patch("builtins.print"))
        konser.main()
        assert frames.call_count == len(keys)
        image = frames.call_args.args[1]
        assert image.shape == (630, 1120, 3) and np.ptp(image) > 100
        assert devices.call_count == camera.release.call_count == 2
        settings = [call(cv.CAP_PROP_FRAME_WIDTH, 1280), call(cv.CAP_PROP_FRAME_HEIGHT, 720)]
        assert camera.set.call_args_list == settings * 2
        stream.return_value.start.assert_called_once()
        stream.return_value.close.assert_called_once()
        click = cv.setMouseCallback.call_args.args[1]
        before = click.__self__.show_hand
        click(cv.EVENT_MOUSEMOVE, 1010, 590)
        assert click.__self__.show_hand == before
        click(cv.EVENT_LBUTTONDOWN, 1010, 590)
        assert click.__self__.show_hand != before
        for x in range(22, 1100, 10):
            for y in (355, 480):
                click(cv.EVENT_LBUTTONDOWN, x, y)
                click(cv.EVENT_LBUTTONUP, x, y)
        data = np.zeros((4096, 1), np.float32)
        stream.call_args.kwargs["callback"](data, len(data), None, None)
        assert np.isfinite(data).all() and not np.any(data)
    print(
        "OK: simulated camera, reconnect, real model, window rendering, shortcuts, audio callback, shutdown"
    )


if __name__ == "__main__":
    check_frame()
    run()
