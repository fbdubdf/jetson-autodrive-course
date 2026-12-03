#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_diagrams_rl.py — 설명 PPTX용 다이어그램 2종 생성 → 검증/*.png"""
import os, sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE)
sys.path.insert(0, HERE)
from obstacle_obs import make_obs, confidence_from_obs, N_COLS
OUT=os.path.join(ROOT,"검증"); os.makedirs(OUT, exist_ok=True)
FB="/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
NAVY=(13,27,58); BLUE=(31,111,235); SKY=(80,170,255); GRAY=(90,96,105)
WHITE=(255,255,255); GREEN=(30,170,70); ORANGE=(240,150,20); RED=(220,50,50); LIGHT=(240,244,255)
def F(s): return ImageFont.truetype(FB,s)
def t(d,xy,s,f,fill,a="mm"): d.text(xy,s,font=f,fill=fill,anchor=a)
def box(d,x1,y1,x2,y2,fill,ol=None,w=3,r=14): d.rounded_rectangle([x1,y1,x2,y2],radius=r,fill=fill,outline=ol,width=w)

# ── obs 설계 다이어그램 ──
def obs_diagram():
    im=Image.new("RGB",(1000,760),LIGHT); d=ImageDraw.Draw(im)
    t(d,(500,44),"카메라 기반 관측(obs) — 전방 5구역 점유도",F(30),NAVY)
    # 카메라 화면 모형 + 하단 ROI 5열
    box(d,120,100,880,470,WHITE,NAVY,3,10); t(d,(500,125),"웹캠 화면",F(20),GRAY)
    y0=330
    d.line([(120,y0),(880,y0)],fill=ORANGE,width=3); t(d,(500,y0-18),"↓ 하단 ROI(여기만 분석)",F(16),ORANGE)
    cols=["L2","L1","C","R1","R2"]; occ=[0.1,0.2,0.9,0.3,0.1]
    cw=(880-120)/5
    for i in range(5):
        x1=120+i*cw; x2=x1+cw
        shade=int(255-occ[i]*180)
        d.rectangle([x1,y0,x2,470],fill=(255,shade,shade),outline=NAVY,width=2)
        t(d,((x1+x2)/2,400),cols[i],F(22),NAVY); t(d,((x1+x2)/2,440),f"{occ[i]:.1f}",F(18),RED if occ[i]>0.5 else GREEN)
    # obs 벡터 박스
    box(d,120,500,880,620,WHITE,BLUE,3,12)
    t(d,(500,525),"obs(9) = 점유도[5] + 최청정방향 + 정면열림도 + 임박도 + 직전조향",F(19),NAVY)
    o=make_obs(occ,0.0)
    t(d,(500,565),f"→ clear_dir={o[5]:+.2f}  front={o[6]:.2f}  margin={o[7]:.2f}  confidence={confidence_from_obs(o):.2f}",F(18),BLUE)
    t(d,(500,597),"정면(C)이 막힘 → 느리게, 양옆으로 회피 판단",F(16),GRAY)
    box(d,120,645,880,715,(225,255,235),GREEN,3,10)
    t(d,(500,680),"실로봇(웹캠)과 시뮬(레이캐스트)이 '같은 obs'를 쓴다 → 정책 그대로 이식",F(18),(20,110,50))
    im.save(f"{OUT}/obs_diagram.png"); print("저장 obs_diagram")

# ── 확신도→속도 곡선 ──
def conf_speed():
    im=Image.new("RGB",(1000,720),WHITE); d=ImageDraw.Draw(im)
    t(d,(500,44),"확신도 → 전진 속도(PWM) 매핑 — '확실할수록 빠르게'",F(28),NAVY)
    # 축
    ox,oy,ww,hh=140,600,720,440
    d.line([(ox,oy),(ox+ww,oy)],fill=NAVY,width=3)   # x
    d.line([(ox,oy),(ox,oy-hh)],fill=NAVY,width=3)   # y
    t(d,(ox+ww/2,oy+40),"확신도 (0=애매/위험  →  1=명확/안전)",F(20),GRAY)
    d.text((ox-120,oy-hh/2),"기본 속도(PWM)",font=F(20),fill=GRAY)
    v_min,v_max,gamma=0.18,0.6,1.3
    pts=[]
    for i in range(101):
        conf=i/100
        v=v_min+(v_max-v_min)*(conf**gamma)
        x=ox+conf*ww; yv=oy-(v/v_max)*hh*0.9
        pts.append((x,yv))
    d.line(pts,fill=BLUE,width=5)
    # 포인트 표식
    for conf,lab,col in [(0.80,"완전개방",GREEN),(0.48,"한쪽열림",ORANGE),(0.24,"정면막힘",RED),(0.05,"코앞",RED)]:
        v=v_min+(v_max-v_min)*(conf**gamma)
        x=ox+conf*ww; yv=oy-(v/v_max)*hh*0.9
        d.ellipse([x-7,yv-7,x+7,yv+7],fill=col,outline=WHITE,width=2)
        t(d,(x,yv-28),f"{lab}\n{v:.2f}",F(15),col)
    box(d,140,120,860,185,(225,235,255),BLUE,2,10)
    t(d,(500,153),"base_v = v_min + (v_max − v_min) × 확신도^γ   (γ=1.3)",F(20),NAVY)
    im.save(f"{OUT}/conf_speed.png"); print("저장 conf_speed")

if __name__=="__main__":
    obs_diagram(); conf_speed(); print("완료")
