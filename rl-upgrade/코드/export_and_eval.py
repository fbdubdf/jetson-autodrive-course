#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
export_and_eval.py — 학습된 PPO 정책을 평가하고 ONNX로 내보낸다(Jetson 배포용).

하는 일:
  1) best(또는 final) 모델 로드 + VecNormalize 통계 로드
  2) 난이도별 성공률(무충돌 주행 비율)·평균보상·평균확신도 평가
  3) 정책을 ONNX로 export — '관측 정규화(mean/var)를 ONNX 그래프에 내장'하여
     Jetson에서는 원시 obs(9) 넣으면 action(2) 나오게(onnxruntime만 있으면 됨).
  4) 평가 요약을 검증/eval_summary.json 에 저장.

사용: python export_and_eval.py
"""
from __future__ import annotations
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
MODELS = os.path.join(ROOT, "모델"); VERIFY = os.path.join(ROOT, "검증")
os.makedirs(VERIFY, exist_ok=True)

import torch, torch.nn as nn
from stable_baselines3 import PPO
from avoid_env import AvoidEnv
from obstacle_obs import confidence_from_obs, OBS_DIM, N_COLS


def load_vecnorm_stats(path):
    import pickle
    with open(path, "rb") as f:
        vn = pickle.load(f)
    return vn.obs_rms.mean.astype(np.float32), vn.obs_rms.var.astype(np.float32), float(vn.clip_obs)


class PolicyWithNorm(nn.Module):
    """obs 정규화 + MLP + 결정적 action(mean) 를 하나의 그래프로."""
    def __init__(self, policy, mean, var, clip):
        super().__init__()
        self.policy = policy
        self.register_buffer("mean", torch.tensor(mean))
        self.register_buffer("std", torch.sqrt(torch.tensor(var) + 1e-8))
        self.clip = clip
    def forward(self, obs):
        x = (obs - self.mean) / self.std
        x = torch.clamp(x, -self.clip, self.clip)
        # SB3 결정적 행동: features→mlp→action_net (mean action)
        feat = self.policy.extract_features(x)
        latent_pi = self.policy.mlp_extractor.forward_actor(feat)
        act = self.policy.action_net(latent_pi)
        # SB3 predict() 는 action space(Box -1~1)로 clip 한다 → 동일하게 clip
        return torch.clamp(act, -1.0, 1.0)


def pick_model():
    for cand in [os.path.join(MODELS, "best", "best_model.zip"),
                 os.path.join(MODELS, "avoid_rl_final.zip"),
                 os.path.join(MODELS, "avoid_rl_last.zip")]:
        if os.path.exists(cand):
            return cand
    raise FileNotFoundError("학습된 모델(.zip)을 찾지 못함")


def evaluate(model, mean, var, clip, difficulties=(0.3, 0.6, 0.9, 1.2), episodes=50):
    std = np.sqrt(var + 1e-8)
    results = {}
    for diff in difficulties:
        env = AvoidEnv(difficulty=diff, seed=12345)
        rets, succ, confs, travels = [], [], [], []
        for ep in range(episodes):
            obs, _ = env.reset(seed=1000 + ep)
            tot = 0.0; collided = False; cs = []
            for _ in range(env.max_steps):
                o = np.clip((obs - mean) / std, -clip, clip).astype(np.float32)
                a, _ = model.predict(o, deterministic=True)
                cs.append(confidence_from_obs(obs))
                obs, r, term, trunc, info = env.step(a)
                tot += r
                if info["collided"]: collided = True
                if term or trunc: break
            rets.append(tot); succ.append(0.0 if collided else 1.0)
            confs.append(float(np.mean(cs))); travels.append(info["traveled"])
        results[str(diff)] = {
            "episodes": episodes,
            "success_rate": round(float(np.mean(succ)), 3),
            "mean_return": round(float(np.mean(rets)), 1),
            "mean_conf": round(float(np.mean(confs)), 3),
            "mean_traveled_m": round(float(np.mean(travels)), 2),
        }
        print(f"  diff={diff}: 성공률={results[str(diff)]['success_rate']} "
              f"보상={results[str(diff)]['mean_return']} 주행={results[str(diff)]['mean_traveled_m']}m")
    return results


def main():
    model_path = pick_model()
    norm_path = os.path.join(MODELS, "vecnormalize.pkl")
    print(f"모델: {model_path}")
    model = PPO.load(model_path, device="cpu")
    mean, var, clip = load_vecnorm_stats(norm_path)

    print("=== 난이도별 평가 ===")
    results = evaluate(model, mean, var, clip)

    print("=== ONNX export (정규화 내장) ===")
    wrapper = PolicyWithNorm(model.policy, mean, var, clip).eval()
    dummy = torch.zeros(1, OBS_DIM)
    onnx_path = os.path.join(MODELS, "avoid_rl.onnx")
    torch.onnx.export(wrapper, dummy, onnx_path,
                      input_names=["obs"], output_names=["action"],
                      dynamic_axes={"obs": {0: "batch"}, "action": {0: "batch"}},
                      opset_version=17)
    print(f"  저장: {onnx_path}")

    # ONNX 검증(onnxruntime로 실제 실행 + SB3와 일치 확인)
    try:
        import onnxruntime as ort
        sess = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
        test_obs = np.random.randn(1, OBS_DIM).astype(np.float32)
        onnx_a = sess.run(None, {"obs": test_obs})[0].reshape(-1)
        o = np.clip((test_obs.reshape(-1) - mean) / np.sqrt(var + 1e-8), -clip, clip).astype(np.float32)
        sb3_a, _ = model.predict(o, deterministic=True)
        diff = float(np.abs(onnx_a[:2] - np.asarray(sb3_a).reshape(-1)[:2]).max())
        print(f"  ONNX vs SB3 action 최대오차={diff:.5f} ({'일치' if diff<1e-3 else '주의'})")
        onnx_ok = diff < 1e-3
    except Exception as e:
        print(f"  onnx 검증 스킵: {e}"); onnx_ok = None

    summary = {"model": os.path.basename(model_path), "eval": results,
               "onnx": "avoid_rl.onnx", "onnx_match": onnx_ok,
               "obs_dim": OBS_DIM, "note": "obs 정규화가 onnx에 내장됨 → 원시 obs(9) 입력"}
    with open(os.path.join(VERIFY, "eval_summary.json"), "w") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"=== 요약 저장: {os.path.join(VERIFY, 'eval_summary.json')} ===")


if __name__ == "__main__":
    main()
