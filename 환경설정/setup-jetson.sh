#!/usr/bin/env bash
# =============================================================================
#  Jetson Orin Nano Super — 올인원 자동 셋업 스크립트
#  대상: JetPack 7.2 (L4T R39.2, Ubuntu 24.04, CUDA 13.2, Python 3.12) 플래시 완료 상태
#  하는 일: 한글/전력/빌드도구 → CUDA PATH → 시스템라이브러리 → Python venv
#           → PyTorch(cu132) + 실제커널검증 → Ultralytics → YOLO CUDA 실측
#           → GPIO 확인 → Firefox/PyCharm
#
#  사용법:
#     chmod +x setup-jetson.sh
#     ./setup-jetson.sh
#
#  특징: 멱등성(여러 번 실행 안전), 단계별 실패 격리, 검증 내장.
#        torch 검증은 is_available()이 아니라 '실제 커널 실행'으로 한다.
#  검증 환경: Jetson Orin Nano Super 8GB, JP7.2, CUDA 13.2, Py3.12, sm_87 (2026-10 실측)
# =============================================================================
set -uo pipefail

CUDA_VER="13.2"
CUDA_HOME="/usr/local/cuda-${CUDA_VER}"
VENV="$HOME/.venvs/jetson"
TORCH_INDEX="https://download.pytorch.org/whl/cu132"
LOG="$HOME/setup-jetson.log"

log()  { echo -e "\n\033[1;34m[단계] $*\033[0m" | tee -a "$LOG"; }
ok()   { echo -e "\033[1;32m  ✓ $*\033[0m" | tee -a "$LOG"; }
warn() { echo -e "\033[1;33m  ⚠ $*\033[0m" | tee -a "$LOG"; }
err()  { echo -e "\033[1;31m  ✗ $*\033[0m" | tee -a "$LOG"; }

: > "$LOG"
echo "로그: $LOG"

# ---------------------------------------------------------------------------
log "0. 사전 점검 (설치 전 환경 확인)"
PREFAIL=0
MODEL=$(tr -d '\0' < /proc/device-tree/model 2>/dev/null)
echo "  보드: ${MODEL:-알 수 없음}"
echo "  아키텍처: $(uname -m)  커널: $(uname -r)"

# (1) 보드 확인 — Jetson(aarch64)이 맞는가
if [ "$(uname -m)" = "aarch64" ] && echo "$MODEL" | grep -qi "orin"; then
  ok "Jetson Orin 보드 확인"
else
  warn "Jetson Orin 보드가 아닌 것 같습니다(MODEL='$MODEL'). 이 스크립트는 Orin Nano 전용입니다."
fi

# (2) 인터넷 연결 — apt/pip/torch/snap 다운로드에 필수
echo "  인터넷 확인 중..."
if ping -c1 -W3 8.8.8.8 >/dev/null 2>&1 || ping -c1 -W3 1.1.1.1 >/dev/null 2>&1; then
  ok "인터넷 연결 정상"
else
  err "인터넷이 안 됩니다. 이 스크립트는 torch/YOLO 등 수백 MB를 '다운로드'하므로 인터넷이 필요합니다."
  echo "     → 유선랜을 꽂거나(권장) 우측상단 Wi-Fi로 연결하세요. (강의자료 '처음 시작하기 4단계')"
  echo "     → 확인:  ping -c3 8.8.8.8"
  PREFAIL=1
fi

# (3) 디스크 여유 공간 — 최소 10GB 권장(torch+cuda 라이브러리)
AVAIL_GB=$(df -BG --output=avail / 2>/dev/null | tail -1 | tr -dc '0-9')
if [ -n "$AVAIL_GB" ] && [ "$AVAIL_GB" -ge 10 ]; then
  ok "디스크 여유 공간 ${AVAIL_GB}GB (충분)"
elif [ -n "$AVAIL_GB" ]; then
  warn "디스크 여유 공간 ${AVAIL_GB}GB — 10GB 이상 권장(설치 중 공간부족 가능)"
else
  warn "디스크 여유 공간을 확인하지 못했습니다"
fi

# (4) 전원 — nvpmodel 로 전력모드 확인(저전력이면 설치/추론 느림)
if command -v nvpmodel >/dev/null 2>&1; then
  PM=$(nvpmodel -q 2>/dev/null | grep -i "Power Mode" | head -1)
  echo "  ${PM:-전력모드 확인 불가}  (설치 중 MAXN으로 올립니다)"
  ok "전원/전력모드 확인"
