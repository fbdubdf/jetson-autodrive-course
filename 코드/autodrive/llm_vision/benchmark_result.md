# 방식 B (YOLO 탐지 → LLM 판단) 지연시간 벤치마크 결과

측정 환경: Jetson Orin Nano Super 8GB, JetPack 7.2, CUDA 13.2, 전력 15W
측정일: 2026-10-06 / 입력: 웹캠 1280x720 이미지, 각 10회 반복(워밍업 제외)

## 결과 요약

| 모델 | YOLO 탐지(최소) | LLM 판단(최소) | 전체 E2E(최소) | 판단/초 | LLM 생성속도 |
|---|---|---|---|---|---|
| llama3.2 **3b** | 37.9ms | 674.6ms | **713.8ms** | 1.4회 | 25.5 tok/s |
| llama3.2 **1b** | 37.4ms | 93.0ms | **131.4ms** | 7.6회 | 52.6 tok/s |
| YOLO 단독 | ~38ms | — | ~38ms | 26회 | — |

## 해석
- **YOLO 탐지는 ~38ms(초당 ~26회)** — 실시간 주행 조향에 충분.
- **병목은 LLM 판단.** 3b는 675ms로 느리고, 1b는 93ms로 빠름.
- **최소 인식+처리 시간**:
  - 가장 빠름: **131ms** (YOLO + llama3.2:1b) → 초당 7.6회 판단, 실시간 주행 가능
  - 정확도 우선: 714ms (YOLO + llama3.2:3b) → 초당 1.4회, 고수준 판단용

## 권장 운용
- **실시간 주행 루프**: YOLO 조향(38ms)만 사용 → 부드러운 제어
- **상황 판단(저빈도)**: LLM(1b 권장)을 1~2초에 한 번 호출해 "서행/정지/우회" 같은
  고수준 결정 → 하이브리드가 현실적
- 더 빠르게: 전력 MAXN(재부팅 후 sudo nvpmodel -m 0), 출력 토큰 최소화(num_predict),
  TensorRT 변환(YOLO)

## 재현 방법
```bash
source ~/.venvs/jetson/bin/activate
cd ~/Desktop/autodrive/llm_vision
python3 bench_yolo_llm.py --image 내사진.jpg --runs 10 --llm llama3.2:1b
python3 bench_yolo_llm.py --image 내사진.jpg --runs 10 --llm llama3.2:3b
```
