#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
avoid_policy_rl.py — 업그레이드 장애물회피 정책 추론 + '확신도 기반 가변 PWM'.

핵심 아이디어(사용자 요구):
  "확실한 게 더 쎄면 PWM을 더 줘서 빠르게 이동"
  → 상황이 명확/안전할수록(confidence↑) 전진 속도(PWM)를 더 준다.
     애매하거나 장애물이 코앞이면 느리게/정지.

파이프라인(실로봇):
  웹캠 프레임 → obstacle_obs.obs_from_frame() → (학습된 정책) → action[steer, go]
            → 확신도 confidence_from_obs() 로 속도 스케일 → (좌/우 PWM)

정책 백엔드:
  - ONNX(onnxruntime): 가장 가볍고 Jetson 친화적 (권장 배포 형식)
  - SB3 .zip (학습 직후 로컬 검증용; sb3 설치 필요)
  - 없으면 'greedy-clear'(obs의 clear_dir로 조향) 폴백 → 항상 동작 보장

출력 좌/우 바퀴 속도는 motor_driver/l298n_hw 의 set_speed(-1~1)에 바로 넣는다.
"""
from __future__ import annotations
import os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from obstacle_obs import make_obs, confidence_from_obs, obs_from_frame, N_COLS, OBS_DIM


class AvoidPolicyRL:
    def __init__(self, onnx_path=None, sb3_zip=None, vecnorm_path=None,
                 v_min=0.18, v_max=0.6, conf_gamma=1.3, w_gain=1.0):
        """
        v_min/v_max : 확신도에 따라 전진속도(바퀴 기본속도)를 v_min~v_max 로 매핑.
        conf_gamma  : 확신도 곡선 지수(>1이면 '확실할 때만' 빨라짐 — 안전).
        w_gain      : 조향(회전) 강도.
        """
        self.v_min = v_min; self.v_max = v_max
        self.conf_gamma = conf_gamma; self.w_gain = w_gain
        self.backend = "greedy"
        self._sess = None; self._model = None; self._vn = None

        if onnx_path and os.path.exists(onnx_path):
            try:
                import onnxruntime as ort
                self._sess = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
                self._in = self._sess.get_inputs()[0].name
                self.backend = "onnx"
            except Exception as e:
                print(f"[policy] onnx 로드 실패({e}) → 폴백")
        elif sb3_zip and os.path.exists(sb3_zip):
            try:
                from stable_baselines3 import PPO
                self._model = PPO.load(sb3_zip, device="cpu")
                self.backend = "sb3"
                if vecnorm_path and os.path.exists(vecnorm_path):
                    from stable_baselines3.common.vec_env import VecNormalize
                    self._vn = VecNormalize.load(vecnorm_path, venv=None) if False else None
                    # obs 정규화 통계만 사용
                    import pickle
                    with open(vecnorm_path, "rb") as f:
                        vn = pickle.load(f)
                    self._obs_rms = vn.obs_rms
                    self._clip_obs = vn.clip_obs
            except Exception as e:
                print(f"[policy] sb3 로드 실패({e}) → 폴백")

    def _norm_obs(self, obs):
        if getattr(self, "_obs_rms", None) is not None:
            o = (obs - self._obs_rms.mean) / np.sqrt(self._obs_rms.var + 1e-8)
            return np.clip(o, -self._clip_obs, self._clip_obs).astype(np.float32)
        return obs.astype(np.float32)

    def act(self, obs: np.ndarray):
        """obs(9) → raw action[steer, go] (-1~1)."""
        obs = np.asarray(obs, np.float32).reshape(-1)
        if self.backend == "onnx":
            a = self._sess.run(None, {self._in: self._norm_obs(obs).reshape(1, -1)})[0].reshape(-1)
            return np.clip(a[:2], -1, 1)
        if self.backend == "sb3":
            a, _ = self._model.predict(self._norm_obs(obs), deterministic=True)
            return np.clip(np.asarray(a).reshape(-1)[:2], -1, 1)
        # greedy 폴백: 가장 빈 방향으로 조향, 정면 열리면 전진
        clear_dir = float(obs[N_COLS]); front = float(obs[N_COLS + 1])
        return np.array([np.clip(clear_dir, -1, 1), 1.0 if front > 0.3 else -0.5], np.float32)

    def wheels_from_action(self, obs, action):
        """action[steer,go] + 확신도 → (좌,우 바퀴 속도, 디버그정보).
        '확실할수록 빠르게': 전진 기본속도 = v_min + (v_max-v_min)*conf^gamma.
        단, go(전진의지)가 낮거나 장애물 임박 시 추가 감속."""
        steer, go = float(action[0]), float(action[1])
        conf = confidence_from_obs(obs)
        min_margin = float(obs[N_COLS + 2])          # 1=코앞
        go01 = max(0.0, (go + 1) / 2.0)              # 0..1

        base = self.v_min + (self.v_max - self.v_min) * (conf ** self.conf_gamma)
        base *= go01                                  # 정책의 전진의지 반영
        base *= (1.0 - 0.7 * max(0.0, min_margin - 0.4))  # 임박하면 감속
        base = float(np.clip(base, 0.0, self.v_max))

        turn = self.w_gain * steer * 0.6              # 회전 성분(바퀴 차등)
        left = np.clip(base - turn, -self.v_max, self.v_max)
        right = np.clip(base + turn, -self.v_max, self.v_max)
        info = {"conf": round(conf, 3), "base_v": round(base, 3),
                "steer": round(steer, 3), "go": round(go, 3),
                "min_margin": round(min_margin, 3)}
        return float(left), float(right), info

    def step_from_frame(self, frame, prev_steer=0.0, yolo_boxes=None):
        """실로봇 1스텝: 프레임 → (좌,우 바퀴속도, obs, info)."""
        obs = obs_from_frame(frame, prev_steer=prev_steer, yolo_boxes=yolo_boxes)
        a = self.act(obs)
        l, r, info = self.wheels_from_action(obs, a)
        return l, r, obs, a, info


if __name__ == "__main__":
    # 확신도→속도 매핑 상식 점검 (정책 없이 greedy 폴백으로)
    pol = AvoidPolicyRL()
    print("backend:", pol.backend)
    cases = {"완전개방": [0,0,0,0,0], "정면막힘": [0,0,1,0,0],
             "우측열림": [1,1,1,0.2,0], "코앞장애물": [0.9,0.9,0.95,0.9,0.9]}
    for name, occ in cases.items():
        obs = make_obs(occ, 0.0)
        a = pol.act(obs)
        l, r, info = pol.wheels_from_action(obs, a)
        print(f"  {name:8s} conf={info['conf']:.2f} base_v={info['base_v']:.2f} "
              f"→ L={l:+.2f} R={r:+.2f}  (확신 높을수록 base_v↑)")
