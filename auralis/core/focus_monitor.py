from __future__ import annotations

from pathlib import Path
import math
import time

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtGui import QImage

try:
    import cv2  # type: ignore
except Exception:  # pragma: no cover - optional dependency at runtime
    cv2 = None

try:
    import mediapipe as mp  # type: ignore
    from mediapipe.tasks import python  # type: ignore
    from mediapipe.tasks.python.vision import (  # type: ignore
        FaceLandmarker,
        FaceLandmarkerOptions,
        GestureRecognizer,
        GestureRecognizerOptions,
        HandLandmarker,
        HandLandmarkerOptions,
        ObjectDetector,
        ObjectDetectorOptions,
        PoseLandmarker,
        PoseLandmarkerOptions,
        RunningMode,
    )
except Exception:  # pragma: no cover - optional dependency at runtime
    mp = None
    python = None
    ObjectDetector = None
    ObjectDetectorOptions = None
    PoseLandmarker = None
    PoseLandmarkerOptions = None
    FaceLandmarker = None
    FaceLandmarkerOptions = None
    GestureRecognizer = None
    GestureRecognizerOptions = None
    HandLandmarker = None
    HandLandmarkerOptions = None
    RunningMode = None


LEFT_EYE_CENTER = [33, 133]
RIGHT_EYE_CENTER = [362, 263]
FINGERTIP_INDICES = [4, 8, 12, 16, 20]
EYE_RUB_THRESHOLD = 0.05
RUB_FRAME_REQUIREMENT = 12
LIP_OPEN_THRESHOLD = 0.055
YAWN_FRAMES_REQUIRED = 12
GESTURE_HOLD_THRESHOLD = 8
SWIPE_DELTA_THRESHOLD = 0.16
SWIPE_COOLDOWN_SECONDS = 1.2
PRESENCE_FRAME_THRESHOLD = 18
ABSENCE_FRAME_THRESHOLD = 45
MOUTH_INDICES = [0, 13, 14, 17, 61, 78, 81, 84, 291, 308, 311, 314]
NAIL_BITE_FRAME_REQUIREMENT = 10
DETECTION_INTERVAL = 2
PROCESS_WIDTH = 640
PROCESS_HEIGHT = 360


