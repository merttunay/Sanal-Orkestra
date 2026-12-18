from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

import numpy as np

import konser


def run():
    blank = np.full((720, 1280, 3), 77, np.uint8)
    keys = [ord(key) for key in "rwa1sv2 850n+-cc"] + [27]
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        stack.enter_context(patch.object(konser, "__file__", str(Path(tmp) / "konser.py")))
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
        stream.return_value.start.assert_called_once()
        stream.return_value.close.assert_called_once()
        data = np.zeros((4096, 1), np.float32)
        stream.call_args.kwargs["callback"](data, len(data), None, None)
        assert np.isfinite(data).all() and np.max(abs(data)) > 0.001
    print(
        "OK: simulated camera, reconnect, real model, window rendering, shortcuts, audio callback, shutdown"
    )


if __name__ == "__main__":
    run()
