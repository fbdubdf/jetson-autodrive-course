#!/usr/bin/env bash
# =============================================================================
#  젯슨 자율주행 — 전과정 반복 검증 (환경→모터→카메라→YOLO→알고리즘→RL)
# =============================================================================
#  실제 하드웨어에서 전 과정을 N회 반복 실행하고 PASS/FAIL 를 집계한다.
#  각 회차의 웹캠 캡처/추론 결과는 ~/jetson-검증결과/round_NN/ 에 저장.
#
#  사용: source ~/.venvs/jetson/bin/activate
#        ./99-전과정검증.sh [반복횟수(기본3)]
# =============================================================================
set -uo pipefail
N="${1:-3}"
AD="$HOME/autodrive"
OUT="$HOME/jetson-검증결과"
SUMMARY="$OUT/전과정검증_요약.txt"
mkdir -p "$OUT"
export YOLO_CONFIG_DIR=/tmp/ultralytics

if [ -z "${VIRTUAL_ENV:-}" ]; then
  # venv 자동 활성화 시도
  [ -f "$HOME/.venvs/jetson/bin/activate" ] && source "$HOME/.venvs/jetson/bin/activate"
fi

c_g=$'\e[1;32m'; c_r=$'\e[1;31m'; c_b=$'\e[1;34m'; c_n=$'\e[0m'
PASS=0; FAIL=0
: > "$SUMMARY"
log(){ echo -e "$*" | tee -a "$SUMMARY"; }
run(){ # name, command
  local name="$1"; shift
  if "$@" >/tmp/step.log 2>&1; then
    echo -e "  ${c_g}PASS${c_n} $name"; log "  PASS $name"; PASS=$((PASS+1))
  else
    echo -e "  ${c_r}FAIL${c_n} $name (로그: tail /tmp/step.log)"; log "  FAIL $name"; FAIL=$((FAIL+1))
    tail -3 /tmp/step.log | sed 's/^/      /'
  fi
}

log "=== 젯슨 자율주행 전과정 반복 검증 ($(date '+%F %T')) ==="
log "반복 $N 회, 코드=$AD"

for i in $(seq 1 "$N"); do
  RD="$OUT/round_$(printf '%02d' "$i")"; mkdir -p "$RD"
  echo -e "\n${c_b}──────── Round $i / $N ────────${c_n}"
  log "\n[Round $i]"

  # 1) 자동 테스트 (SIM 로직)
  run "모듈 자동테스트(test_suite)" bash -c "cd '$AD' && python scripts/test_suite.py"

  # 2) 모터 L298N PWM 실측
  run "L298N 하드웨어 PWM 실측" bash -c "cd '$AD' && python - <<'PY'
import sys,time; sys.path.insert(0,'motors')
from l298n_hwpwm import L298N_HW
def duty(c):
    b=f'/sys/class/pwm/pwmchip{c}/pwm0'
    return int(open(f'{b}/duty_cycle').read())/int(open(f'{b}/period').read())
d=L298N_HW(sim=False); d.forward(0.5); time.sleep(0.3)
a,b=duty(2),duty(3); d.stop(); time.sleep(0.2); sa,sb=duty(2),duty(3); d.cleanup()
assert a>0.3 and b>0.3 and sa<0.05 and sb<0.05, f'PWM 이상 fwd={a},{b} stop={sa},{sb}'
print('PWM OK fwd',a,b,'stop',sa,sb)
PY"

  # 3) 웹캠 캡처
  run "웹캠 캡처(video0)" bash -c "cd '$AD' && python - <<'PY'
import cv2,time
cap=cv2.VideoCapture(0)
[cap.read() for _ in range(5)]
r,f=cap.read(); cap.release()
assert r and f is not None, '캡처 실패'
cv2.imwrite('$RD/cam.jpg', f); print('캡처', f.shape)
PY"

  # 4) YOLO GPU 추론
  run "YOLO GPU 추론" bash -c "cd '$AD' && python - <<'PY'
import cv2,time,torch
from ultralytics import YOLO
m=YOLO('yolo11n.pt'); img=cv2.imread('$RD/cam.jpg')
m.predict(img,device=0,verbose=False); torch.cuda.synchronize()
t=time.time(); r=m.predict(img,device=0,verbose=False); torch.cuda.synchronize()
ms=(time.time()-t)*1000
assert ms<300, f'추론 느림 {ms:.0f}ms (venv/cu132 확인)'
r[0].save('$RD/yolo.jpg')
print(f'YOLO GPU {ms:.0f}ms 검출 {len(r[0].boxes)}')
PY"

  # 5) 알고리즘 회피 판단→모터
  run "알고리즘 회피(판단→L298N)" bash -c "cd '$AD' && python - <<'PY'
import sys,numpy as np,time; sys.path.insert(0,'avoid'); sys.path.insert(0,'motors')
from obstacle_avoid import region_obstacle_scores, decide
from motor_driver import make_driver, MotorConfig, diff_drive
img=np.full((480,640,3),200,np.uint8); img[240:,214:428]=(np.random.rand(240,214,3)*255).astype(np.uint8)
s=region_obstacle_scores(img); v,w,dec=decide(s,0.12,0.3)
assert dec.startswith('좌회전') or dec.startswith('우회전'), f'중앙막힘인데 판단={dec}'
with make_driver('l298n_hw',cfg=MotorConfig(speed_limit=0.4)) as d:
    l,r=diff_drive(v,w,0.4); d.set_speed(l,r); time.sleep(0.2); d.stop()
print('알고리즘 판단',dec,'L',round(l,2),'R',round(r,2))
PY"

  # 6) RL 정책 추론→모터
  run "RL 정책(avoid_policy.pt→L298N)" bash -c "cd '$AD' && python - <<'PY'
import sys,numpy as np,time; sys.path.insert(0,'rl'); sys.path.insert(0,'motors')
from rl_policy import Policy
from motor_driver import make_driver, MotorConfig, diff_drive
pol=Policy(path='models/avoid_policy.pt',action_mode='vw',obs_dim=5,squash='tanh',action_scale=0.05)
assert pol.backend=='torchscript','정책 로드 실패'
a1=pol.act(np.array([0,1,0,0,0],np.float32)); a2=pol.act(np.array([1,0,0,0,0],np.float32))
assert not np.allclose(a1,a2), '정책이 관측에 반응 안 함'
with make_driver('l298n_hw',cfg=MotorConfig(speed_limit=0.3)) as d:
    v,w=pol.to_vw(a1); l,r=diff_drive(v,w,0.3); d.set_speed(l,r); time.sleep(0.2); d.stop()
print('RL 반응 OK a1',a1.round(2),'a2',a2.round(2))
PY"
done

log "\n=== 전과정 반복 검증 결과: $PASS PASS / $FAIL FAIL (반복 $N회 × 6항목) ==="
echo -e "\n${c_b}=== 결과: ${c_g}$PASS PASS${c_n} / ${c_r}$FAIL FAIL${c_n} (반복 $N회 × 6항목) ===${c_n}"
echo "요약: $SUMMARY | 회차별 캡처: $OUT/round_NN/"
exit $([ "$FAIL" -eq 0 ] && echo 0 || echo 1)
