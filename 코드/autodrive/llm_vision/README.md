# 로컬 LLM + 비전 이해/판단 (Jetson Orin Nano)

Orin Nano(8GB)에서 **클라우드 없이** 로컬 LLM과 비전 이해(VLM)를 돌려,
카메라 이미지를 이해하고 주행 판단을 하는 데모.

## 실측 검증 (Orin Nano Super 8GB, 2026-10)
- **로컬 LLM**: llama3.2:3b, 100% GPU, 2.6GB, 한국어 답변 생성 OK
- **비전 이해(VLM)**: moondream, 웹캠 이미지 장면 묘사 OK (추론 ~57s)
- **YOLO+LLM 판단**: tv 탐지 → "정지" 판단, LLM 추론 **0.6초** (추천 방식)

## 사전 준비 (ollama)
ollama는 setup 시 설치됨. 모델만 받으면 됨:
```bash
ollama pull llama3.2:3b    # 로컬 LLM (약 2GB)
ollama pull moondream      # 비전 이해 VLM (약 1.7GB)
```

## 두 가지 방식

### 방식 A — VLM 직접 (카메라 장면을 통째로 이해)
```bash
python3 llm_vision_judge.py --mode vlm --image 내사진.jpg
python3 llm_vision_judge.py --mode vlm --camera 0     # 웹캠 캡처 후 판단
```
- 장점: 자연어로 장면 전체를 유연하게 이해
- 단점: 느림(수십 초), 8GB에선 소형 VLM만

### 방식 B — YOLO 탐지 → LLM 판단 (추천)
```bash
python3 llm_vision_judge.py --mode yolo-llm --image 내사진.jpg
python3 llm_vision_judge.py --mode yolo-llm --camera 0
```
- 장점: YOLO가 빠르고 정확히 탐지(수십 ms) + LLM 판단 0.6초 → 거의 실시간
- 흐름: 카메라 → YOLO(물체+위치+크기) → 텍스트 요약 → LLM이 "전진/정지/회전" 판단

## 자율주행에 연결하기
방식 B의 LLM 판단(전진/정지/회전)을 모터 명령으로 연결하면
"보고 이해하고 판단해서 움직이는" 로봇이 된다. 단, LLM 판단은 느릴 수 있어
실시간 주행 루프에는 YOLO 조향(cv_drive.py)을 쓰고, LLM은 '상황 설명/고수준
판단'(예: "사람이 많으니 서행")에 쓰는 하이브리드를 권장.

## 8GB 메모리 팁
- LLM과 VLM을 동시에 올리면 메모리 빠듯 → 하나씩 사용 권장
- `ollama ps` 로 현재 로드된 모델/메모리 확인
- 모델 언로드: `ollama stop <model>`
- 전력: 배터리 운용 시 15W, 성능 필요시 MAXN(재부팅 후 sudo nvpmodel -m 0)
