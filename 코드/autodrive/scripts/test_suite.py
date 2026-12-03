#!/usr/bin/env python3
"""자율주행 모듈 자동 테스트 (하드웨어/카메라 없이 전부 SIM으로 검증).
실행:  python scripts/test_suite.py   (또는 pytest 설치 시: pytest)
"""
import sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
for d in ("motors", "vision", "rl"):
    sys.path.insert(0, str(R / d))

import numpy as np
from motor_driver import make_driver, MotorConfig, diff_drive, _clamp
from rl_policy import Policy, build_observation

PASS = 0; FAIL = 0
def check(name, cond):
    global PASS, FAIL
    if cond: PASS += 1; print(f"PASS {name}")
    else: FAIL += 1; print(f"FAIL {name}")

# ── 모터: 속도 clamp / deadband / 비상정지 ──────────────────────────────
drv = make_driver("l298n_hw", cfg=MotorConfig(speed_limit=0.5, deadband=0.03,
                                              invert_left=False, invert_right=False), sim=True)
drv.set_speed(2.0, -2.0)
check("속도 상한 clamp(0.5)", drv._last == (0.5, -0.5))
drv.set_speed(0.01, 0.01)
check("deadband 적용(0.01→0)", drv._last == (0.0, 0.0))
drv.emergency_stop(); drv.set_speed(0.9, 0.9)
check("비상정지 후 명령 무시", drv._last == (0.0, 0.0))
drv.reset_estop(); drv.set_speed(0.3, 0.3)
check("estop 해제 후 재동작", drv._last == (0.3, 0.3))
drv.cleanup()

# ── diff_drive 운동학 ───────────────────────────────────────────────────
check("직진 v=0.5,w=0 → (0.5,0.5)", diff_drive(0.5, 0.0) == (0.5, 0.5))
l, r = diff_drive(0.0, 1.0)
check("제자리 회전 w=1 → 좌우 반대", l < 0 < r)
l, r = diff_drive(1.0, 1.0)
check("정규화로 |속도|<=1 유지", abs(l) <= 1.0 and abs(r) <= 1.0)
check("_clamp 범위", _clamp(5) == 1.0 and _clamp(-5) == -1.0)

# ── 드라이버 2종 공통 인터페이스 ────────────────────────────────────────
for kind in ("l298n_hw", "l298n", "tb6612fng"):
    d = make_driver(kind, sim=True)
    d.forward(0.4); d.turn_left(0.3); d.stop()
    check(f"{kind} 공통 인터페이스 동작", d._last == (0.0, 0.0))
    d.cleanup()

# ── RL 정책 (더미) ──────────────────────────────────────────────────────
pol = Policy(path=None, action_mode="vw", obs_dim=4)
obs = build_observation(target_dir=(0.2, 0.9))
a = pol.act(obs)
check("더미 정책 행동 shape(2,)", a.shape == (2,))
check("행동 범위 [-1,1]", bool(np.all(a >= -1) and np.all(a <= 1)))
v, w = pol.to_vw(a)
check("to_vw 반환 2값", isinstance(v, float) and isinstance(w, float))
polw = Policy(path=None, action_mode="wheels")
vw = polw.to_vw(np.array([0.5, 0.5]))
check("wheels 모드 좌우동일→회전0", abs(vw[1]) < 1e-6)

# ── 없는 정책 파일 → 더미 폴백 ──────────────────────────────────────────
p2 = Policy(path="/nonexistent/policy.onnx")
check("없는 파일 → 더미 폴백", p2.backend == "dummy")

print(f"\n{'='*40}\n결과: {PASS} PASS / {FAIL} FAIL")
sys.exit(1 if FAIL else 0)
