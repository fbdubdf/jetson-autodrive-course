"""
모터 드라이버 제어 모듈 — L298N 차동구동(2륜) 로봇용 (이 수업의 표준 드라이버).

설계 원칙
---------
1. 안전 최우선: 속도 범위 제한, 비상정지, 소멸 시 자동 정지(컨텍스트 매니저).
2. SIM 모드: GPIO 하드웨어가 없거나(PC) 모터를 아직 안 붙였어도
   로직을 전부 테스트할 수 있다. 실제 하드웨어가 있으면 자동으로 실하드웨어 사용.
3. 공통 인터페이스:  set_speed(left, right)  (-1.0 ~ +1.0)

이 수업은 L298N 모터드라이버 기준이다. Orin Nano Super 40핀 헤더에서는
Jetson.GPIO.PWM 이 신호를 제대로 못 내보내므로, ENA/ENB 속도제어를
sysfs 하드웨어 PWM 으로 처리하는 'l298n_hw'(L298N_HW) 가 기본이자 실동작 드라이버다.
(참고용으로 TB6612FNG / 소프트PWM L298N 클래스도 남겨둔다.)

핀 번호는 BOARD 모드(물리 핀 번호) 기준. jetson-io 로 PWM 핀(32/33)을 활성화해야 함.

예)
    from motor_driver import make_driver
    with make_driver("l298n_hw") as drv:     # 이 수업 기본
        drv.set_speed(0.5, 0.5)   # 직진
        drv.set_speed(-0.3, 0.3)  # 제자리 좌회전
        drv.stop()
"""
from __future__ import annotations
import time
import atexit
from dataclasses import dataclass, field

# ── GPIO 백엔드 자동 선택 (없으면 SIM) ──────────────────────────────────
try:
    import Jetson.GPIO as GPIO
    _HW_AVAILABLE = True
except Exception:
    _HW_AVAILABLE = False


