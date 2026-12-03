#!/usr/bin/env python3
"""
단순 장애물 회피 주행 — 학습 불필요, 즉시 동작하는 가장 단순한 버전.

원리 (고전 컴퓨터비전, 매우 가벼움 ~수 ms):
  카메라 하단 ROI를 좌/중/우 3구역으로 나눔 → 각 구역의 '장애물 양'을 측정 →
  장애물이 적은(= 비어있는) 쪽으로 조향. 중앙이 막히면 더 빈 쪽으로 회전,
  양쪽 다 막히면 정지(또는 제자리 회전).

장애물 측정 방식 (--method):
  edge  : 에지(윤곽) 밀도 — 복잡한/물체 많은 구역일수록 에지↑  (기본, 범용)
  dark  : 어두운 픽셀 비율 — 어두운 장애물/벽 가정
  bright: 밝은 픽셀 비율 — 밝은 바닥 위 어두운 길 가정의 반대

LLM도 RL도 필요 없음. 반응속도가 빨라 단순 회피엔 이걸로 충분한 경우가 많다.

사용:
  python3 obstacle_avoid.py --sim                         # 모터 SIM(안전)
  python3 obstacle_avoid.py --sim --save-video out.mp4    # 판단 과정 영상 저장
  python3 obstacle_avoid.py --real --driver l298n_hw --max-speed 0.3   # 실주행
  python3 obstacle_avoid.py --image test.jpg              # 사진 1장으로 판단 확인
"""
from __future__ import annotations
import argparse, sys, time
from pathlib import Path

import numpy as np

try:
    import cv2
    _CV = True
except Exception:
    _CV = False


