#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
avoid_env.py — 카메라 기반 장애물 회피 2륜 로봇 Gym 환경 (학습용 2D 시뮬).

sim-to-real 핵심: 관측(obs)은 obstacle_obs.make_obs() 로 만든다. 즉 **실로봇 웹캠에서
뽑는 obs와 완전히 같은 9차원 벡터**. 시뮬에서는 '레이캐스트'로 전방을 5열 스캔해
점유도(occ)를 만들고, 실로봇에서는 웹캠 edge/YOLO로 occ를 만든다 → 같은 정책 사용.

로봇/환경:
  - 평면 아레나(크기 ARENA)에 원형 장애물 다수(난이도=개수/크기).
  - 로봇은 차동구동 2륜. action=[steer(-1~1), go(-1~1)] → (전진속도 v, 회전 w).
  - 전방 FOV 안을 5개 방향 섹터로 레이캐스트 → 각 섹터 최근접 장애물거리 → 점유도.

보상(빠르고+안전하게 회피):
  + 전진 보상: 실제 앞으로 간 거리 (너무 느리면 거의 0)
  + 청정방향 정렬: 가장 빈 방향으로 조향하면 +
  + 생존/진행 보너스
  + 확신 높을 때(front_clear·safety) 빠르면 추가 보너스  ← '확실하면 빠르게'
  - 충돌: 큰 음수 + 에피소드 종료
  - 급조향/후진/제자리: 작은 음수
  - 장애물 근접(여유마진 작음): 음수(미리 피하도록)