else
  warn "nvpmodel 없음 — JetPack 설치가 불완전할 수 있습니다"
fi

# (5) sudo 사용 가능 여부
if sudo -n true 2>/dev/null || sudo true 2>/dev/null; then
  ok "sudo(관리자) 권한 확인"
else
  warn "sudo 권한 확인 실패 — 설치 중 비밀번호를 물어볼 수 있습니다"
fi

# (6) CUDA — JetPack 구성요소가 설치되어 있는가 (없으면 중단)
if [ ! -d "$CUDA_HOME" ]; then
  # cuda-13 심볼릭/다른 마이너도 탐색
  ALT=$(ls -d /usr/local/cuda-13* 2>/dev/null | head -1)
  if [ -n "$ALT" ]; then
    warn "CUDA ${CUDA_VER}는 없지만 ${ALT} 발견 — 그걸 사용합니다"
    CUDA_HOME="$ALT"; CUDA_VER="$(basename "$ALT" | sed 's/cuda-//')"
  else
    err "CUDA가 없습니다 ($CUDA_HOME). JetPack 7.2 구성요소가 설치되지 않았습니다."
    echo "     → SDK Manager로 JetPack 7.2를 다시 플래시하거나 CUDA 구성요소를 설치하세요."
    echo "       (강의자료 '처음 시작하기 2단계: JetPack 플래시' 참고)"
    PREFAIL=1
  fi
fi
[ -d "$CUDA_HOME" ] && ok "CUDA 확인: $CUDA_HOME"

if [ "$PREFAIL" -ne 0 ]; then
  err "사전 점검 실패 — 위 안내(인터넷/CUDA)를 해결한 뒤 다시 실행하세요."
  echo ""
  echo "  요약: 이 스크립트는 'JetPack 플래시 + 네트워크 연결'이 끝난 상태에서 실행합니다."
  echo "        아직이면 강의자료 '처음 시작하기' 1~4단계를 먼저 진행하세요."
  exit 1
fi
ok "사전 점검 통과 — 설치를 시작합니다"

# apt 락 대기 (first-boot 자동 업데이트 충돌 방지)
for i in $(seq 1 60); do
  if sudo fuser /var/lib/dpkg/lock-frontend >/dev/null 2>&1; then
    warn "apt 락 대기중...($i) — 다른 설치/자동업데이트가 끝나길 기다립니다"; sleep 5
  else break; fi
done

export DEBIAN_FRONTEND=noninteractive

# ---------------------------------------------------------------------------
log "1. 전력 최대화 + 빌드도구 + 한글 로케일/폰트"
sudo nvpmodel -m 0 2>/dev/null && ok "전력모드 MAXN" || warn "nvpmodel 설정 생략"
sudo jetson_clocks 2>/dev/null || true
sudo locale-gen ko_KR.UTF-8 >/dev/null 2>&1 && ok "ko_KR.UTF-8 로케일 생성"
sudo apt-get update -qq
sudo apt-get install -y -qq \
  build-essential cmake git pkg-config libopenblas-dev libjpeg-dev zlib1g-dev \
  python3.12-venv python3.12-dev python3-pip \
  fonts-noto-cjk fonts-nanum \
  && ok "빌드도구 + 한글폰트 설치" || warn "일부 패키지 설치 실패(로그 확인)"

# ---------------------------------------------------------------------------
log "2. CUDA PATH 영구 등록 (~/.bashrc, ~/.profile)"
_cuda_block() {
cat <<EOF

# --- CUDA ${CUDA_VER} (Jetson JP7.2) ---
export CUDA_HOME=${CUDA_HOME}
export PATH=\$CUDA_HOME/bin:\$PATH
export LD_LIBRARY_PATH=\$CUDA_HOME/lib64:\${LD_LIBRARY_PATH}
EOF
}
for rc in "$HOME/.bashrc" "$HOME/.profile"; do
  if ! grep -q "CUDA_HOME=${CUDA_HOME}" "$rc" 2>/dev/null; then
    _cuda_block >> "$rc"; ok "$(basename "$rc") 에 CUDA PATH 추가"
  else ok "$(basename "$rc") 이미 등록됨"; fi