def region_obstacle_scores(frame, method="edge", roi_ratio=0.5):
    """하단 ROI를 좌/중/우로 나눠 각 구역 장애물 점수(0~1, 높을수록 막힘) 반환."""
    h, w = frame.shape[:2]
    y0 = int(h * (1 - roi_ratio))
    roi = frame[y0:, :]
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    if method == "edge":
        m = cv2.Canny(gray, 50, 150)
        metric = m.astype(np.float32) / 255.0
    elif method == "dark":
        metric = (gray < 70).astype(np.float32)
    else:  # bright
        metric = (gray > 185).astype(np.float32)
    rw = metric.shape[1]
    thirds = [metric[:, :rw // 3], metric[:, rw // 3:2 * rw // 3], metric[:, 2 * rw // 3:]]
    return [float(t.mean()) for t in thirds]  # [left, center, right]


def decide(scores, block_th=0.12, base_speed=0.4):
    """장애물 점수 → (v, w, 결정텍스트). w>0 좌회전."""
    left, center, right = scores
    # 중앙이 비었으면 전진 (양쪽 균형으로 미세 조향)
    if center < block_th:
        w = (right - left) * 0.8          # 막힌 쪽 반대로 살짝 틀기
        v = base_speed * (1 - center / block_th * 0.3)
        return float(np.clip(v, 0, base_speed)), float(np.clip(w, -1, 1)), "전진"
    # 중앙이 막힘 → 더 빈 쪽으로 회전
    if min(left, right) > block_th * 1.5:
        return 0.0, 0.0, "정지(양쪽막힘)"   # 사방 막힘 → 정지
    if left < right:
        return base_speed * 0.3, 0.9, "좌회전"
    else:
        return base_speed * 0.3, -0.9, "우회전"


def overlay(frame, scores, v, w, decision, block_th):
    if not _CV:
        return frame
    h, w_ = frame.shape[:2]
    labels = ["L", "C", "R"]
    for i, s in enumerate(scores):
        x = int(w_ * (i + 0.5) / 3)
        col = (0, 0, 255) if s >= block_th else (0, 200, 0)
        cv2.putText(frame, f"{labels[i]}:{s:.2f}", (x - 40, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, col, 2)
    _ascii = {"전진": "FORWARD", "좌회전": "TURN LEFT", "우회전": "TURN RIGHT",
              "정지(양쪽막힘)": "STOP (blocked)"}
    dec_txt = _ascii.get(decision, decision)
    cv2.putText(frame, f"{dec_txt} v={v:+.2f} w={w:+.2f}", (10, h - 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    cx = int(w_ / 2 - w * w_ / 3)
    cv2.arrowedLine(frame, (w_ // 2, h - 20), (cx, h - 70), (0, 128, 255), 4)
    return frame


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true", help="실제 모터 구동(기본 SIM)")
    ap.add_argument("--sim", action="store_true", help="모터 SIM(기본값, 명시용)")
    ap.add_argument("--driver", choices=["l298n_hw", "l298n", "tb6612fng"], default="l298n_hw")
    ap.add_argument("--camera", default="0")
    ap.add_argument("--image", default=None, help="사진 1장으로 판단만 확인")
    ap.add_argument("--method", choices=["edge", "dark", "bright"], default="edge")
    ap.add_argument("--block-th", type=float, default=0.12)
    ap.add_argument("--max-speed", type=float, default=0.3)
    ap.add_argument("--duration", type=float, default=20.0)
    ap.add_argument("--rate", type=float, default=15.0)
    ap.add_argument("--save-video", default=None)
    args = ap.parse_args()

    if not _CV:
        print("opencv 필요"); sys.exit(1)

    # 단일 이미지 모드 (하드웨어 불필요)
    if args.image:
        frame = cv2.imread(args.image)
        if frame is None:
            print("이미지 로드 실패"); sys.exit(1)
        scores = region_obstacle_scores(frame, args.method)
        v, w, dec = decide(scores, args.block_th, args.max_speed)
        print(f"장애물점수 L/C/R = {scores[0]:.3f}/{scores[1]:.3f}/{scores[2]:.3f}")
        print(f"판단: {dec}  v={v:+.2f} w={w:+.2f}")
        out = overlay(frame.copy(), scores, v, w, dec, args.block_th)
        cv2.imwrite("obstacle_avoid_result.jpg", out)
        print("결과 이미지: obstacle_avoid_result.jpg")
        return

    # 주행 모드
    R = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(R / "motors"))
    sys.path.insert(0, str(R / "vision"))
    from motor_driver import make_driver, MotorConfig, diff_drive
    from cv_drive import Camera

    src = int(args.camera) if args.camera.isdigit() else args.camera
    cam = Camera(src)
    writer = None
    if args.save_video:
        ok, f = cam.read()
        if ok:
            h, w_ = f.shape[:2]
            writer = cv2.VideoWriter(args.save_video, cv2.VideoWriter_fourcc(*"mp4v"),
                                     args.rate, (w_, h))
    cfg = MotorConfig(speed_limit=args.max_speed)
    period = 1.0 / args.rate
    t_end = time.time() + args.duration

    with make_driver(args.driver, cfg=cfg, sim=not args.real) as drv:
        print(f"[회피주행] driver={args.driver} sim={drv.sim} method={args.method} "
              f"max_speed={args.max_speed}")
        try:
            while time.time() < t_end:
                ok, frame = cam.read()
                if not ok:
                    drv.stop(); time.sleep(period); continue
                scores = region_obstacle_scores(frame, args.method)
                v, w, dec = decide(scores, args.block_th, args.max_speed)
                l, r = diff_drive(v, w, args.max_speed)
                drv.set_speed(l, r)
                print(f"  L/C/R={scores[0]:.2f}/{scores[1]:.2f}/{scores[2]:.2f} → {dec} "
                      f"L={l:+.2f} R={r:+.2f}")
                if writer:
                    writer.write(overlay(frame.copy(), scores, v, w, dec, args.block_th))
                time.sleep(period)
        except KeyboardInterrupt:
            print("\n정지")
        finally:
            drv.stop(); cam.release()
            if writer:
                writer.release(); print(f"영상 저장: {args.save_video}")


if __name__ == "__main__":
    main()
