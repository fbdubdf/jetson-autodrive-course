#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
obstacle_obs.py — 장애물 회피 자율주행용 '카메라 기반 관측(obs)' 공유 모듈.

핵심(sim-to-real): 실제 로봇과 학습 시뮬레이터가 **완전히 동일한 obs 벡터**를 쓰도록
여기 한 곳에서 obs 규격을 정의한다. 그래야 시뮬에서 배운 정책이 실로봇에서도 동작한다.

관측 벡터 (OBS_DIM = 9), 모두 0~1 또는 -1~1 로 정규화:
  occ[0..4]    : 전방 하단 ROI를 좌→우 5열로 나눈 '장애물 점유도' (0=비었음, 1=꽉 막힘)
  clear_dir    : 가장 빈 방향 (-1=맨왼쪽 … 0=정면 … +1=맨오른쪽)
  front_clear  : 중앙(정면)이 얼마나 비었나 (0=막힘, 1=완전히 열림)  → '빨리 갈 수 있나'
  min_margin   : 가장 가까운 장애물의 임박도 (0=멀어서 안전, 1=코앞)
  prev_steer   : 직전 조향값 (-1~1), 급조향 방지/시간적 일관성

행동(action, 2차원, 둘 다 -1~1):
  steer  : 조향 (-1=좌, +1=우)
  go     : 전진 의지 (-1~1, 양수일수록 전진). 음수면 감속/정지 경향.

