#!/usr/bin/env bash
# =============================================================================
#  젯슨 자율주행 강의 — 올인원 설치/검증 스크립트  (학생용 1-클릭)
# =============================================================================
#  대상: NVIDIA Jetson Orin Nano Super, JetPack 7.x (L4T R39, Ubuntu 24.04,
#        CUDA 13.x, Python 3.12) 플래시 완료 상태.
#
#  이 스크립트 하나로:
#    1) 시스템 설정  : 한글 로케일/폰트, 전력 MAXN, 빌드도구
#    2) 개발 환경   : CUDA PATH, Python venv, PyTorch(cu132/sm_87), ultralytics
#    3) YOLO       : 설치 + GPU 추론 실측
#    4) 모터(L298N) : GPIO 확인, ENA/ENB 하드웨어 PWM 핀 활성화
#    5) 개발 도구   : Firefox, PyCharm Community
#    6) 바탕화면 실행 아이콘
#  까지 전부 자동 준비한다. 멱등성(여러 번 실행 안전).
#
#  사용법:
#     chmod +x 00-전체설치.sh
#     ./00-전체설치.sh                 # 전체 설치
#     ./00-전체설치.sh --verify-only   # 설치는 건너뛰고 하드웨어 검증만
#
#  주의: ENA/ENB PWM 핀 활성화(jetson-io)는 '재부팅'이 필요하다.
#        스크립트가 끝에서 안내한다. 재부팅 후 다시 한 번 실행하면 전부 녹색이 된다.
# =============================================================================
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG_ROOT="$(cd "$HERE/.." && pwd)"
AUTODRIVE_SRC="$PKG_ROOT/코드/autodrive"
AUTODRIVE_DST="$HOME/autodrive"           # 실행 편의를 위해 홈에 배치
VENV="$HOME/.venvs/jetson"
LOG="$HOME/jetson-설치.log"

c_blue=$'\e[1;34m'; c_grn=$'\e[1;32m'; c_yel=$'\e[1;33m'; c_red=$'\e[1;31m'; c_n=$'\e[0m'
log()  { echo -e "\n${c_blue}[단계] $*${c_n}" | tee -a "$LOG"; }
ok()   { echo -e "${c_grn}  ✓ $*${c_n}" | tee -a "$LOG"; }
warn() { echo -e "${c_yel}  ⚠ $*${c_n}" | tee -a "$LOG"; }
err()  { echo -e "${c_red}  ✗ $*${c_n}" | tee -a "$LOG"; }

VERIFY_ONLY=0
[ "${1:-}" = "--verify-only" ] && VERIFY_ONLY=1
: > "$LOG"; echo "로그: $LOG"

# ---------------------------------------------------------------------------
# 0. 코드 배치 (패키지의 autodrive → ~/autodrive)
# ---------------------------------------------------------------------------
log "0. 코드 배치 (~/autodrive)"
if [ -d "$AUTODRIVE_SRC" ]; then
  mkdir -p "$AUTODRIVE_DST"
  rsync -a --exclude='__pycache__' --exclude='*.pyc' "$AUTODRIVE_SRC/" "$AUTODRIVE_DST/" \
    && ok "autodrive 코드 → $AUTODRIVE_DST"
else
  warn "autodrive 소스가 없음($AUTODRIVE_SRC) — 코드 배치 생략"
fi

# ---------------------------------------------------------------------------
# 1. 시스템 설정 + 개발 환경 (setup-jetson.sh 재사용)
# ---------------------------------------------------------------------------
if [ "$VERIFY_ONLY" -eq 0 ]; then
  log "1. 시스템/개발환경 설치 (setup-jetson.sh 호출)"
  if [ -x "$HERE/setup-jetson.sh" ] || [ -f "$HERE/setup-jetson.sh" ]; then
    bash "$HERE/setup-jetson.sh" || warn "setup-jetson.sh 일부 단계 경고 — 로그 확인"
    ok "setup-jetson.sh 완료"
  else
    err "setup-jetson.sh 가 환경설정 폴더에 없음"
  fi
