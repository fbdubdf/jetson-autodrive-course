"""
컴퓨터 비전 주행 — 웹캠 입력으로 조향을 결정한다.

두 가지 주행 모드:
  1) LineFollower   : 고전 CV(이진화+무게중심)로 바닥 선을 따라간다. 가볍고 빠름.
  2) ObjectFollower : YOLO로 특정 클래스(기본 'person')를 탐지해 추종한다. CUDA 가속.

출력은 (v, w): 전진속도, 회전속도 (-1~1). motor_driver.diff_drive 로 바퀴 속도로 변환.

안전: 아무 것도 못 보면 정지(v=0). 영상 창 없이도 동작(headless), show=True면 저장.
"""
from __future__ import annotations
import time
import numpy as np

try:
    import cv2
    _CV = True
except Exception:
    _CV = False


# ── 1) 라인 트레이싱 (고전 CV, YOLO 불필요) ─────────────────────────────
class LineFollower:
    """
    바닥의 어두운(또는 밝은) 선을 따라간다.
    화면 하단 ROI에서 선의 무게중심 x를 구해, 중앙에서 벗어난 만큼 회전.
    """
    def __init__(self, dark_line: bool = True, roi_ratio: float = 0.4,
                 base_speed: float = 0.4, kp: float = 1.2, thresh: int = 90):
        self.dark_line = dark_line
        self.roi_ratio = roi_ratio      # 화면 하단 몇 %를 볼지
        self.base_speed = base_speed
        self.kp = kp                    # 조향 비례게인
        self.thresh = thresh

    def step(self, frame) -> tuple[float, float, dict]:
        h, w = frame.shape[:2]
        y0 = int(h * (1 - self.roi_ratio))
        roi = frame[y0:, :]
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        if self.dark_line:
            _, mask = cv2.threshold(gray, self.thresh, 255, cv2.THRESH_BINARY_INV)
        else:
            _, mask = cv2.threshold(gray, 255 - self.thresh, 255, cv2.THRESH_BINARY)
        M = cv2.moments(mask)
        info = {"found": False, "cx": None}
        if M["m00"] > 1e3:  # 선이 충분히 보임
            cx = M["m10"] / M["m00"]
            info.update(found=True, cx=cx)
            err = (cx - w / 2) / (w / 2)      # -1(좌) ~ +1(우)
            w_turn = -self.kp * err           # 오른쪽에 있으면 우회전
            v = self.base_speed * (1 - 0.5 * abs(err))  # 급커브면 감속
            return float(np.clip(v, 0, 1)), float(np.clip(w_turn, -1, 1)), info
        # 선 못 찾음 → 정지(안전)
        return 0.0, 0.0, info


# ── 2) 객체 추종 (YOLO, CUDA) ───────────────────────────────────────────
class ObjectFollower:
    """
    특정 클래스를 탐지해 화면 중앙+적정 크기로 유지하도록 추종.
    target_class: COCO 클래스명 (기본 'person'). 'sports ball' 등으로 바꿔 공 추종 가능.
    """
    def __init__(self, model_path: str = "yolo11n.pt", target_class: str = "person",
                 device: int | str = 0, base_speed: float = 0.4,
                 kp_turn: float = 1.5, kp_dist: float = 1.2,
                 target_area: float = 0.12, conf: float = 0.4):
        from ultralytics import YOLO
        self.model = YOLO(model_path)
        self.names = self.model.names
        self.target = target_class
        self.device = device
        self.base_speed = base_speed
        self.kp_turn = kp_turn
        self.kp_dist = kp_dist
        self.target_area = target_area   # 박스가 화면의 이 비율이면 '적정 거리'
        self.conf = conf
        # target_class 인덱스
        self.target_id = next((i for i, n in self.names.items() if n == target_class), None)

    def step(self, frame) -> tuple[float, float, dict]:
        h, w = frame.shape[:2]
        res = self.model.predict(frame, device=self.device, conf=self.conf, verbose=False)[0]
        info = {"found": False}
        best = None
        for b in res.boxes:
            if self.target_id is not None and int(b.cls) != self.target_id:
                continue
            x1, y1, x2, y2 = b.xyxy[0].tolist()
            area = ((x2 - x1) * (y2 - y1)) / (w * h)
            if best is None or area > best[0]:
                best = (area, (x1 + x2) / 2, (y1 + y2) / 2)
        if best is None:
            return 0.0, 0.0, info      # 대상 없음 → 정지
        area, cx, cy = best
        err_x = (cx - w / 2) / (w / 2)             # 좌우 오차
        w_turn = -self.kp_turn * err_x
        # 거리 제어: 박스가 작으면(멀면) 전진, 크면(가까우면) 후진/정지
        dist_err = self.target_area - area
        v = self.kp_dist * dist_err
        info.update(found=True, area=round(area, 3), cx=round(cx, 1))
        return float(np.clip(v, -0.6, self.base_speed)), float(np.clip(w_turn, -1, 1)), info


# ── 카메라 래퍼 (SIM: 영상파일/정지프레임으로 대체 가능) ────────────────
class Camera:
    def __init__(self, source=0, width=1280, height=720):
        self.source = source
        self.cap = None
        if _CV:
            self.cap = cv2.VideoCapture(source, cv2.CAP_V4L2 if isinstance(source, int) else cv2.CAP_ANY)
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

    def read(self):
        if self.cap is None:
            return False, None
        for _ in range(5):
            ok, f = self.cap.read()
            if ok:
                return True, f
            time.sleep(0.05)
        return False, None

    def release(self):
        if self.cap:
            self.cap.release()


def draw_overlay(frame, v, w, info):
    """디버그용 오버레이 그리기 (저장/표시용)."""
    if not _CV:
        return frame
    h, wd = frame.shape[:2]
    cv2.putText(frame, f"v={v:+.2f} w={w:+.2f} {info}", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
    # 조향 방향 화살표
    cx = int(wd / 2 - w * wd / 3)
    cv2.arrowedLine(frame, (wd // 2, h - 20), (cx, h - 70), (0, 128, 255), 4)
    return frame
