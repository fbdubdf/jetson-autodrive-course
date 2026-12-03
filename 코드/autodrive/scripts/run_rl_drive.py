#!/usr/bin/env python3
"""RL 정책 주행 전용 실행기 (drive.py --mode rl 의 단축).

학습된 정책(.onnx / TorchScript .pt)을 로드해 '관측 → 행동'을 실시간 추론하고,
그 행동을 L298N 모터로 보낸다. sim-to-real 의 추론 부분을 직접 체험하는 데모.

  # ONNX 정책, 실제 L298N 주행
  python run_rl_drive.py --policy models/policy.onnx --driver l298n_hw
  # IsaacLab RSL-RL 정책(.pt, 관측 5차원), 모터 SIM
  python run_rl_drive.py --policy models/avoid_policy.pt --obs-dim 5 --sim

관측(obs) 구성:
  --obs-source sweep  (기본) 목표 방향을 시간에 따라 회전시켜 정책이 '반응'하는 모습을 보여줌.
                      정책이 실제로 관측에 따라 행동을 바꾼다는 것을 교실에서 확인하기 좋음.
  --obs-source fixed  고정 관측(정면 목표). 정책 출력이 일정.
※ 실전에서는 build_observation() 을 카메라/오도메트리 등 '학습 때와 동일한 규격'으로 채워야 한다.
"""
import argparse, math, sys, time
from pathlib import Path
import numpy as np

R = Path(__file__).resolve().parent.parent
for d in ("motors", "vision", "rl"):
    sys.path.insert(0, str(R / d))
from motor_driver import make_driver, MotorConfig, diff_drive
from rl_policy import Policy, build_observation


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", default=None, help=".onnx 또는 TorchScript .pt (없으면 더미)")
    ap.add_argument("--driver", choices=["l298n_hw", "l298n", "tb6612fng"], default="l298n_hw")
    ap.add_argument("--action-mode", choices=["vw", "wheels"], default="vw")
    ap.add_argument("--obs-dim", type=int, default=4, help="학습 때 관측 차원(policy.onnx=4, avoid_policy.pt=5)")
    ap.add_argument("--obs-source", choices=["sweep", "fixed"], default="sweep")
    ap.add_argument("--squash", choices=["none", "tanh"], default="tanh",
                    help="raw 행동 압축(연속정책은 tanh가 자연스러움)")
    ap.add_argument("--action-scale", type=float, default=0.1,
                    help="squash 전 raw 행동 스케일(정책 출력 크기 보정)")
    ap.add_argument("--sim", action="store_true")
    ap.add_argument("--max-speed", type=float, default=0.4)
    ap.add_argument("--duration", type=float, default=15.0)
    ap.add_argument("--rate", type=float, default=20.0)
    args = ap.parse_args()

    pol = Policy(path=args.policy, action_mode=args.action_mode, obs_dim=args.obs_dim,
                 squash=args.squash, action_scale=args.action_scale)
    print(f"[RL] policy backend={pol.backend} obs_dim={args.obs_dim} "
          f"obs_source={args.obs_source} squash={args.squash} scale={args.action_scale}")
    period = 1.0 / args.rate
    t0 = time.time()
    t_end = t0 + args.duration

    def make_obs(t):
        """obs_dim 차원 관측 생성. sweep 이면 목표방향을 시간에 따라 회전."""
        if args.obs_source == "sweep":
            ang = (t - t0) * 0.8            # rad/s 로 목표 방향 회전
            tx, ty = math.sin(ang), math.cos(ang)
        else:
            tx, ty = 0.0, 1.0
        vec = [tx, ty, 0.0, 0.0]
        if args.obs_dim <= 4:
            return np.array(vec[:args.obs_dim], dtype=np.float32)
        # 5차원 이상: 남는 성분은 0으로 패딩
        return np.array(vec + [0.0] * (args.obs_dim - 4), dtype=np.float32)

    with make_driver(args.driver, cfg=MotorConfig(speed_limit=args.max_speed), sim=args.sim) as drv:
        print(f"[RL DRIVE] driver={args.driver} sim={drv.sim} max_speed={args.max_speed}")
        n = 0
        try:
            while time.time() < t_end:
                t = time.time()
                obs = make_obs(t)
                v, w = pol.to_vw(pol.act(obs))
                l, r = diff_drive(v, w, args.max_speed)
                drv.set_speed(l, r)
                n += 1
                if n % int(args.rate) == 0:
                    o2 = ",".join(f"{x:+.2f}" for x in obs[:min(4, len(obs))])
                    print(f"  obs=[{o2}..] → v={v:+.2f} w={w:+.2f} → L={l:+.2f} R={r:+.2f}")
                time.sleep(period)
        except KeyboardInterrupt:
            print("\n정지")
        finally:
            drv.stop()
        print(f"완료, 스텝 {n}")


if __name__ == "__main__":
    main()