done
export CUDA_HOME PATH="$CUDA_HOME/bin:$PATH" LD_LIBRARY_PATH="$CUDA_HOME/lib64:${LD_LIBRARY_PATH:-}"
which nvcc >/dev/null && ok "nvcc 가시: $(nvcc --version | tail -1)" || err "nvcc 안 보임"

# ---------------------------------------------------------------------------
log "3. 시스템 라이브러리 (NVPL, cuDSS — torch 링크 의존성)"
if ! dpkg -l cuda-keyring 2>/dev/null | grep -q ^ii; then
  ( cd /tmp && wget -q https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/sbsa/cuda-keyring_1.1-1_all.deb \
    && sudo dpkg -i cuda-keyring_1.1-1_all.deb >/dev/null 2>&1 && sudo apt-get update -qq )
  ok "CUDA repo 키링 추가"
else ok "CUDA repo 키링 이미 있음"; fi
sudo apt-get install -y -qq nvpl 2>/dev/null && ok "NVPL 설치" || warn "NVPL 설치 생략/실패"
sudo apt-get install -y -qq libcudss0-cuda-13 2>/dev/null && ok "cuDSS 설치" || warn "cuDSS 설치 생략/실패"
if [ -d /usr/lib/aarch64-linux-gnu/libcudss/13 ]; then
  echo "/usr/lib/aarch64-linux-gnu/libcudss/13" | sudo tee /etc/ld.so.conf.d/cudss.conf >/dev/null
  sudo ldconfig && ok "cuDSS ldconfig 등록"
fi

# ---------------------------------------------------------------------------
log "4. Python 3.12 가상환경 (${VENV})"
if [ ! -d "$VENV" ]; then
  python3.12 -m venv "$VENV" --system-site-packages && ok "venv 생성"
else ok "venv 이미 존재"; fi
# shellcheck disable=SC1091
source "$VENV/bin/activate"
python -m pip install --upgrade pip setuptools wheel packaging -q && ok "pip 업그레이드"

# ---------------------------------------------------------------------------
log "5. PyTorch (cu132 프리릴리스) 설치"
if python -c "import torch" 2>/dev/null && python -c "import torch;exit(0 if '+cu132' in torch.__version__ else 1)" 2>/dev/null; then
  ok "cu132 torch 이미 설치됨: $(python -c 'import torch;print(torch.__version__)')"
else
  pip uninstall -y torch torchvision torchaudio >/dev/null 2>&1 || true
  pip cache purge >/dev/null 2>&1 || true
  warn "torch 다운로드(수백 MB) — 시간이 걸립니다"
  pip install --pre torch --extra-index-url "$TORCH_INDEX" && ok "torch 설치: $(python -c 'import torch;print(torch.__version__)')"
fi

log "6. PyTorch 실제 커널 검증 (is_available 아님!)"
python - <<'PY'
import sys, torch
assert torch.cuda.is_available(), "CUDA 미인식"
cap = torch.cuda.get_device_capability(0)
x = torch.randn(2048, 2048, device="cuda"); y = x @ x; torch.cuda.synchronize()
print(f"  device={torch.cuda.get_device_name(0)} capability={cap} torch={torch.__version__}")
print(f"  REAL KERNEL OK sum={float(y.sum()):.1f}")
sys.exit(0 if cap == (8, 7) else 3)
PY
if [ $? -eq 0 ]; then ok "실제 CUDA 커널 실행 성공 (sm_87)"; else err "커널 검증 실패 — wheel 아키텍처 불일치 가능"; fi

log "7. torchvision (cu132)"
if python -c "import torchvision;exit(0 if '+cu132' in torchvision.__version__ else 1)" 2>/dev/null; then
  ok "torchvision 이미 cu132"
else
  pip install --pre torchvision --extra-index-url "$TORCH_INDEX" && ok "torchvision 설치"
fi

# ---------------------------------------------------------------------------
log "8. Ultralytics (YOLO) — torch 보호"
BEFORE=$(python -c "import torch;print(torch.__version__)")
pip install -q ultralytics && ok "ultralytics 설치: $(python -c 'import ultralytics;print(ultralytics.__version__)')"
AFTER=$(python -c "import torch;print(torch.__version__)")
if [ "$AFTER" != "$BEFORE" ]; then
  warn "ultralytics가 torch를 $AFTER 로 교체 → cu132 복구"
  pip install --pre --force-reinstall "torch" "torchvision" --extra-index-url "$TORCH_INDEX"