class FocusMonitorThread(QThread):
    frame_ready = pyqtSignal(QImage)
    status_changed = pyqtSignal(str)
    event_detected = pyqtSignal(str, str, str)
    gesture_command = pyqtSignal(str, str, str)
    gesture_seen = pyqtSignal(str)
    presence_changed = pyqtSignal(str)
    log_message = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._running = False
        self._last_emit_at: dict[str, float] = {}
        self._frame_idx = 0
        self._yawn_counter = 0
        self._eye_rub_counter = 0
        self._closed_counter = 0
        self._calibration_ear_values: list[float] = []
        self._calibrated_ear: float | None = None
        self._gesture_hold_frames = {
            "open_palm": 0,
            "closed_fist": 0,
            "thumbs_up": 0,
            "peace_sign": 0,
            "call_gesture": 0,
        }
        self._nail_biting_counter = 0
        self._last_seen_gesture = "None"
        self._last_presence_state = "Searching for user"
        self._presence_counter = 0
        self._absence_counter = 0
        self._last_open_palm_x: float | None = None
        self._last_swipe_at = 0.0

    def stop(self) -> None:
        self._running = False
        self.wait(1200)

    def _emit_once(self, key: str, title: str, body: str, cooldown: float = 8.0) -> None:
        now = time.time()
        if now - self._last_emit_at.get(key, 0.0) >= cooldown:
            self._last_emit_at[key] = now
            self.event_detected.emit(key, title, body)
            self.log_message.emit(f"{title}: {body}")

    def _emit_gesture(self, key: str, command: str, title: str, body: str, cooldown: float = 4.0) -> None:
        now = time.time()
        if now - self._last_emit_at.get(key, 0.0) >= cooldown:
            self._last_emit_at[key] = now
            self.gesture_command.emit(command, title, body)
            self.log_message.emit(f"{title}: {body}")

    def _set_seen_gesture(self, gesture_name: str) -> None:
        if gesture_name != self._last_seen_gesture:
            self._last_seen_gesture = gesture_name
            self.gesture_seen.emit(gesture_name)

    def _set_presence_state(self, presence_state: str) -> None:
        if presence_state != self._last_presence_state:
            self._last_presence_state = presence_state
            self.presence_changed.emit(presence_state)

    def _find_model(self, *names: str) -> str | None:
        module_root = Path(__file__).resolve().parents[2]
        roots = [
            Path.cwd(),
            module_root,
            module_root / "_imports" / "chronologicc" / "chronologicc",
            Path.cwd() / "_imports" / "chronologicc" / "chronologicc",
        ]
        for root in roots:
            for name in names:
                match = root / name
                if match.exists():
                    return str(match)
        return None

    def _build_detectors(self):
        if cv2 is None:
            return None
        if mp is None or python is None:
            self.status_changed.emit("Camera ready. MediaPipe is not installed.")
            return None

        object_path = self._find_model("efficientdet_lite2.tflite")
        pose_path = self._find_model("pose.task")
        face_path = self._find_model("face.task")
        hand_path = self._find_model("hand.task")
        gesture_path = self._find_model("gesture_recognizer.task")
        loaded_labels: list[str] = []
        missing_labels: list[str] = []

        if hand_path:
            loaded_labels.append("hand")
        else:
            missing_labels.append("hand.task")
        if face_path:
            loaded_labels.append("face")
        else:
            missing_labels.append("face.task")
        if pose_path:
            loaded_labels.append("pose")
        else:
            missing_labels.append("pose.task")
        if object_path:
            loaded_labels.append("phone")
        else:
            missing_labels.append("efficientdet_lite2.tflite")
        if gesture_path:
            loaded_labels.append("gesture_model")
        else:
            missing_labels.append("gesture_recognizer.task")

        if not hand_path:
            self.status_changed.emit(
                "Camera ready. Missing required model: hand.task."
            )
            return None

        try:
            detector = None
            pose = None
            face = None
            recognizer = None

            if object_path:
                detector = ObjectDetector.create_from_options(
                    ObjectDetectorOptions(
                        base_options=python.BaseOptions(model_asset_path=object_path),
                        max_results=5,
                        score_threshold=0.5,
                        running_mode=RunningMode.VIDEO,
                    )
                )

            if pose_path:
                pose = PoseLandmarker.create_from_options(
                    PoseLandmarkerOptions(
                        base_options=python.BaseOptions(model_asset_path=pose_path),
                        running_mode=RunningMode.VIDEO,
                    )
                )

            if face_path:
                face = FaceLandmarker.create_from_options(
                    FaceLandmarkerOptions(
                        base_options=python.BaseOptions(model_asset_path=face_path),
                        running_mode=RunningMode.VIDEO,
                    )
                )

            hands = HandLandmarker.create_from_options(
                HandLandmarkerOptions(
                    base_options=python.BaseOptions(model_asset_path=hand_path),
                    running_mode=RunningMode.VIDEO,
                    num_hands=2,
                )
            )

            if gesture_path:
                recognizer = GestureRecognizer.create_from_options(
                    GestureRecognizerOptions(
                        base_options=python.BaseOptions(model_asset_path=gesture_path),
                        running_mode=RunningMode.VIDEO,
                        num_hands=1,
                    )
                )

            loaded_text = ", ".join(loaded_labels) if loaded_labels else "none"
            missing_text = ", ".join(missing_labels) if missing_labels else "none"
            self.status_changed.emit(
                f"Camera active. Loaded: {loaded_text}. Missing: {missing_text}."
            )
            self.log_message.emit(f"Loaded models: {loaded_text}. Missing: {missing_text}.")
            return detector, pose, face, hands, recognizer
        except Exception as exc:  # pragma: no cover - hardware/runtime dependent
            self.status_changed.emit(f"Camera active, but detector setup failed: {exc}")
            return None

    @staticmethod
    def _compute_distance(p1, p2) -> float:
        dx = p1.x - p2.x
        dy = p1.y - p2.y
        return (dx * dx + dy * dy) ** 0.5

    def _compute_eye_aspect_ratio(self, face_landmarks) -> float:
        right_eye_idx = [362, 385, 387, 263, 373, 380]
        left_eye_idx = [33, 160, 158, 133, 153, 144]
        right_eye = [face_landmarks[i] for i in right_eye_idx]
        left_eye = [face_landmarks[i] for i in left_eye_idx]

        def ear(eye) -> float:
            a = self._compute_distance(eye[1], eye[5])
            b = self._compute_distance(eye[2], eye[4])
            c = self._compute_distance(eye[0], eye[3])
            return (a + b) / max(2.0 * c, 1e-6)

        return (ear(left_eye) + ear(right_eye)) / 2.0

    def _detect_yawn(self, landmarks) -> bool:
        upper_lip = landmarks[13]
        lower_lip = landmarks[14]
        lip_gap = abs(upper_lip.y - lower_lip.y)
        if lip_gap > LIP_OPEN_THRESHOLD:
            self._yawn_counter += 1
        else:
            self._yawn_counter = 0
        return self._yawn_counter > YAWN_FRAMES_REQUIRED

    def _detect_eye_rub(self, face_landmarks, hand_landmarks_list) -> bool:
        eyes = [face_landmarks[idx] for idx in LEFT_EYE_CENTER + RIGHT_EYE_CENTER]
        for hand in hand_landmarks_list:
            for fingertip_idx in FINGERTIP_INDICES:
                finger = hand[fingertip_idx]
                for eye in eyes:
                    dx = abs(finger.x - eye.x)
                    dy = abs(finger.y - eye.y)
                    dz = abs(finger.z - eye.z)
                    if dx < EYE_RUB_THRESHOLD and dy < EYE_RUB_THRESHOLD and dz < EYE_RUB_THRESHOLD:
                        return True
        return False

    def _detect_eye_closure(self, landmarks) -> bool:
        mean_ear = self._compute_eye_aspect_ratio(landmarks)
        if self._frame_idx < 20:
            self._calibration_ear_values.append(mean_ear)
            return False
        if self._calibrated_ear is None and self._calibration_ear_values:
            self._calibrated_ear = sum(self._calibration_ear_values) / len(self._calibration_ear_values)
        threshold = (self._calibrated_ear or mean_ear) * 0.45
        if mean_ear < threshold:
            self._closed_counter += 1
        else:
            self._closed_counter = 0
        return self._closed_counter > 45

    def _detect_slouch(self, pose_result) -> bool:
        if not pose_result or not pose_result.pose_landmarks:
            return False
        lm = pose_result.pose_landmarks[0]
        nose = lm[0]
        l_sh = lm[11]
        r_sh = lm[12]
        shoulder_span_x = abs(l_sh.x - r_sh.x)
        depth_diff = (l_sh.z + r_sh.z) / 2 - nose.z
        depth_diff_norm = depth_diff / (shoulder_span_x + 1e-6)
        y_diff = abs(nose.y - (l_sh.y + r_sh.y) / 2)
        return depth_diff_norm > 1.0 and y_diff < 0.25

    def _detect_phone(self, detector, frame, timestamp_ms: int) -> bool:
        if detector is None:
            return False
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = detector.detect_for_video(mp_image, timestamp_ms=timestamp_ms)
        return any(
            detection.categories and detection.categories[0].category_name.lower() == "cell phone"
            for detection in result.detections
        )

    def _detect_nail_biting(self, hand_result, face_result) -> bool:
        if not hand_result or not face_result:
            return False
        if not hand_result.hand_landmarks or not face_result.face_landmarks:
            return False

        mouth = [face_result.face_landmarks[0][i] for i in MOUTH_INDICES]
        min_x = min(pt.x for pt in mouth)
        max_x = max(pt.x for pt in mouth)
        min_y = min(pt.y for pt in mouth)
        max_y = max(pt.y for pt in mouth)
        min_z = min(pt.z for pt in mouth)
        max_z = max(pt.z for pt in mouth)
        threshold = 0.02

        for hand in hand_result.hand_landmarks:
            for finger_idx in FINGERTIP_INDICES:
                finger = hand[finger_idx]
                if min_x <= finger.x <= max_x and min_y <= finger.y <= max_y and min_z - threshold <= finger.z <= max_z + threshold:
                    return True
        return False

    @staticmethod
    def _finger_extended(hand_landmarks, tip_idx: int, pip_idx: int) -> bool:
        return hand_landmarks[tip_idx].y < hand_landmarks[pip_idx].y

    @staticmethod
    def _thumb_extended(hand_landmarks, handedness: str) -> bool:
        thumb_tip = hand_landmarks[4]
        thumb_ip = hand_landmarks[3]
        if handedness == "Left":
            return thumb_tip.x > thumb_ip.x
        return thumb_tip.x < thumb_ip.x

    @staticmethod
    def _pointing_direction(hand_landmarks) -> tuple[float, float]:
        wrist = hand_landmarks[0]
        index_tip = hand_landmarks[8]
        dx = index_tip.x - wrist.x
        dy = index_tip.y - wrist.y
        angle_deg = math.degrees(math.atan2(dy, dx))
        distance = math.sqrt(dx**2 + dy**2)
        return angle_deg, distance

    def _update_gesture_hold(self, key: str | None) -> None:
        for gesture_key in self._gesture_hold_frames:
            if gesture_key == key:
                self._gesture_hold_frames[gesture_key] += 1
            else:
                self._gesture_hold_frames[gesture_key] = 0

    def _maybe_emit_gesture(self, key: str) -> None:
        if self._gesture_hold_frames[key] < GESTURE_HOLD_THRESHOLD:
            return
        self._gesture_hold_frames[key] = 0
        gesture_map = {
            "open_palm": ("start_timer", "Palm wave", "Open palm detected. Starting the focus timer."),
            "closed_fist": ("pause_timer", "Fist hold", "Closed fist held. Pausing the session."),
            "thumbs_up": ("play_music", "Thumbs up", "Thumbs up detected. Starting music playback."),
            "peace_sign": ("mute_sound", "Peace sign", "Peace sign detected. Toggling sound mute."),
            "call_gesture": ("mute_notifications", "Call gesture", "Call gesture detected. Toggling notification mute."),
        }
        command, title, body = gesture_map[key]
        self._emit_gesture(f"gesture_{key}", command, title, body)

    def _detect_gesture_actions(self, hand_result, gesture_result=None) -> None:
        if not hand_result or not hand_result.hand_landmarks:
            self._update_gesture_hold(None)
            self._set_seen_gesture("None")
            self._last_open_palm_x = None
            return

        detected_key = None
        visible_gesture_name = "None"
        swipe_key = None

        if gesture_result and getattr(gesture_result, "gestures", None):
            try:
                top_gesture = gesture_result.gestures[0][0].category_name
                visible_gesture_name = top_gesture
                gesture_map = {
                    "Open_Palm": "open_palm",
                    "Closed_Fist": "closed_fist",
                    "Thumb_Up": "thumbs_up",
                    "Victory": "peace_sign",
                    "ILoveYou": "call_gesture",
                }
                detected_key = gesture_map.get(top_gesture)
            except Exception:
                detected_key = None

        for index, hand_landmarks in enumerate(hand_result.hand_landmarks):
            handedness = "Right"
            if hand_result.handedness and index < len(hand_result.handedness):
                handedness = hand_result.handedness[index][0].category_name

            thumb = self._thumb_extended(hand_landmarks, handedness)
            index_up = self._finger_extended(hand_landmarks, 8, 6)
            middle_up = self._finger_extended(hand_landmarks, 12, 10)
            ring_up = self._finger_extended(hand_landmarks, 16, 14)
            pinky_up = self._finger_extended(hand_landmarks, 20, 18)
            is_open_palm = thumb and index_up and middle_up and ring_up and pinky_up

            if is_open_palm:
                palm_center_x = sum(hand_landmarks[idx].x for idx in (0, 5, 9, 13, 17)) / 5
                if self._last_open_palm_x is not None:
                    delta_x = palm_center_x - self._last_open_palm_x
                    now = time.time()
                    if abs(delta_x) >= SWIPE_DELTA_THRESHOLD and now - self._last_swipe_at >= SWIPE_COOLDOWN_SECONDS:
                        swipe_key = "next_track" if delta_x > 0 else "previous_track"
                        self._last_swipe_at = now
                self._last_open_palm_x = palm_center_x
            else:
                self._last_open_palm_x = None

            if detected_key in {"closed_fist", "thumbs_up", "peace_sign", "call_gesture"}:
                break

            if swipe_key:
                visible_gesture_name = "Swipe_Right" if swipe_key == "next_track" else "Swipe_Left"
                detected_key = None
                break
            if is_open_palm:
                detected_key = "open_palm"
                visible_gesture_name = "Open_Palm"
            elif not index_up and not middle_up and not ring_up and not pinky_up and not thumb:
                detected_key = "closed_fist"
                visible_gesture_name = "Closed_Fist"
            elif thumb and not index_up and not middle_up and not ring_up and not pinky_up:
                detected_key = "thumbs_up"
                visible_gesture_name = "Thumb_Up"
            elif index_up and middle_up and not ring_up and not pinky_up and not thumb:
                detected_key = "peace_sign"
                visible_gesture_name = "Victory"
            elif thumb and not index_up and not middle_up and not ring_up and pinky_up:
                detected_key = "call_gesture"
                visible_gesture_name = "ILoveYou"

            if detected_key:
                break

        self._set_seen_gesture(visible_gesture_name)
        self._update_gesture_hold(detected_key)
        if detected_key:
            self._maybe_emit_gesture(detected_key)
        if swipe_key == "next_track":
            self._emit_gesture(
                "gesture_swipe_right",
                "next_track",
                "Swipe right",
                "Open palm swipe right detected. Moving to the next track.",
                cooldown=SWIPE_COOLDOWN_SECONDS,
            )
        elif swipe_key == "previous_track":
            self._emit_gesture(
                "gesture_swipe_left",
                "previous_track",
                "Swipe left",
                "Open palm swipe left detected. Moving to the previous track.",
                cooldown=SWIPE_COOLDOWN_SECONDS,
            )

    def _analyze_frame(self, frame, detector_bundle) -> None:
        if not detector_bundle:
            return

        detector, pose, face, hands, recognizer = detector_bundle
        processed_frame = cv2.resize(frame, (PROCESS_WIDTH, PROCESS_HEIGHT))
        rgb = cv2.cvtColor(processed_frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        timestamp_ms = self._frame_idx * 33

        try:
            hand_result = hands.detect_for_video(mp_image, timestamp_ms)
            gesture_result = recognizer.recognize_for_video(mp_image, timestamp_ms) if recognizer else None
            pose_result = pose.detect_for_video(mp_image, timestamp_ms) if pose else None
            face_result = face.detect_for_video(mp_image, timestamp_ms) if face else None
            phone_detected = self._detect_phone(detector, processed_frame, timestamp_ms)
        except Exception as exc:  # pragma: no cover - hardware/runtime dependent
            self.status_changed.emit(f"Detector warning: {exc}")
            self.log_message.emit(f"Detector warning: {exc}")
            return

        self._detect_gesture_actions(hand_result, gesture_result)

        if phone_detected:
            self._emit_once("phone", "Phone detected", "A phone is in frame. Consider putting it away for this session.")

        if self._detect_slouch(pose_result):
            self._emit_once("slouch", "Posture check", "You look slouched. Reset your shoulders and neck.")

        fatigue_hits = 0
        if face_result and face_result.face_landmarks:
            self._presence_counter += 1
            self._absence_counter = 0
            if self._presence_counter >= PRESENCE_FRAME_THRESHOLD:
                self._set_presence_state("User present and engaged")
            face_landmarks = face_result.face_landmarks[0]
            if self._detect_yawn(face_landmarks):
                fatigue_hits += 1
                self._emit_once("yawn", "Energy dip noticed", "Yawning was detected. A short break may help.")

            if self._detect_eye_closure(face_landmarks):
                fatigue_hits += 1
                self._emit_once("eyes", "Eyes closed too long", "You may be getting tired. Step away for a minute.")

            if hand_result and hand_result.hand_landmarks:
                if self._detect_eye_rub(face_landmarks, hand_result.hand_landmarks):
                    self._eye_rub_counter += 1
                else:
                    self._eye_rub_counter = max(0, self._eye_rub_counter - 1)
                if self._eye_rub_counter > RUB_FRAME_REQUIREMENT:
                    fatigue_hits += 1
                    self._emit_once("rub", "Eye rubbing noticed", "Eye rubbing often means fatigue. Rest your eyes briefly.")

                if self._detect_nail_biting(hand_result, face_result):
                    self._nail_biting_counter += 1
                else:
                    self._nail_biting_counter = max(0, self._nail_biting_counter - 1)
                if self._nail_biting_counter > NAIL_BITE_FRAME_REQUIREMENT:
                    self._emit_once("nail_biting", "Nail biting noticed", "Hands stayed near your mouth for a while. Reset and refocus.")
        else:
            self._presence_counter = 0
            self._absence_counter += 1
            if self._absence_counter >= ABSENCE_FRAME_THRESHOLD:
                self._set_presence_state("User absent or disengaged")
                self._emit_once("presence", "Engagement lost", "No steady face was detected for a while. Come back when you are ready.", cooldown=15.0)

        if fatigue_hits >= 2:
            self._emit_once(
                "tiredness",
                "Tiredness detected",
                "Multiple fatigue signals are active together. Consider taking a recovery break.",
                cooldown=12.0,
            )

    def run(self) -> None:  # pragma: no cover - hardware/runtime dependent
        if cv2 is None:
            self.status_changed.emit("Camera unavailable. OpenCV is not installed.")
            return

        self._running = True
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, PROCESS_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, PROCESS_HEIGHT)
        if not cap.isOpened():
            self.status_changed.emit("Camera could not be opened. Check webcam permissions.")
            return

        detector_bundle = self._build_detectors()

        while self._running:
            success, frame = cap.read()
            if not success:
                self.status_changed.emit("Waiting for webcam frames...")
                self.msleep(80)
                continue

            frame = cv2.flip(frame, 1)
            if detector_bundle and self._frame_idx % DETECTION_INTERVAL == 0:
                self._analyze_frame(frame, detector_bundle)

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb.shape
            image = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
            self.frame_ready.emit(image)
            self._frame_idx += 1
            self.msleep(15)

        cap.release()
        self.status_changed.emit("Camera stopped.")
