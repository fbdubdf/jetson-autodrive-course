"""
RL 정책 추론 주행 — GPU 컴퓨터(Isaac Lab)에서 학습한 정책을 Orin Nano에서 실행.

워크플로우
----------
  [GPU 컴퓨터]  Isaac Lab 차동구동 RL 학습 → 정책 export (.onnx 또는 TorchScript .pt)
       │  scp 로 Orin ~/autodrive/models/ 에 복사
       ▼
  [Orin Nano]  이 코드가 정책 로드 → 관측(obs) 입력 → 행동(action) 출력 → 모터

관측/행동 규격은 '학습할 때 정의한 것과 반드시 동일'해야 한다(sim-to-real 핵심).
여기서는 흔한 차동구동 예시를 기본값으로 둔다:
  obs = [목표방향_x, 목표방향_y, 선속도, 각속도, (옵션)카메라특징...]
  action = [left_wheel, right_wheel]  또는  [v, w]

정책 백엔드 자동 선택: onnxruntime(권장, 가벼움) → torch(TorchScript) → 더미(테스트).
"""
from __future__ import annotations
import os
import numpy as np

# ── 백엔드 가용성 ────────────────────────────────────────────────────────
try:
    import onnxruntime as ort
    _ORT = True
except Exception:
    _ORT = False

try:
    import torch
    _TORCH = True
except Exception:
    _TORCH = False


class Policy:
    """학습된 정책 래퍼. .onnx / .pt(TorchScript) / 없으면 더미."""

    def __init__(self, path: str | None = None, action_mode: str = "vw",
                 obs_dim: int = 4, device: str = "cuda",
                 squash: str = "none", action_scale: float = 1.0):
        """
        path: 정책 파일 경로(.onnx 또는 .pt). None이면 더미 정책.
        action_mode: 'vw'(전진/회전) 또는 'wheels'(좌/우 바퀴).
        obs_dim: 관측 벡터 차원 (학습 시와 동일해야 함).
        squash: 'none'(그대로 clip) | 'tanh'(tanh로 -1~1 매끄럽게 압축).
                RSL-RL 등 많은 연속정책은 raw(tanh 전) 평균을 출력하므로 'tanh' 가 자연스럽다.
        action_scale: squash 전에 raw 행동에 곱하는 스케일(정책 출력 크기 보정).
        """
        self.path = path
        self.action_mode = action_mode
        self.obs_dim = obs_dim
        self.device = device
        self.squash = squash
        self.action_scale = action_scale
        self.backend = "dummy"
        self._sess = None
        self._module = None

        if path and os.path.exists(path):
            if path.endswith(".onnx") and _ORT:
                providers = (["CUDAExecutionProvider", "CPUExecutionProvider"]
                             if "CUDA" in ort.get_available_providers() or
                                "CUDAExecutionProvider" in ort.get_available_providers()
                             else ["CPUExecutionProvider"])
                self._sess = ort.InferenceSession(path, providers=providers)
                self._in = self._sess.get_inputs()[0].name
                self.backend = "onnx"
            elif path.endswith((".pt", ".pth", ".ts")) and _TORCH:
                self._module = torch.jit.load(path, map_location=self.device)
                self._module.eval()
                self.backend = "torchscript"
            else:
                print(f"[Policy] '{path}' 로드 불가(백엔드 없음) → 더미 사용")
        else:
            if path:
                print(f"[Policy] 파일 없음 '{path}' → 더미 정책 사용")

    def act(self, obs: np.ndarray) -> np.ndarray:
        """관측 → 행동. obs: shape (obs_dim,). 반환: shape (2,)."""
        obs = np.asarray(obs, dtype=np.float32).reshape(1, -1)
        if self.backend == "onnx":
            out = self._sess.run(None, {self._in: obs})[0]
            action = np.asarray(out).reshape(-1)[:2]
        elif self.backend == "torchscript":
            with torch.no_grad():
                t = torch.from_numpy(obs).to(self.device)
                out = self._module(t)
                action = out.detach().cpu().numpy().reshape(-1)[:2]
        else:
            # 더미: 목표방향(obs[0:2])으로 향하도록 간단 비례제어
            gx = float(obs[0, 0]) if obs.shape[1] > 0 else 0.0
            gy = float(obs[0, 1]) if obs.shape[1] > 1 else 0.0
            action = np.array([np.clip(gy, -1, 1), np.clip(gx, -1, 1)], dtype=np.float32)
        # raw 행동 후처리: 스케일 → 압축/clip
        action = np.asarray(action, dtype=np.float32) * self.action_scale
        if self.squash == "tanh":
            return np.tanh(action).astype(np.float32)
        return np.clip(action, -1.0, 1.0)

    def to_vw(self, action: np.ndarray) -> tuple[float, float]:
        """행동을 (v, w)로 변환."""
        if self.action_mode == "wheels":
            left, right = float(action[0]), float(action[1])
            v = (left + right) / 2.0
            w = (right - left) / 2.0
            return v, w
        return float(action[0]), float(action[1])


def build_observation(target_dir=(1.0, 0.0), lin_vel=0.0, ang_vel=0.0, extra=None):
    """
    관측 벡터 구성 (학습 시 정의와 반드시 일치시킬 것).
    기본: [목표_x, 목표_y, 선속도, 각속도] + extra
    """
    obs = [target_dir[0], target_dir[1], lin_vel, ang_vel]
    if extra is not None:
        obs += list(extra)
    return np.array(obs, dtype=np.float32)


# ── Isaac Lab 정책 export 가이드 (GPU 컴퓨터에서 실행) ────────────────────
EXPORT_GUIDE = """
[GPU 컴퓨터에서 학습 정책을 ONNX로 export 하는 법]

Isaac Lab rsl_rl 로 학습하면 logs/.../exported/policy.onnx 가 보통 자동 생성된다.
play.py 를 돌리면 exported/ 에 policy.pt(TorchScript)와 policy.onnx 가 나온다:

  cd ~/IsaacLab
  ./isaaclab.sh -p scripts/reinforcement_learning/rsl_rl/play.py \\
      --task <YourDiffDriveTask> --num_envs 1 --headless

  # 생성물: logs/rsl_rl/<exp>/<run>/exported/policy.onnx (+ policy.pt)

그 파일을 Orin 으로 복사:
  scp logs/rsl_rl/<exp>/<run>/exported/policy.onnx 사용자이름@192.168.0.10:~/autodrive/models/

Orin 에서 실행:
  python scripts/run_rl_drive.py --policy ~/autodrive/models/policy.onnx --driver l298n_hw
"""

if __name__ == "__main__":
    print("=== RL 정책 추론 데모 ===")
    print("onnxruntime:", _ORT, "| torch:", _TORCH)
    pol = Policy(path=None, action_mode="vw", obs_dim=4)   # 더미
    obs = build_observation(target_dir=(0.3, 0.9), lin_vel=0.1, ang_vel=0.0)
    a = pol.act(obs)
    print("obs:", obs, "→ action:", a, "→ (v,w):", pol.to_vw(a))
    print(EXPORT_GUIDE)
