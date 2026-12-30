import sys
import threading
import time
from typing import Dict


def _import_mediapipe():
    """Import MediaPipe without tripping over an unrelated, broken TensorFlow install.

    MediaPipe's optional doc-gen dependency imports TensorFlow when it is present.
    Temporary blocking it makes source runs behave like the frozen build, where
    TensorFlow is excluded.
    """
    sentinel = object()
    previous = sys.modules.get("tensorflow", sentinel)
    sys.modules["tensorflow"] = None  # type: ignore[assignment]
    try:
        import mediapipe as mp

        return mp
    finally:
        if previous is sentinel:
            sys.modules.pop("tensorflow", None)
        else:
            sys.modules["tensorflow"] = previous  # type: ignore[assignment]


class VisionGuard:
    def __init__(self) -> None:
        self._running = False
        self._thread = None
        self._status = "off"
        self._last_seen = 0.0

    def status(self) -> Dict[str, object]:
        return {"status": self._status, "running": self._running}

    def start(self) -> Dict[str, object]:
        if self._running:
            return self.status()
        self._running = True
        self._status = "starting"
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self.status()

    def stop(self) -> Dict[str, object]:
        self._running = False
        self._status = "off"
        return self.status()

    def _loop(self) -> None:
        cap = None
        try:
            import cv2

            mp = _import_mediapipe()

            mp_face = mp.solutions.face_detection.FaceDetection(
                model_selection=0, min_detection_confidence=0.55
            )
            cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            if not cap.isOpened():
                self._status = "no_camera"
                self._running = False
                return

            self._last_seen = time.time()
            while self._running:
                ok, frame = cap.read()
                if not ok:
                    time.sleep(0.3)
                    continue
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                res = mp_face.process(rgb)
                if res.detections:
                    self._last_seen = time.time()
                    self._status = "focused"
                else:
                    if time.time() - self._last_seen > 5:
                        self._status = "away"
                time.sleep(0.35)
        except Exception:
            self._status = "unavailable"
            self._running = False
        finally:
            if cap is not None:
                cap.release()