else
  warn "--verify-only: 설치 단계 건너뜀"
fi

# ---------------------------------------------------------------------------
# 2. 바탕화면 실행 아이콘 (한글)
# ---------------------------------------------------------------------------
if [ "$VERIFY_ONLY" -eq 0 ]; then
  log "2. 바탕화면 실행 아이콘 생성"
  DESKTOP="$HOME/Desktop"; [ -d "$HOME/바탕화면" ] && DESKTOP="$HOME/바탕화면"
  mkdir -p "$DESKTOP"
  mk_icon() { # name, comment, command
    local f="$DESKTOP/$1.desktop"
    cat > "$f" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=$1
Comment=$2
Exec=bash -lc 'source $VENV/bin/activate; cd $AUTODRIVE_DST; $3; echo; read -p "엔터로 닫기..."'
Terminal=true
Icon=utilities-terminal
EOF
    chmod +x "$f"; gio set "$f" metadata::trusted true 2>/dev/null || true
  }
  mk_icon "1-환경검증"   "모터·카메라·YOLO 전체 점검" "python scripts/test_suite.py; python ../환경설정/90-하드웨어검증.py || python $PKG_ROOT/환경설정/90-하드웨어검증.py"
  mk_icon "2-YOLO웹캠"   "웹캠 YOLO 실시간 인식"      "python step_by_step/step4_yolo.py"
  mk_icon "3-알고리즘주행" "고전CV 장애물 회피(실주행)" "python avoid/obstacle_avoid.py --real --driver l298n_hw --max-speed 0.3"
  mk_icon "4-강화학습주행" "RL 정책 주행"             "python scripts/run_rl_drive.py --policy models/policy.onnx --driver l298n_hw"
  ok "실행 아이콘 4개 생성: $DESKTOP"
fi

# ---------------------------------------------------------------------------
# 3. 하드웨어 검증 (venv에서)
# ---------------------------------------------------------------------------
log "3. 하드웨어 검증"
if [ ! -f "$VENV/bin/activate" ]; then
  err "venv 없음 — 1단계 설치가 실패했을 수 있음. 재부팅 후 다시 실행 권장."
else
  # shellcheck disable=SC1091
  source "$VENV/bin/activate"
  VER="$HERE/90-하드웨어검증.py"
  if [ -f "$VER" ]; then
    python "$VER" || warn "검증 스크립트에서 일부 항목 실패/경고 — 위 출력 확인"
  else
    warn "90-하드웨어검증.py 없음 — 수동 검증 필요"
  fi
fi

# ---------------------------------------------------------------------------
log "완료 안내"
echo "  ─────────────────────────────────────────────"
echo "  코드:        $AUTODRIVE_DST"
echo "  venv:        source $VENV/bin/activate"
echo "  단계별 실습: cd $AUTODRIVE_DST/step_by_step && python3 step0_pinmap.py"
echo "  모터 테스트: python3 scripts/test_motors.py --driver l298n_hw"
echo "  YOLO 웹캠:   python3 step_by_step/step4_yolo.py"
echo "  알고리즘주행: python3 avoid/obstacle_avoid.py --real --driver l298n_hw"
echo "  RL 주행:     python3 scripts/run_rl_drive.py --policy models/policy.onnx --driver l298n_hw"
echo "  ─────────────────────────────────────────────"
if ! ls /sys/class/pwm/pwmchip2 >/dev/null 2>&1; then
  warn "ENA/ENB 하드웨어 PWM(pwmchip2/3)이 아직 안 보임."
  warn "→ ENA/ENB PWM 핀 활성화를 위해 '재부팅' 필요: sudo reboot"
  warn "   재부팅 후 ./00-전체설치.sh --verify-only 로 다시 확인하세요."
else
  ok "ENA/ENB 하드웨어 PWM(pwmchip2/3) 활성화 확인됨 — 모터 구동 준비 완료"
fi
ok "모든 단계 종료. 로그: $LOG"