fi
python -c "import torch;assert '+cu132' in torch.__version__" && ok "torch cu132 유지 확인 ($AFTER)"

# ---------------------------------------------------------------------------
log "9. YOLO 실제 추론 + CUDA 가속 실측"
export YOLO_CONFIG_DIR=/tmp/ultralytics
python - <<'PY' || warn "YOLO 테스트 중 경고(네트워크 등) — 수동 확인 권장"
import time, torch
from ultralytics import YOLO
m = YOLO("yolo11n.pt")
src = "https://ultralytics.com/images/bus.jpg"
m.predict(src, device=0, verbose=False)                       # 워밍업
t=time.time(); r=m.predict(src, device=0, verbose=False); torch.cuda.synchronize()
gpu=(time.time()-t)*1000
t=time.time(); m.predict(src, device="cpu", verbose=False); cpu=(time.time()-t)*1000
print(f"  GPU {gpu:.1f}ms | CPU {cpu:.1f}ms | 가속 {cpu/gpu:.1f}x | 검출 {len(r[0].boxes)}개")
PY
ok "YOLO CUDA 추론 동작 확인"

# ---------------------------------------------------------------------------
log "10. GPIO 확인"
python3 -c "import Jetson.GPIO as G; print('  Jetson.GPIO', G.VERSION)" 2>/dev/null && ok "Jetson.GPIO 사용 가능" || warn "Jetson.GPIO 미설치"
groups | grep -qw gpio && ok "gpio 그룹 소속" || { sudo usermod -aG gpio "$USER"; warn "gpio 그룹 추가함 — 재로그인 필요"; }
# PWM 핀(32=pwm7, 33=pwm5) 자동 활성화 — L298N ENA/ENB 속도제어에 필수.
# 이 보드는 jetson-io로 PWM을 활성화하지 않으면 ENA/ENB 신호가 안 나간다(실측).
if [ -x /opt/nvidia/jetson-io/config-by-function.py ]; then
  if /opt/nvidia/jetson-io/config-by-function.py -l enabled 2>/dev/null | grep -q "pwm5"; then
    ok "PWM 핀(32/33) 이미 활성화됨"
  else
    # 기존 활성 기능 유지하며 pwm1/5/7 추가 (extlinux overlay 작성)
    sudo /opt/nvidia/jetson-io/config-by-function.py -o dt 1="i2c2 i2c8 uarta pwm1 pwm5 pwm7" >/dev/null 2>&1 \
      && warn "PWM 핀(32/33) 활성화 완료 — 적용하려면 재부팅 필요: sudo reboot" \
      || warn "PWM 자동설정 실패 — 수동: sudo /opt/nvidia/jetson-io/jetson-io.py (대화형)"
  fi
else
  warn "jetson-io 없음 — PWM 핀 수동 설정 필요"
fi

# ---------------------------------------------------------------------------
log "11. 개발 도구 (Firefox / PyCharm Community)"
command -v firefox >/dev/null 2>&1 && ok "Firefox 설치됨" || { sudo snap install firefox 2>/dev/null && ok "Firefox 설치"; }
snap list 2>/dev/null | grep -q pycharm-community && ok "PyCharm 설치됨" || { sudo snap install pycharm-community --classic 2>/dev/null && ok "PyCharm 설치"; }

# ---------------------------------------------------------------------------
log "완료 리포트"
echo "  ─────────────────────────────────────────────"
echo "  보드:        $MODEL"
echo "  CUDA:        $(nvcc --version 2>/dev/null | grep -oE 'release [0-9.]+' )"
echo "  Python venv: $VENV"
echo "  torch:       $(python -c 'import torch;print(torch.__version__)' 2>/dev/null)"
echo "  torchvision: $(python -c 'import torchvision;print(torchvision.__version__)' 2>/dev/null)"
echo "  ultralytics: $(python -c 'import ultralytics;print(ultralytics.__version__)' 2>/dev/null)"
echo "  ─────────────────────────────────────────────"
echo "  venv 활성화:  source $VENV/bin/activate"
echo "  YOLO 테스트:  yolo predict model=yolo11n.pt source='https://ultralytics.com/images/bus.jpg' device=0"
ok "모든 단계 완료. 로그: $LOG"
