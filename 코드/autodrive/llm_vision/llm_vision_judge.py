#!/usr/bin/env python3
"""
로컬 LLM + 비전으로 '이미지를 이해하고 판단' — Jetson Orin Nano (ollama 기반).

두 가지 방식:
  방식 A (VLM 직접):  카메라 → VLM(moondream 등)이 장면을 보고 자연어로 이해/판단
  방식 B (YOLO+LLM):  YOLO로 빠르고 정확히 탐지 → 그 결과를 LLM이 받아 주행 판단
                      (추천: VLM보다 빠르고 탐지가 정확. 8GB에 적합)

전제: Orin에 ollama 설치 + 모델 pull 완료
  ollama pull llama3.2:3b     # LLM
  ollama pull moondream       # VLM

사용:
  python3 llm_vision_judge.py --mode vlm   --image path.jpg
  python3 llm_vision_judge.py --mode yolo-llm --image path.jpg
  python3 llm_vision_judge.py --mode vlm   --camera 0     # 웹캠 캡처 후 판단
"""
from __future__ import annotations
import argparse, base64, json, sys, time, urllib.request

OLLAMA = "http://localhost:11434/api/generate"


def ollama_generate(model, prompt, images=None, timeout=180):
    payload = {"model": model, "prompt": prompt, "stream": False}
    if images:
        payload["images"] = images
    req = urllib.request.Request(OLLAMA, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r).get("response", "").strip()


def capture(camera):
    """웹캠에서 한 프레임 캡처 → 임시 jpg 경로 반환."""
    import cv2
    cap = cv2.VideoCapture(int(camera), cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280); cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    ok, frame = False, None
    for _ in range(10):
        ok, frame = cap.read()
        if ok: break
        time.sleep(0.2)
    cap.release()
    if not ok:
        raise RuntimeError("웹캠 캡처 실패")
    path = "/tmp/_llm_vision_frame.jpg"
    cv2.imwrite(path, frame)
    return path


# ── 방식 A: VLM 직접 ────────────────────────────────────────────────────
def judge_vlm(image_path, vlm="moondream"):
    with open(image_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    prompt = ("You are the vision system of a small driving robot. "
              "Describe what is in front, and decide: is it SAFE to drive forward, "
              "or should the robot STOP or TURN? Answer with reasoning and a final "
              "decision: DRIVE / STOP / TURN.")
    t = time.time()
    resp = ollama_generate(vlm, prompt, images=[b64])
    return resp, time.time() - t


# ── 방식 B: YOLO 탐지 → LLM 판단 ────────────────────────────────────────
def judge_yolo_llm(image_path, llm="llama3.2:3b", yolo_model="yolo11n.pt"):
    from ultralytics import YOLO
    m = YOLO(yolo_model)
    r = m.predict(image_path, device=0, verbose=False)[0]
    # 탐지 결과를 텍스트로 요약 (위치 포함)
    h, w = r.orig_shape
    dets = []
    for b in r.boxes:
        cls = m.names[int(b.cls)]
        x1, y1, x2, y2 = b.xyxy[0].tolist()
        cx = (x1 + x2) / 2 / w
        area = (x2 - x1) * (y2 - y1) / (w * h)
        pos = "left" if cx < 0.4 else "right" if cx > 0.6 else "center"
        dets.append(f"{cls}(위치:{pos}, 크기:{area:.0%})")
    det_text = ", ".join(dets) if dets else "아무 물체도 없음"
    prompt = (f"작은 자율주행 로봇의 카메라가 다음 물체들을 탐지했습니다: {det_text}.\n"
              f"로봇이 전진해도 안전한지 판단하세요. 중앙에 크게 보이는 물체는 장애물입니다.\n"
              f"판단 이유와 함께 최종 결정을 한 단어로: 전진 / 정지 / 회전")
    t = time.time()
    resp = ollama_generate(llm, prompt)
    return det_text, resp, time.time() - t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["vlm", "yolo-llm"], default="yolo-llm")
    ap.add_argument("--image", default=None)
    ap.add_argument("--camera", default=None)
    ap.add_argument("--vlm", default="moondream")
    ap.add_argument("--llm", default="llama3.2:3b")
    args = ap.parse_args()

    img = args.image
    if args.camera is not None:
        img = capture(args.camera)
        print(f"[캡처] {img}")
    if not img:
        print("--image 또는 --camera 필요"); sys.exit(1)

    if args.mode == "vlm":
        resp, dt = judge_vlm(img, args.vlm)
        print(f"\n[VLM {args.vlm}] 추론 {dt:.1f}s")
        print(resp)
    else:
        det, resp, dt = judge_yolo_llm(img, args.llm)
        print(f"\n[YOLO 탐지] {det}")
        print(f"[LLM {args.llm} 판단] 추론 {dt:.1f}s")
        print(resp)


if __name__ == "__main__":
    main()