이 모듈은 numpy만 쓰며(실로봇의 YOLO/edge 결과를 occ로 변환), opencv는 선택적.
"""
from __future__ import annotations
import numpy as np

OBS_DIM = 9
ACT_DIM = 2
N_COLS = 5                       # 전방을 좌→우 5구역으로
_COL_CENTERS = np.linspace(-1.0, 1.0, N_COLS)   # 각 열의 방향값(-1..+1)


def make_obs(occ, prev_steer: float = 0.0) -> np.ndarray:
    """점유도 배열(occ, 길이 N_COLS, 0~1) → 표준 obs 벡터(OBS_DIM).
    실로봇/시뮬이 공통으로 이 함수를 거쳐 obs를 만든다."""
    occ = np.clip(np.asarray(occ, dtype=np.float32).reshape(-1), 0.0, 1.0)
    assert occ.shape[0] == N_COLS, f"occ 길이는 {N_COLS} 이어야 함"

    clearness = 1.0 - occ                      # 각 열이 얼마나 비었나
    # 가장 빈 방향 (여러 열이 비면 가중평균으로 부드럽게)
    w = clearness ** 2
    if w.sum() < 1e-6:
        clear_dir = 0.0
    else:
        clear_dir = float(np.dot(w, _COL_CENTERS) / w.sum())
    # 정면(가운데 열) 열림도 — 중앙 열 + 좌우 인접 약간
    c = N_COLS // 2
    front_clear = float(clearness[c] * 0.6 + clearness[c-1] * 0.2 + clearness[c+1] * 0.2)
    # 가장 임박한 장애물
    min_margin = float(occ.max())

    obs = np.concatenate([
        occ,                                    # 5
        [np.clip(clear_dir, -1, 1)],            # 1
        [np.clip(front_clear, 0, 1)],           # 1
        [np.clip(min_margin, 0, 1)],            # 1
        [np.clip(prev_steer, -1, 1)],           # 1
    ]).astype(np.float32)
    return obs


def confidence_from_obs(obs: np.ndarray) -> float:
    """상황 '확신도'(0~1): 정면이 열려있고(빨리 갈 수 있고) + 전체적으로 덜 막혀있고
    + 가장 빈 방향이 뚜렷할수록 높다. 확신↑ → 더 빠른 PWM 을 줄 근거.
    주의: 이 값은 '정책 신뢰도'가 아니라 '상황이 명확/안전한 정도'다(설명 가능)."""
    occ = obs[:N_COLS]
    front_clear = float(obs[N_COLS + 1])
    min_margin = float(obs[N_COLS + 2])
    clearness = 1.0 - occ
    # 방향 뚜렷함: 가장 빈 열과 평균의 차이(한 쪽이 확 열렸는가)
    direction_sharpness = float(np.clip(clearness.max() - clearness.mean(), 0, 1))
    safety = 1.0 - min_margin
    conf = 0.5 * front_clear + 0.3 * safety + 0.2 * direction_sharpness
    return float(np.clip(conf, 0.0, 1.0))


# ─────────────────────────────────────────────────────────────────────────
# 실로봇: 카메라 프레임 → 점유도(occ) → obs
# ─────────────────────────────────────────────────────────────────────────
def occupancy_from_frame(frame, method: str = "edge", roi_ratio: float = 0.55,
                         yolo_boxes=None, cols: int = N_COLS) -> np.ndarray:
    """웹캠 프레임의 하단 ROI를 cols 열로 나눠 각 열 장애물 점유도(0~1) 반환.
    method: 'edge'(에지밀도, 범용) / 'dark' / 'bright'.
    yolo_boxes: [(x1,y1,x2,y2), ...] (선택) — YOLO로 검출한 장애물 박스를 추가 반영.
    """
    import cv2
    h, w = frame.shape[:2]
    y0 = int(h * (1 - roi_ratio))
    roi = frame[y0:, :]
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    if method == "edge":
        metric = cv2.Canny(gray, 50, 150).astype(np.float32) / 255.0
    elif method == "dark":
        metric = (gray < 70).astype(np.float32)
    else:  # bright
        metric = (gray > 185).astype(np.float32)
    rw = metric.shape[1]
    occ = np.zeros(cols, dtype=np.float32)
    edges = np.linspace(0, rw, cols + 1).astype(int)
    for i in range(cols):
        seg = metric[:, edges[i]:edges[i+1]]
        # 가까운(아래쪽) 픽셀에 가중치 — 가까운 장애물이 더 위험
        hh = seg.shape[0]
        wrow = np.linspace(0.5, 1.5, hh).reshape(-1, 1)
        occ[i] = float((seg * wrow).sum() / (wrow.sum() * seg.shape[1] + 1e-6))
    # 정규화(에지 밀도는 보통 작으므로 스케일업 + 클립)
    occ = np.clip(occ * 3.0, 0, 1)

    # YOLO 박스가 있으면 해당 열 점유도 강하게 올림(사람/의자 등 '확실한 장애물')
    if yolo_boxes:
        for (x1, y1, x2, y2) in yolo_boxes:
            cx = (x1 + x2) / 2.0
            # 박스 하단이 ROI 안(가까움)일수록, 클수록 위험
            box_bottom = y2
            if box_bottom < y0:        # ROI 위쪽(멀리) → 약하게
                strength = 0.3
            else:
                strength = 0.9
            size = ((x2 - x1) * (y2 - y1)) / (w * h + 1e-6)
            strength = min(1.0, strength + size * 2.0)
            col = int(np.clip(cx / w * cols, 0, cols - 1))
            occ[col] = max(occ[col], strength)
            # 인접 열에도 번짐
            for d in (-1, 1):
                nc = col + d
                if 0 <= nc < cols:
                    occ[nc] = max(occ[nc], strength * 0.5)
    return np.clip(occ, 0, 1)


def obs_from_frame(frame, prev_steer=0.0, method="edge", roi_ratio=0.55,
                   yolo_boxes=None) -> np.ndarray:
    """실로봇 편의 함수: 프레임 → 표준 obs."""
    occ = occupancy_from_frame(frame, method=method, roi_ratio=roi_ratio, yolo_boxes=yolo_boxes)
    return make_obs(occ, prev_steer)


if __name__ == "__main__":
    # 자가 점검: 몇 가지 점유도 패턴에서 obs/confidence가 상식적인지
    cases = {
        "완전개방":    [0, 0, 0, 0, 0],
        "정면막힘":    [0, 0, 1, 0, 0],
        "좌측막힘":    [1, 1, 0, 0, 0],
        "우측막힘":    [0, 0, 0, 1, 1],
        "사방막힘":    [1, 1, 1, 1, 1],
        "오른쪽만열림": [1, 1, 1, 0.3, 0],
    }
    print(f"OBS_DIM={OBS_DIM} ACT_DIM={ACT_DIM} N_COLS={N_COLS}")
    for name, occ in cases.items():
        o = make_obs(occ, prev_steer=0.0)
        print(f"  {name:8s} occ={occ} clear_dir={o[5]:+.2f} front={o[6]:.2f} "
              f"margin={o[7]:.2f} conf={confidence_from_obs(o):.2f}")
