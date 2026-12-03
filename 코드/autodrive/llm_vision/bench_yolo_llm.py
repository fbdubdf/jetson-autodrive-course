#!/usr/bin/env python3
"""
방식 B (YOLO 탐지 → LLM 판단) 지연시간(latency) 벤치마크.
YOLO 추론, LLM 판단, 전체(end-to-end)를 각각 여러 번 측정해 최소/평균/중앙값 출력.

사용:
  python3 bench_yolo_llm.py --image path.jpg --runs 10
  python3 bench_yolo_llm.py --image path.jpg --llm llama3.2:3b --yolo yolo11n.pt
"""
from __future__ import annotations
import argparse, json, statistics, time, urllib.request

OLLAMA = "http://localhost:11434/api/generate"


def ollama_generate(model, prompt, timeout=120, num_predict=16):
    payload = {"model": model, "prompt": prompt, "stream": False,
               "options": {"num_predict": num_predict, "temperature": 0}}
    req = urllib.request.Request(OLLAMA, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def summarize(name, xs):
    xs = sorted(xs)
    print(f"  {name:16s} 최소 {min(xs)*1000:7.1f}ms | 평균 {statistics.mean(xs)*1000:7.1f}ms | "
          f"중앙 {statistics.median(xs)*1000:7.1f}ms | 최대 {max(xs)*1000:7.1f}ms")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--runs", type=int, default=10)
    ap.add_argument("--yolo", default="yolo11n.pt")
    ap.add_argument("--llm", default="llama3.2:3b")
    args = ap.parse_args()

    import torch
    from ultralytics import YOLO
    m = YOLO(args.yolo)
    names = m.names

    def detect_text(path):
        r = m.predict(path, device=0, verbose=False)[0]
        h, w = r.orig_shape
        dets = []
        for b in r.boxes:
            cls = names[int(b.cls)]
            x1, y1, x2, y2 = b.xyxy[0].tolist()
            cx = (x1 + x2) / 2 / w
            area = (x2 - x1) * (y2 - y1) / (w * h)
            pos = "left" if cx < 0.4 else "right" if cx > 0.6 else "center"
            dets.append(f"{cls}({pos},{area:.0%})")
        return ", ".join(dets) if dets else "none"

    def make_prompt(det):
        return (f"로봇 카메라 탐지: {det}. 중앙에 큰 물체는 장애물. "
                f"전진/정지/회전 중 하나만 답:")

    # 워밍업 (모델 로드/GPU 초기화 — 측정에서 제외)
    print("워밍업 중...")
    d = detect_text(args.image)
    ollama_generate(args.llm, make_prompt(d))
    torch.cuda.synchronize()

    yolo_t, llm_t, e2e_t = [], [], []
    tok_s = []
    print(f"측정 {args.runs}회 (탐지='{d}')")
    for i in range(args.runs):
        t0 = time.time()
        det = detect_text(args.image)
        torch.cuda.synchronize()
        t1 = time.time()
        resp = ollama_generate(args.llm, make_prompt(det))
        t2 = time.time()
        yolo_t.append(t1 - t0)
        llm_t.append(t2 - t1)
        e2e_t.append(t2 - t0)
        # ollama 토큰 처리속도
        ec = resp.get("eval_count", 0); ed = resp.get("eval_duration", 1)
        if ec and ed:
            tok_s.append(ec / (ed / 1e9))

    print("\n=== 지연시간 결과 ===")
    summarize("YOLO 탐지", yolo_t)
    summarize("LLM 판단", llm_t)
    summarize("전체(E2E)", e2e_t)
    if tok_s:
        print(f"  LLM 생성속도   {statistics.mean(tok_s):.1f} tokens/s")
    print(f"\n최소 end-to-end: {min(e2e_t)*1000:.1f}ms "
          f"(이론상 초당 {1/min(e2e_t):.1f}회 판단 가능)")
    print(f"판단 결과 예시: {resp.get('response','').strip()}")


if __name__ == "__main__":
    main()