def _clamp(v: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


@dataclass
class MotorConfig:
    """차동구동 로봇 공통 설정."""
    pwm_freq: int = 1000          # PWM 주파수(Hz)
    max_duty: float = 100.0       # PWM duty 최대(%)
    speed_limit: float = 1.0      # 안전 속도 상한(0~1). 테스트 땐 낮춰라.
    deadband: float = 0.03        # 이 이하 속도는 0으로 간주(모터 떨림 방지)
    invert_left: bool = False     # 바퀴 방향이 반대로 돌면 True
    invert_right: bool = True     # 이 로봇은 우모터가 거울 장착이라 반전 필수


class _Base:
    """드라이버 공통 로직 (속도 clamp, 비상정지, 컨텍스트 매니저)."""
    def __init__(self, cfg: MotorConfig, sim: bool):
        self.cfg = cfg
        self.sim = sim
        self._estop = False
        self._last = (0.0, 0.0)
        atexit.register(self.cleanup)

    # 하위 클래스가 구현
    def _apply(self, left: float, right: float) -> None:  # pragma: no cover
        raise NotImplementedError

    def set_speed(self, left: float, right: float) -> None:
        if self._estop:
            left = right = 0.0
        lim = self.cfg.speed_limit
        left = _clamp(left, -lim, lim)
        right = _clamp(right, -lim, lim)
        if abs(left) < self.cfg.deadband:
            left = 0.0
        if abs(right) < self.cfg.deadband:
            right = 0.0
        if self.cfg.invert_left:
            left = -left
        if self.cfg.invert_right:
            right = -right
        self._last = (left, right)
        self._apply(left, right)

    # 편의 메서드
    def forward(self, s=0.5):  self.set_speed(s, s)
    def backward(self, s=0.5): self.set_speed(-s, -s)
    def turn_left(self, s=0.4):  self.set_speed(-s, s)
    def turn_right(self, s=0.4): self.set_speed(s, -s)
    def stop(self): self.set_speed(0.0, 0.0)

    def emergency_stop(self):
        """비상정지: 즉시 멈추고 이후 모든 명령 무시(reset 전까지)."""
        self._estop = True
        self._apply(0.0, 0.0)

    def reset_estop(self):
        self._estop = False

    def cleanup(self):
        try:
            self._apply(0.0, 0.0)
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.stop()
        self.cleanup()


# ── TB6612FNG (권장: 작고 효율↑, 3.3V 로직 호환) ─────────────────────────
class TB6612FNG(_Base):
    """
    핀 (BOARD 물리번호, 예시 — jetson-io로 PWM 활성화한 핀 사용):
      PWMA=33, AIN1=35, AIN2=37   (좌 모터)
      PWMB=32, BIN1=36, BIN2=38   (우 모터)
      STBY=29                      (HIGH여야 동작)
    """
    def __init__(self, cfg: MotorConfig | None = None, *, sim: bool | None = None,
                 PWMA=33, AIN1=35, AIN2=37, PWMB=32, BIN1=36, BIN2=38, STBY=29):
        cfg = cfg or MotorConfig()
        sim = (not _HW_AVAILABLE) if sim is None else sim
        super().__init__(cfg, sim)
        self.pins = dict(PWMA=PWMA, AIN1=AIN1, AIN2=AIN2, PWMB=PWMB, BIN1=BIN1, BIN2=BIN2, STBY=STBY)
        self._pwm_a = self._pwm_b = None
        if not self.sim:
            GPIO.setmode(GPIO.BOARD)
            GPIO.setwarnings(False)
            for p in (AIN1, AIN2, BIN1, BIN2, STBY):
                GPIO.setup(p, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(PWMA, GPIO.OUT); GPIO.setup(PWMB, GPIO.OUT)
            GPIO.output(STBY, GPIO.HIGH)   # 드라이버 활성
            self._pwm_a = GPIO.PWM(PWMA, cfg.pwm_freq); self._pwm_a.start(0)
            self._pwm_b = GPIO.PWM(PWMB, cfg.pwm_freq); self._pwm_b.start(0)

    def _side(self, in1, in2, pwm, speed):
        duty = abs(speed) * self.cfg.max_duty
        if self.sim:
            return
        fwd = speed >= 0
        GPIO.output(in1, GPIO.HIGH if fwd else GPIO.LOW)
        GPIO.output(in2, GPIO.LOW if fwd else GPIO.HIGH)
        pwm.ChangeDutyCycle(duty)

    def _apply(self, left, right):
        if self.sim:
            print(f"[SIM TB6612FNG] L={left:+.2f} R={right:+.2f}")
            return
        self._side(self.pins["AIN1"], self.pins["AIN2"], self._pwm_a, left)
        self._side(self.pins["BIN1"], self.pins["BIN2"], self._pwm_b, right)

    def cleanup(self):
        super().cleanup()
        if not self.sim:
            try:
                self._pwm_a.stop(); self._pwm_b.stop()
                GPIO.output(self.pins["STBY"], GPIO.LOW)
                GPIO.cleanup()
            except Exception:
                pass


# ── L298N (크고 발열↑, 전압강하 큼 — 간단 테스트용) ──────────────────────
class L298N(_Base):
    """
    핀 (BOARD 물리번호, 예시):
      ENA=33, IN1=35, IN2=37   (좌 모터)
      ENB=32, IN3=36, IN4=38   (우 모터)
    L298N은 전압강하가 커서 모터 전원을 넉넉히(별도 배터리) 줄 것.
    """
    def __init__(self, cfg: MotorConfig | None = None, *, sim: bool | None = None,
                 ENA=33, IN1=35, IN2=37, ENB=32, IN3=36, IN4=38):
        cfg = cfg or MotorConfig()
        sim = (not _HW_AVAILABLE) if sim is None else sim
        super().__init__(cfg, sim)
        self.pins = dict(ENA=ENA, IN1=IN1, IN2=IN2, ENB=ENB, IN3=IN3, IN4=IN4)
        self._pwm_a = self._pwm_b = None
        if not self.sim:
            GPIO.setmode(GPIO.BOARD)
            GPIO.setwarnings(False)
            for p in (IN1, IN2, IN3, IN4):
                GPIO.setup(p, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(ENA, GPIO.OUT); GPIO.setup(ENB, GPIO.OUT)
            self._pwm_a = GPIO.PWM(ENA, cfg.pwm_freq); self._pwm_a.start(0)
            self._pwm_b = GPIO.PWM(ENB, cfg.pwm_freq); self._pwm_b.start(0)

    def _side(self, in1, in2, pwm, speed):
        duty = abs(speed) * self.cfg.max_duty
        if self.sim:
            return
        fwd = speed >= 0
        GPIO.output(in1, GPIO.HIGH if fwd else GPIO.LOW)
        GPIO.output(in2, GPIO.LOW if fwd else GPIO.HIGH)
        pwm.ChangeDutyCycle(duty)

    def _apply(self, left, right):
        if self.sim:
            print(f"[SIM L298N] L={left:+.2f} R={right:+.2f}")
            return
        self._side(self.pins["IN1"], self.pins["IN2"], self._pwm_a, left)
        self._side(self.pins["IN3"], self.pins["IN4"], self._pwm_b, right)

    def cleanup(self):
        super().cleanup()
        if not self.sim:
            try:
                self._pwm_a.stop(); self._pwm_b.stop()
                GPIO.cleanup()
            except Exception:
                pass


_DRIVERS = {"tb6612fng": TB6612FNG, "l298n": L298N}


def make_driver(kind: str = "l298n_hw", cfg: MotorConfig | None = None,
                sim: bool | None = None, **pins):
    """드라이버 팩토리.
    kind: 'l298n_hw'(기본, Orin Nano Super 전용 sysfs 하드웨어 PWM — 이 보드에서 실제로 동작)
          | 'l298n'(Jetson.GPIO 소프트 PWM, 이 보드에선 미동작할 수 있음)
          | 'tb6612fng'(참고용).
    sim=None이면 자동감지.

    ※ 이 수업은 L298N 모터드라이버 기준이다. Orin Nano Super 40핀 헤더에서는
      Jetson.GPIO.PWM 이 제대로 동작하지 않으므로, sysfs 하드웨어 PWM 을 쓰는
      'l298n_hw' 가 실제로 모터를 돌리는 기본 드라이버다.
    """
    kind = kind.lower()

    # Orin Nano Super 전용: Jetson.GPIO PWM이 안 되므로 sysfs 하드웨어 PWM 사용.
    # ENA=33(pwmchip2), ENB=32(pwmchip3), IN1=35,IN2=37,IN3=36,IN4=38, 우모터 반전.
    if kind == "l298n_hw":
        from l298n_hwpwm import L298N_HW
        c = cfg or MotorConfig()
        simv = (not _HW_AVAILABLE) if sim is None else sim
        return L298N_HW(speed_limit=c.speed_limit, deadband=c.deadband,
                        pwm_freq_hz=c.pwm_freq,
                        invert_left=c.invert_left, invert_right=c.invert_right,
                        sim=simv, **pins)

    if kind not in _DRIVERS:
        raise ValueError(f"지원 드라이버: {list(_DRIVERS)+['l298n_hw']} (받은 값: {kind})")
    return _DRIVERS[kind](cfg=cfg, sim=sim, **pins)


# ── 차동구동 운동학 헬퍼: (전진속도 v, 회전속도 w) → (좌,우 바퀴) ──────
def diff_drive(v: float, w: float, max_speed: float = 1.0):
    """
    v: 전진 속도 (-1~1), w: 회전 속도 (-1~1, +면 좌회전)
    반환: (left, right) 바퀴 속도
    """
    left = v - w
    right = v + w
    # 정규화 (범위 넘으면 비율 유지하며 축소)
    m = max(abs(left), abs(right), 1.0)
    return _clamp(left / m * max_speed), _clamp(right / m * max_speed)


if __name__ == "__main__":
    # 간단 데모 (SIM 모드로 로직 확인)
    print("=== 모터 드라이버 데모 (SIM) ===")
    with make_driver("l298n_hw", sim=True) as drv:
        print("직진"); drv.forward(0.5); time.sleep(0.2)
        print("좌회전"); drv.turn_left(0.4); time.sleep(0.2)
        print("diff_drive(v=0.6,w=0.3):", diff_drive(0.6, 0.3))
        print("비상정지"); drv.emergency_stop()
        drv.forward(0.9)  # 무시되어야 함
        print("정지 완료")