"""
from __future__ import annotations
import numpy as np
import gymnasium as gym
from gymnasium import spaces
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from obstacle_obs import make_obs, confidence_from_obs, N_COLS, OBS_DIM, ACT_DIM, _COL_CENTERS

ARENA = 10.0            # 아레나 한 변(m)
ROBOT_R = 0.18          # 로봇 반경(m)
FOV = np.deg2rad(100)   # 전방 시야각
SENSE_RANGE = 3.0       # 센싱 최대 거리(m) — 이 거리 밖은 '비었음'
V_MAX = 0.6             # 최대 전진속도(m/step 비례)
W_MAX = np.deg2rad(45)  # 최대 회전(rad/step)
DT = 1.0


class AvoidEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, difficulty: float = 1.0, max_steps: int = 400, seed=None):
        super().__init__()
        self.difficulty = float(difficulty)
        self.max_steps = max_steps
        self.observation_space = spaces.Box(-1.0, 1.0, (OBS_DIM,), np.float32)
        self.action_space = spaces.Box(-1.0, 1.0, (ACT_DIM,), np.float32)
        self._rng = np.random.default_rng(seed)
        self.prev_steer = 0.0

    # ── 장애물 배치 ──
    def _spawn(self):
        n = int(3 + self.difficulty * 7)        # 난이도↑ → 장애물 수↑ (3~10+)
        self.obs_c = []
        self.obs_r = []
        for _ in range(n):
            for _try in range(20):
                c = self._rng.uniform(1.5, ARENA - 1.5, size=2)
                r = self._rng.uniform(0.3, 0.3 + 0.5 * self.difficulty)
                if np.linalg.norm(c - self.pos) > 1.8 + r:   # 시작점 근처 제외
                    self.obs_c.append(c); self.obs_r.append(r); break
        self.obs_c = np.array(self.obs_c).reshape(-1, 2)
        self.obs_r = np.array(self.obs_r).reshape(-1)

    def reset(self, *, seed=None, options=None):
        if seed is not None:
            self._rng = np.random.default_rng(seed)
        # 시작: 아래쪽 가장자리에서 위를 향함
        self.pos = np.array([self._rng.uniform(2, ARENA - 2), 1.0])
        self.heading = np.deg2rad(self._rng.uniform(70, 110))   # 대략 위쪽
        self.prev_steer = 0.0
        self.steps = 0
        self.traveled = 0.0
        self._spawn()
        return self._obs(), {}

    # ── 전방 5섹터 레이캐스트 → 점유도 ──
    def _raycast_occ(self):
        occ = np.zeros(N_COLS, dtype=np.float32)
        sector_edges = np.linspace(-FOV/2, FOV/2, N_COLS + 1)
        for i in range(N_COLS):
            a0, a1 = sector_edges[i], sector_edges[i+1]
            # 섹터 중앙 여러 각으로 레이 쏘기
            min_d = SENSE_RANGE
            for frac in (0.2, 0.5, 0.8):
                ang = self.heading + (a0 + (a1 - a0) * frac)
                d = self._ray_dist(ang)
                min_d = min(min_d, d)
            # 거리 → 점유도(가까울수록 1)
            occ[i] = float(np.clip(1.0 - min_d / SENSE_RANGE, 0, 1))
        return occ

    def _ray_dist(self, ang):
        dvec = np.array([np.cos(ang), np.sin(ang)])
        best = SENSE_RANGE
        # 벽
        for bound, comp, sign in [(0, 0, -1), (ARENA, 0, 1), (0, 1, -1), (ARENA, 1, 1)]:
            denom = dvec[comp]
            if abs(denom) > 1e-6:
                tt = (bound - self.pos[comp]) / denom
                if tt > 0:
                    best = min(best, tt)
        # 장애물(원): 레이-원 교차
        for c, r in zip(self.obs_c, self.obs_r):
            oc = c - self.pos
            tca = np.dot(oc, dvec)
            if tca < 0:
                continue
            d2 = np.dot(oc, oc) - tca * tca
            rr = (r + ROBOT_R) ** 2
            if d2 > rr:
                continue
            thc = np.sqrt(rr - d2)
            t = tca - thc
            if t > 0:
                best = min(best, t)
        return best

    def _obs(self):
        self._occ = self._raycast_occ()
        return make_obs(self._occ, self.prev_steer)

    def step(self, action):
        action = np.clip(np.asarray(action, np.float32), -1, 1)
        steer, go = float(action[0]), float(action[1])
        # go: -1~1 → 전진속도 (음수는 거의 정지)
        v = V_MAX * max(0.0, (go + 1) / 2.0)      # 0..V_MAX
        w = W_MAX * steer
        self.heading += w * DT
        dx = v * np.cos(self.heading) * DT
        dy = v * np.sin(self.heading) * DT
        new = self.pos + np.array([dx, dy])

        # 충돌 판정
        collided = False
        if new[0] < ROBOT_R or new[0] > ARENA - ROBOT_R or new[1] < ROBOT_R or new[1] > ARENA - ROBOT_R:
            collided = True
        else:
            for c, r in zip(self.obs_c, self.obs_r):
                if np.linalg.norm(new - c) < (r + ROBOT_R):
                    collided = True; break

        if not collided:
            self.pos = new
            self.traveled += v * DT

        obs = self._obs()
        conf = confidence_from_obs(obs)
        front_clear = float(obs[N_COLS + 1])
        min_margin = float(obs[N_COLS + 2])
        clear_dir = float(obs[N_COLS])

        # ── 보상 설계 ──
        r = 0.0
        r += 1.5 * v                              # 전진(빠를수록↑)
        r += 0.3                                  # 생존/진행 보너스
        # 청정방향 정렬: steer가 clear_dir 쪽을 향하면 +
        r += 0.6 * (1.0 - abs(steer - clear_dir))
        # 확신 높을 때 빠르면 추가 보너스('확실하면 빠르게')
        r += 1.0 * conf * (v / V_MAX)
        # 근접 패널티(미리 피하라)
        r -= 0.8 * max(0.0, min_margin - 0.5)
        # 급조향/후진 억제
        r -= 0.15 * abs(steer - self.prev_steer)
        r -= 0.2 * max(0.0, -go)                  # go<0(감속의지 과함) 약벌점
        if collided:
            r -= 10.0

        self.prev_steer = steer
        self.steps += 1
        terminated = collided
        truncated = self.steps >= self.max_steps
        info = {"conf": conf, "v": v, "front_clear": front_clear,
                "collided": collided, "traveled": self.traveled}
        return obs, float(r), terminated, truncated, info


def make_env(difficulty=1.0, max_steps=400, seed=None):
    def _f():
        return AvoidEnv(difficulty=difficulty, max_steps=max_steps, seed=seed)
    return _f


if __name__ == "__main__":
    # 환경 상식 점검: 랜덤 vs '청정방향으로 조향' 정책 비교
    env = AvoidEnv(difficulty=1.0, seed=0)
    for name, pol in [("random", None), ("greedy-clear", "clear")]:
        obs, _ = env.reset(seed=1)
        tot = 0.0; coll = 0; steps = 0
        for _ in range(400):
            if pol == "clear":
                clear_dir = obs[N_COLS]; front = obs[N_COLS+1]
                a = np.array([np.clip(clear_dir, -1, 1), 1.0 if front > 0.3 else -0.2], np.float32)
            else:
                a = env.action_space.sample()
            obs, rr, term, trunc, info = env.step(a)
            tot += rr; steps += 1
            if info["collided"]: coll += 1
            if term or trunc:
                break
        print(f"{name:14s} return={tot:7.1f} steps={steps} traveled={info['traveled']:.1f} collided={info['collided']}")
    print("OBS_DIM", OBS_DIM, "ACT_DIM", ACT_DIM)
