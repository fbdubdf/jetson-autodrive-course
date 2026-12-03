"""
l298n_hwpwm.py — Jetson Orin Nano (Super) 전용 L298N 드라이버.

왜 별도 모듈인가?
-----------------
이 보드(Orin Nano Super, JetPack 6.x)에서는 Jetson.GPIO 의 소프트웨어/하드웨어
`GPIO.PWM` 이 40핀 헤더에서 제대로 동작하지 않는다(enable 시 OSError, 신호 미출력).
대신 **sysfs 하드웨어 PWM** 은 jetson-io 로 pwm5(33)/pwm7(32) 을 활성화하면 정상 동작한다.
그래서 ENA/ENB 속도제어는 sysfs PWM 으로, IN1~4 방향제어는 Jetson.GPIO 로 구현한다.

실측으로 확정된 배선 (BOARD 물리핀):
  ENA=33 (pwmchip2 / 32c0000.pwm)   좌모터 속도
  ENB=32 (pwmchip3 / 32e0000.pwm)   우모터 속도
  IN1=35, IN2=37                    좌모터 방향
  IN3=36, IN4=38                    우모터 방향
  GND=6 공통,  VM=12V 전원(별도)
  우모터는 장착 방향이 반대라 invert_right=True 가 기본.

기존 motor_driver.py 와 동일한 인터페이스(set_speed/forward/stop/컨텍스트매니저)를
제공하므로 make_driver("l298n_hw") 로 바로 쓸 수 있다.
"""
from __future__ import annotations
import os
import time
import atexit


def _clamp(v, lo=-1.0, hi=1.0):
    return max(lo, min(hi, v))


# ── sysfs 하드웨어 PWM 래퍼 ────────────────────────────────────────────
class _SysfsPWM:
    """pwmchipN/pwm0 을 sysfs 로 제어. period 고정, duty 비율로 속도조절."""
    def __init__(self, chip: int, period_ns: int = 1_000_000):  # 1kHz
        self.base = f"/sys/class/pwm/pwmchip{chip}"
        self.ch = f"{self.base}/pwm0"
        self.period = period_ns
        self._exported = False
        self._export()

    def _w(self, path, val):
        with open(path, "w") as f:
            f.write(str(val))

    def _export(self):
        if not os.path.isdir(self.ch):
            try:
                self._w(f"{self.base}/export", 0)
                time.sleep(0.3)   # 커널이 pwm0 노드 만들 시간
            except OSError:
                pass
        self._exported = True
        # period 먼저(그 다음 duty/enable 순서 중요)
        self._w(f"{self.ch}/period", self.period)
        self._w(f"{self.ch}/duty_cycle", 0)
        self._w(f"{self.ch}/enable", 1)

    def set_duty(self, ratio: float):
        """ratio 0.0~1.0"""
        ratio = max(0.0, min(1.0, ratio))
        self._w(f"{self.ch}/duty_cycle", int(self.period * ratio))

    def stop(self):
        try:
            self._w(f"{self.ch}/duty_cycle", 0)
            self._w(f"{self.ch}/enable", 0)
        except OSError:
            pass

    def close(self):
        self.stop()
        try:
            self._w(f"{self.base}/unexport", 0)
        except OSError:
            pass


# ── L298N 드라이버 (sysfs PWM + Jetson.GPIO) ───────────────────────────
class L298N_HW:
    def __init__(self, *, pwm_chip_a=2, pwm_chip_b=3,
                 IN1=35, IN2=37, IN3=36, IN4=38,
                 pwm_freq_hz=1000, speed_limit=1.0, deadband=0.03,
                 invert_left=False, invert_right=True, sim=False):
        self.sim = sim
        self.speed_limit = speed_limit
        self.deadband = deadband
        self.invert_left = invert_left
        self.invert_right = invert_right
        self.pins = dict(IN1=IN1, IN2=IN2, IN3=IN3, IN4=IN4)
        self._estop = False
        self._last = (0.0, 0.0)
        period_ns = int(1e9 / pwm_freq_hz)

        if not sim:
            import Jetson.GPIO as GPIO
            self.GPIO = GPIO
            GPIO.setmode(GPIO.BOARD)
            GPIO.setwarnings(False)
            for p in (IN1, IN2, IN3, IN4):
                GPIO.setup(p, GPIO.OUT, initial=GPIO.LOW)
            self.pwm_a = _SysfsPWM(pwm_chip_a, period_ns)   # 좌 (ENA)
            self.pwm_b = _SysfsPWM(pwm_chip_b, period_ns)   # 우 (ENB)
        atexit.register(self.cleanup)

    def _dir(self, in_p, in_n, forward):
        if self.sim:
            return
        self.GPIO.output(in_p, self.GPIO.HIGH if forward else self.GPIO.LOW)
        self.GPIO.output(in_n, self.GPIO.LOW if forward else self.GPIO.HIGH)

    def set_speed(self, left: float, right: float):
        """left,right: -1.0(후진) ~ +1.0(전진)."""
        if self._estop:
            left = right = 0.0
        lim = self.speed_limit
        left = _clamp(left, -lim, lim)
        right = _clamp(right, -lim, lim)
        if abs(left) < self.deadband:
            left = 0.0
        if abs(right) < self.deadband:
            right = 0.0
        if self.invert_left:
            left = -left
        if self.invert_right:
            right = -right

        self._last = (left, right)
        if self.sim:
            print(f"[SIM L298N_HW] L={left:+.2f} R={right:+.2f}")
            return
        # 좌
        self._dir(self.pins["IN1"], self.pins["IN2"], left >= 0)
        self.pwm_a.set_duty(abs(left))
        # 우
        self._dir(self.pins["IN3"], self.pins["IN4"], right >= 0)
        self.pwm_b.set_duty(abs(right))

    # 편의 메서드
    def forward(self, s=0.5):  self.set_speed(s, s)
    def backward(self, s=0.5): self.set_speed(-s, -s)
    def turn_left(self, s=0.4):  self.set_speed(-s, s)
    def turn_right(self, s=0.4): self.set_speed(s, -s)
    def stop(self): self.set_speed(0.0, 0.0)

    def emergency_stop(self):
        self._estop = True
        if not self.sim:
            self.pwm_a.set_duty(0); self.pwm_b.set_duty(0)

    def reset_estop(self):
        self._estop = False

    def cleanup(self):
        try:
            self.stop()
            if not self.sim:
                self.pwm_a.close(); self.pwm_b.close()
                self.GPIO.cleanup()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.cleanup()


def diff_drive(v: float, w: float, max_speed: float = 1.0):
    """(전진 v, 회전 w) → (좌,우). w>0 이면 좌회전."""
    left = v - w
    right = v + w
    m = max(abs(left), abs(right), 1.0)
    return _clamp(left / m * max_speed), _clamp(right / m * max_speed)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", action="store_true")
    ap.add_argument("--speed", type=float, default=0.4)
    args = ap.parse_args()
    print("바퀴 공중 확인! 3초 후 시작...")
    time.sleep(3)
    with L298N_HW(sim=args.sim) as d:
        for label, fn in [("전진", d.forward), ("후진", d.backward),
                          ("좌회전", d.turn_left), ("우회전", d.turn_right)]:
            print("→", label); fn(args.speed); time.sleep(2)
        d.stop()
    print("완료")
