#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""plot_curve.py — 학습곡선(보상, 무충돌율) 그림 생성 → 검증/learning_curve.png"""
import os, sys, csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
CSV = os.path.join(ROOT, "로그", "progress.csv")
OUT = os.path.join(ROOT, "검증", "learning_curve.png")
os.makedirs(os.path.dirname(OUT), exist_ok=True)

# 한글 폰트
for fp in ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
           "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"]:
    if os.path.exists(fp):
        font_manager.fontManager.addfont(fp)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=fp).get_name()
        break
plt.rcParams["axes.unicode_minus"] = False

ts, rew, succ, stage = [], [], [], []
with open(CSV) as f:
    for row in csv.DictReader(f):
        ts.append(int(row["timesteps"])); rew.append(float(row["ep_rew_mean"]))
        succ.append(float(row["no_collision_rate"])); stage.append(int(row["stage"]))

fig, ax1 = plt.subplots(figsize=(11, 6))
ax1.plot(ts, rew, color="#1f6feb", lw=2, label="평균 보상")
ax1.set_xlabel("학습 스텝(timesteps)"); ax1.set_ylabel("평균 에피소드 보상", color="#1f6feb")
ax1.tick_params(axis="y", labelcolor="#1f6feb")
ax2 = ax1.twinx()
ax2.plot(ts, succ, color="#1eaa46", lw=2, ls="--", label="무충돌율")
ax2.set_ylabel("무충돌율(성공률)", color="#1eaa46"); ax2.set_ylim(0, 1.02)
ax2.tick_params(axis="y", labelcolor="#1eaa46")
# 스테이지 경계 표시
prev = None
for i, s in enumerate(stage):
    if s != prev:
        ax1.axvline(ts[i], color="#cccccc", ls=":", lw=1)
        ax1.text(ts[i], max(rew) * 0.98, f"STAGE {s}", fontsize=9, color="#888")
        prev = s
plt.title("장애물 회피 RL 정책 학습곡선 (보상↑ · 무충돌율↑)")
fig.tight_layout()
plt.savefig(OUT, dpi=110)
print("저장:", OUT, f"({len(ts)} points, 최종 보상={rew[-1]:.1f}, 무충돌율={succ[-1]:.2f})")
