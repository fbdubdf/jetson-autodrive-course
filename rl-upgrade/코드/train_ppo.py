#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
train_ppo.py — 장애물 회피 정책 PPO 학습 (대규모·장시간·커리큘럼·무오류 지향).

전략:
  - 병렬 환경(SubprocVecEnv)으로 CPU 20코어 활용.
  - VecNormalize 로 obs/reward 정규화(안정적 학습).
  - 난이도 커리큘럼: 쉬움→어려움 단계적으로(stage), 각 단계는 이전 모델에서 이어서 학습.
  - 체크포인트/최고모델 저장, CSV 로그, 예외 안전(중단돼도 지금까지 best 보존).
  - 결과: 모델/avoid_rl_best.zip, VecNormalize 통계, 로그/progress.csv.

사용:
  python train_ppo.py --timesteps 6000000 --n-envs 16
"""
from __future__ import annotations
import os, sys, time, argparse, csv, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
MODELS = os.path.join(ROOT, "모델")
LOGS = os.path.join(ROOT, "로그")
os.makedirs(MODELS, exist_ok=True); os.makedirs(LOGS, exist_ok=True)

import torch
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import SubprocVecEnv, VecNormalize
from stable_baselines3.common.callbacks import BaseCallback, EvalCallback, CheckpointCallback
from stable_baselines3.common.monitor import Monitor
from avoid_env import AvoidEnv


def build_vec(n_envs, difficulty, seed=0, norm_path=None, training=True):
    def mk(rank):
        def _f():
            return Monitor(AvoidEnv(difficulty=difficulty, seed=seed + rank))
        return _f
    venv = SubprocVecEnv([mk(i) for i in range(n_envs)])
    if norm_path and os.path.exists(norm_path):
        venv = VecNormalize.load(norm_path, venv)
        venv.training = training
        if not training:
            venv.norm_reward = False
    else:
        venv = VecNormalize(venv, norm_obs=True, norm_reward=True, clip_obs=10.0, gamma=0.99)
        venv.training = training
    return venv


class RewardLogger(BaseCallback):
    """에피소드 보상/성공률을 CSV로 남긴다(학습곡선용)."""
    def __init__(self, csv_path, stage):
        super().__init__()
        self.csv_path = csv_path; self.stage = stage; self.rows = []
        self.ep_rewards = []; self.ep_collisions = []
    def _on_step(self):
        for info in self.locals.get("infos", []):
            ep = info.get("episode")
            if ep is not None:
                self.ep_rewards.append(ep["r"])
                self.ep_collisions.append(1.0 if info.get("collided") else 0.0)
        return True
    def _on_rollout_end(self):
        if self.ep_rewards:
            n = min(len(self.ep_rewards), 100)
            mean_r = float(np.mean(self.ep_rewards[-n:]))
            succ = 1.0 - float(np.mean(self.ep_collisions[-n:]))
            row = {"stage": self.stage, "timesteps": int(self.num_timesteps),
                   "ep_rew_mean": round(mean_r, 2), "no_collision_rate": round(succ, 3)}
            self.rows.append(row)
            write_header = not os.path.exists(self.csv_path)
            with open(self.csv_path, "a", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(row.keys()))
                if write_header: w.writeheader()
                w.writerow(row)
            if self.verbose:
                print(f"  [stage {self.stage}] t={row['timesteps']} "
                      f"rew={row['ep_rew_mean']} no_coll={row['no_collision_rate']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timesteps", type=int, default=6_000_000, help="총 학습 스텝(전 단계 합)")
    ap.add_argument("--n-envs", type=int, default=16)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    torch.set_num_threads(max(1, os.cpu_count() // 2))
    csv_path = os.path.join(LOGS, "progress.csv")
    norm_path = os.path.join(MODELS, "vecnormalize.pkl")
    best_dir = os.path.join(MODELS, "best")
    os.makedirs(best_dir, exist_ok=True)

    # 커리큘럼 단계: 난이도 점증. 각 단계 timestep 배분.
    stages = [(0.3, 0.15), (0.6, 0.20), (0.9, 0.30), (1.2, 0.35)]
    total = args.timesteps

    policy_kwargs = dict(net_arch=dict(pi=[256, 256], vf=[256, 256]),
                         activation_fn=torch.nn.Tanh)
    model = None
    t0 = time.time()
    print(f"=== PPO 학습 시작: total={total:,} steps, n_envs={args.n_envs}, "
          f"cpu={os.cpu_count()} ===", flush=True)

    for si, (diff, frac) in enumerate(stages):
        stage_steps = int(total * frac)
        print(f"\n--- STAGE {si}: difficulty={diff}, steps={stage_steps:,} ---", flush=True)
        venv = build_vec(args.n_envs, diff, seed=args.seed + si * 100,
                         norm_path=norm_path if model is not None else None, training=True)
        if model is None:
            model = PPO(
                "MlpPolicy", venv, device="cpu", seed=args.seed,
                n_steps=2048, batch_size=4096, n_epochs=10,
                gamma=0.99, gae_lambda=0.95, clip_range=0.2,
                ent_coef=0.01, learning_rate=3e-4, vf_coef=0.5, max_grad_norm=0.5,
                policy_kwargs=policy_kwargs, verbose=0,
            )
        else:
            model.set_env(venv)

        # 평가 환경(현재 난이도) — best 모델 저장
        eval_venv = build_vec(4, diff, seed=9999 + si, norm_path=None, training=False)
        # 평가용은 학습 통계 공유를 위해 같은 VecNormalize 래핑을 복사
        eval_cb = EvalCallback(eval_venv, best_model_save_path=best_dir,
                               log_path=LOGS, eval_freq=max(5000 // args.n_envs, 1) * 5,
                               n_eval_episodes=20, deterministic=True, verbose=0)
        ckpt_cb = CheckpointCallback(save_freq=max(50000 // args.n_envs, 1),
                                     save_path=os.path.join(MODELS, "ckpt"),
                                     name_prefix=f"ppo_s{si}")
        rew_cb = RewardLogger(csv_path, stage=si); rew_cb.verbose = 1

        try:
            model.learn(total_timesteps=stage_steps, callback=[rew_cb, eval_cb, ckpt_cb],
                        progress_bar=False, reset_num_timesteps=False)
        except Exception as e:
            import traceback; traceback.print_exc()
            print(f"[STAGE {si}] 예외 발생 — 지금까지 모델/통계 저장 후 계속", flush=True)
        finally:
            # 매 단계 끝에 현재 모델 + 정규화 통계 저장(중단 안전)
            model.save(os.path.join(MODELS, "avoid_rl_last"))
            try:
                venv.save(norm_path)
            except Exception:
                pass
            venv.close(); eval_venv.close()
        print(f"  STAGE {si} 완료, 경과 {time.time()-t0:.0f}s", flush=True)

    # 최종 저장
    model.save(os.path.join(MODELS, "avoid_rl_final"))
    print(f"\n=== 학습 완료, 총 {time.time()-t0:.0f}s. 모델: {MODELS} ===", flush=True)
    # 메타 저장
    meta = {"obs_dim": 9, "act_dim": 2, "stages": stages, "timesteps": total,
            "n_envs": args.n_envs, "policy": "MlpPolicy [256,256]",
            "finished": time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(os.path.join(MODELS, "train_meta.json"), "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
