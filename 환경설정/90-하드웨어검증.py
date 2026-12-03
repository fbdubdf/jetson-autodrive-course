#!/usr/bin/env python3
"""
젯슨 자율주행 — 하드웨어/환경 종합 검증 (venv에서 실행).

점검 항목(실제로 실행해서 확인, 거짓 보고 없음):
  1) PyTorch CUDA 실제 커널 (sm_87)      — venv의 cu132 torch여야 통과
  2) YOLO GPU 추론 속도 (CPU 대비 가속)
  3) 웹캠 캡처 (/dev/video0, video1)
  4) L298N ENA/ENB 하드웨어 PWM 실제 출력 (duty 변화 확인)
  5) 방향핀 GPIO (IN1~IN4) 설정 가능 여부

각 항목 PASS/FAIL 를 출력하고, 캡처/추론 결과 이미지는 ~/jetson-검증결과/ 에 저장.
사용: source ~/.venvs/jetson/bin/activate && python3 90-하드웨어검증.py
"""
import os, sys, time, traceback
from pathlib import Path

OUT = Path.home() / "jetson-검증결과"
OUT.mkdir(exist_ok=True)
AUTODRIVE = Path.home() / "autodrive"
MOTORS = AUTODRIVE / "motors"
sys.path.insert(0, str(MOTORS))

PASS = 0; FAIL = 0; results = []
def rec(name, ok, detail=""):
    global PASS, FAIL
    tag = "PASS" if ok else "FAIL"
    if ok: PASS += 1
    else: FAIL += 1
    line = f"[{tag}] {name}" + (f" — {detail}" if detail else "")
    print(line); results.append(line)


def check_torch():
    try:
        import torch
        if not torch.cuda.is_available():
            rec("PyTorch CUDA", False, "cuda.is_available()=False (venv 활성화 확인)")
            return
        cap = torch.cuda.get_device_capability(0)
        x = torch.randn(1024, 1024, device="cuda"); y = x @ x; torch.cuda.synchronize()
        name = torch.cuda.get_device_name(0)
        ok = (cap == (8, 7))
        rec("PyTorch CUDA 실제커널(sm_87)", ok,
            f"{name} cap={cap} torch={torch.__version__} sum={float(y.sum()):.0f}")
        if not ok:
            print("     ⚠ cu132(sm_87) 빌드가 아니면 YOLO가 CPU로 느리게 돕니다. venv를 쓰세요.")
    except Exception as e:
        rec("PyTorch CUDA", False, f"{type(e).__name__}: {e}")


def check_yolo():
    try:
        os.environ.setdefault("YOLO_CONFIG_DIR", "/tmp/ultralytics")
        import torch, cv2
        from ultralytics import YOLO
        model_path = AUTODRIVE / "yolo11n.pt"
        m = YOLO(str(model_path) if model_path.exists() else "yolo11n.pt")
        # 실제 웹캠 프레임이 있으면 그걸로, 없으면 합성 이미지
        img_p = OUT / "cam0_raw.jpg"
        import numpy as np
        img = cv2.imread(str(img_p)) if img_p.exists() else (np.random.rand(480,640,3)*255).astype("uint8")
        m.predict(img, device=0, verbose=False); torch.cuda.synchronize()
        t=time.time(); r=m.predict(img, device=0, verbose=False); torch.cuda.synchronize(); gpu=(time.time()-t)*1000
        t=time.time(); m.predict(img, device="cpu", verbose=False); cpu=(time.time()-t)*1000
        n=len(r[0].boxes) if r[0].boxes is not None else 0
        cv2.imwrite(str(OUT/"yolo_result.jpg"), r[0].plot())
        rec("YOLO GPU 추론", gpu < 200, f"GPU {gpu:.0f}ms | CPU {cpu:.0f}ms | 가속 {cpu/max(gpu,1):.1f}x | 검출 {n}")
    except Exception as e:
        rec("YOLO GPU 추론", False, f"{type(e).__name__}: {e}")


def check_camera():
    try:
        import cv2
        any_ok = False
        for idx in (0, 1):
            cap = cv2.VideoCapture(idx)
            if not cap.isOpened():
                cap.release(); continue
            for _ in range(5):
                cap.read(); time.sleep(0.03)
            r, f = cap.read(); cap.release()
            if r and f is not None:
                p = OUT / f"cam{idx}_raw.jpg"
                cv2.imwrite(str(p), f)
                rec(f"웹캠 video{idx} 캡처", True, f"shape={f.shape} → {p.name}")
                any_ok = True
        if not any_ok:
            rec("웹캠 캡처", False, "video0/1 모두 캡처 실패 — USB 연결/권한 확인")
    except Exception as e:
        rec("웹캠 캡처", False, f"{type(e).__name__}: {e}")


def check_motor():
    try:
        from l298n_hwpwm import L298N_HW
        def duty(chip):
            b = f"/sys/class/pwm/pwmchip{chip}/pwm0"
            try:
                d = int(open(f"{b}/duty_cycle").read()); p = int(open(f"{b}/period").read())
                return d / p if p else 0.0
            except Exception:
                return None
        if not os.path.isdir("/sys/class/pwm/pwmchip2"):
            rec("L298N 하드웨어 PWM", False, "pwmchip2 없음 — PWM 핀 미활성화(재부팅 필요)")
            return
        d = L298N_HW(sim=False)
        d.forward(0.6); time.sleep(0.4)
        ra, rb = duty(2), duty(3)
        d.stop(); time.sleep(0.2)
        sa, sb = duty(2), duty(3)
        d.cleanup()
        ok = (ra is not None and ra > 0.3 and rb is not None and rb > 0.3
              and (sa or 0) < 0.05 and (sb or 0) < 0.05)
        rec("L298N ENA/ENB 하드웨어 PWM", ok,
            f"forward ENA={ra} ENB={rb} / stop ENA={sa} ENB={sb}")
    except Exception as e:
        rec("L298N 하드웨어 PWM", False, f"{type(e).__name__}: {e}")


def check_gpio_dir():
    try:
        import Jetson.GPIO as GPIO
        GPIO.setmode(GPIO.BOARD); GPIO.setwarnings(False)
        for p in (35, 37, 36, 38):
            GPIO.setup(p, GPIO.OUT, initial=GPIO.LOW)
        GPIO.cleanup()
        rec("방향핀 GPIO(IN1~IN4)", True, "핀 35/37/36/38 설정 OK")
    except Exception as e:
        rec("방향핀 GPIO(IN1~IN4)", False, f"{type(e).__name__}: {e}")


if __name__ == "__main__":
    print("=" * 56)
    print(" 젯슨 자율주행 — 하드웨어/환경 종합 검증")
    print("=" * 56)
    check_torch()
    check_camera()   # YOLO보다 먼저 — 캡처 프레임을 YOLO가 재사용
    check_yolo()
    check_gpio_dir()
    check_motor()
    print("-" * 56)
    print(f"결과: {PASS} PASS / {FAIL} FAIL   (결과물: {OUT})")
    (OUT / "검증요약.txt").write_text(
        "\n".join(results) + f"\n\n결과: {PASS} PASS / {FAIL} FAIL\n", encoding="utf-8")
    sys.exit(1 if FAIL else 0)
