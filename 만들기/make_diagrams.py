#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""강의자료용 다이어그램 생성 (PIL). 한글 Noto Sans CJK 사용."""
from PIL import Image, ImageDraw, ImageFont

import os
IMG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "그림")
FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

NAVY=(13,27,58); BLUE=(31,111,235); SKY=(80,170,255); GRAY=(90,96,105)
LIGHT=(240,244,255); WHITE=(255,255,255); RED=(220,50,50); GREEN=(30,170,70)
ORANGE=(240,150,20); YEL=(250,210,70); PURPLE=(140,90,200)

def F(size, bold=True):
    return ImageFont.truetype(FB if bold else FR, size)

def canvas(w=1280, h=720, bg=WHITE):
    return Image.new("RGB", (w, h), bg)

def ctext(d, xy, s, font, fill, anchor="mm"):
    d.text(xy, s, font=font, fill=fill, anchor=anchor)

def box(d, x1,y1,x2,y2, fill, outline=None, width=3, radius=18):
    d.rounded_rectangle([x1,y1,x2,y2], radius=radius, fill=fill, outline=outline, width=width)

def arrow(d, p1, p2, fill, width=6, head=16):
    import math
    d.line([p1,p2], fill=fill, width=width)
    a=math.atan2(p2[1]-p1[1], p2[0]-p1[0])
    for s in (-1,1):
        d.line([p2,(p2[0]-head*math.cos(a-s*0.5), p2[1]-head*math.sin(a-s*0.5))], fill=fill, width=width)

def save(img, name):
    img.save(f"{IMG}/{name}.png"); print("저장", name)


# ── 1) L298N ↔ Jetson 배선도 ──────────────────────────────────────────
def diag_wiring():
    im=canvas(bg=LIGHT); d=ImageDraw.Draw(im)
    ctext(d,(640,50),"L298N ↔ Jetson Orin Nano 배선도", F(44), NAVY)
    # Jetson 박스
    box(d,80,140,520,620, WHITE, NAVY, 4)
    ctext(d,(300,180),"Jetson Orin Nano", F(32), NAVY)
    ctext(d,(300,220),"(40핀 헤더)", F(24), GRAY)
    pins=[("33","ENA (PWM)"),("35","IN1"),("37","IN2"),
          ("32","ENB (PWM)"),("36","IN3"),("38","IN4"),("6","GND (공통)")]
    y=270
    for pin,label in pins:
        box(d,110,y,180,y+42, SKY, NAVY, 2, 10)
        ctext(d,(145,y+21),pin, F(26), NAVY)
        ctext(d,(210,y+21),label, F(24), GRAY, "lm")
        y+=48
    # L298N 박스
    box(d,760,140,1200,620, WHITE, RED, 4)
    ctext(d,(980,180),"L298N 모터 드라이버", F(32), RED)
    rpins=[("ENA","좌 속도"),("IN1",""),("IN2",""),
           ("ENB","우 속도"),("IN3",""),("IN4",""),("GND","")]
    y=270
    for pin,label in rpins:
        box(d,820,y,900,y+42, YEL, RED, 2, 10)
        ctext(d,(860,y+21),pin, F(24), NAVY)
        if label: ctext(d,(930,y+21),label, F(22), GRAY, "lm")
        y+=48
    # 연결선
    y1,y2=291,291
    for i in range(7):
        arrow(d,(180,y1),(820,y2), BLUE if i!=6 else GRAY, 3, 10)
        y1+=48; y2+=48
    # 전원 경고
    box(d,80,640,1200,700, (255,240,200), ORANGE, 3, 12)
    ctext(d,(640,670),"⚡ 모터 전원(VM)=7.4V↑ 별도배터리(권장 12V)  ·  공통 GND 필수  ·  ENA/ENB 점퍼 제거", F(22), (150,80,0))
    save(im,"diag_wiring")


# ── 2) 차동구동 원리 ──────────────────────────────────────────────────
def diag_diffdrive():
    im=canvas(bg=WHITE); d=ImageDraw.Draw(im)
    ctext(d,(640,50),"2륜 차동구동(Differential Drive) 원리", F(42), NAVY)
    cases=[("전진","좌=우 (같은 속도)",GREEN,(0,-1)),
           ("좌회전","좌<우",ORANGE,(-1,0)),
           ("우회전","좌>우",BLUE,(1,0)),
           ("제자리회전","좌=-우 (반대)",PURPLE,None)]
    x=160
    for name,desc,col,_ in cases:
        cx=x; cy=330
        box(d,cx-90,cy-120,cx+90,cy+120, LIGHT, col, 3, 16)   # 차체
        for wx in (cx-70,cx+70):   # 바퀴
            d.rounded_rectangle([wx-18,cy-70,wx+18,cy+70], radius=8, fill=col)
        ctext(d,(cx,cy-170),name, F(34), col)
        ctext(d,(cx,cy+165),desc, F(22), GRAY)
        if name=="전진": arrow(d,(cx,cy),(cx,cy-90),WHITE,0); arrow(d,(cx,cy+40),(cx,cy-60),col,6,14)
        x+=300
    ctext(d,(640,560),"좌·우 바퀴 속도 차이로 방향을 만든다 → v(전진), w(회전)", F(28), NAVY)
    ctext(d,(640,610),"뒤 캐스터 바퀴는 균형만 잡고 구동 안 함", F(24), GRAY)
    save(im,"diag_diffdrive")


# ── 3) 컴퓨터비전 주행 흐름 ───────────────────────────────────────────
def diag_cv_flow():
    im=canvas(bg=LIGHT); d=ImageDraw.Draw(im)
    ctext(d,(640,50),"컴퓨터비전 자율주행 흐름", F(44), NAVY)
    steps=[("웹캠","영상 입력",SKY),("YOLO","객체 탐지",BLUE),
           ("판단","err_x / area",PURPLE),("제어","v, w 계산",ORANGE),
           ("모터","L298N 구동",GREEN)]
    x=90
    for i,(t,s,c) in enumerate(steps):
        box(d,x,300,x+190,440, c, NAVY, 3, 16)
        ctext(d,(x+95,350),t, F(34), WHITE)
        ctext(d,(x+95,400),s, F(22), WHITE)
        if i<4: arrow(d,(x+190,370),(x+230,370), NAVY, 6, 16)
        x+=235
    ctext(d,(640,520),"대상이 왼쪽 → 왼쪽으로, 오른쪽 → 오른쪽으로 (추종)", F(26), NAVY)
    ctext(d,(640,565),"또는 반대로 피하면 → 장애물 회피", F(26), RED)
    save(im,"diag_cv_flow")


# ── 4) sim-to-real 파이프라인 ─────────────────────────────────────────
def diag_sim2real():
    im=canvas(bg=WHITE); d=ImageDraw.Draw(im)
    ctext(d,(640,50),"Sim-to-Real: 시뮬레이션 → 실로봇", F(42), NAVY)
    box(d,80,160,580,520, (225,235,255), BLUE, 4, 20)
    ctext(d,(330,200),"① GPU 컴퓨터: Isaac Lab 시뮬레이션", F(30), BLUE)
    for i,t in enumerate(["가상 로봇 수천 대 동시 학습","벽 근접=처벌, 열린곳 전진=보상",
                          "강화학습(PPO)으로 정책 훈련","정책을 .pt 파일로 내보내기"]):
        ctext(d,(330,260+i*55),"• "+t, F(24), NAVY, "mm")
    box(d,700,160,1200,520, (225,255,235), GREEN, 4, 20)
    ctext(d,(950,200),"② Jetson: 실제 로봇 추론", F(30), GREEN)
    for i,t in enumerate(["학습된 정책(.pt) 불러오기","웹캠 관측 → 정책 입력",
                          "정책 출력 → 모터 명령","실제 주행 (벽 회피)"]):
        ctext(d,(950,260+i*55),"• "+t, F(24), NAVY, "mm")
    arrow(d,(580,340),(700,340), ORANGE, 8, 22)
    ctext(d,(640,370),"정책\n이식", F(22), ORANGE)
    ctext(d,(640,580),"핵심: 시뮬과 실로봇의 '관측'을 같은 의미로 맞춰야 한다", F(26), NAVY)
    ctext(d,(640,625),"[전방·좌·우 열림 정도] ← Isaac 거리센서 ≈ 웹캠 YOLO 근사", F(23), GRAY)
    save(im,"diag_sim2real")


# ── 5) 강화학습 보상 개념 ─────────────────────────────────────────────
def diag_reward():
    im=canvas(bg=LIGHT); d=ImageDraw.Draw(im)
    ctext(d,(640,50),"강화학습 보상 설계 (회피 주행)", F(42), NAVY)
    # 좋은 행동
    box(d,80,160,620,560, (230,255,235), GREEN, 4, 20)
    ctext(d,(350,205),"보상 (+)", F(36), GREEN)
    for i,t in enumerate(["전방이 열려 있고 전진하면 +","목표 쪽으로 나아가면 +","계속 움직이면 +"]):
        ctext(d,(350,280+i*70),t, F(27), NAVY, "mm")
    # 나쁜 행동
    box(d,660,160,1200,560, (255,232,232), RED, 4, 20)
    ctext(d,(930,205),"처벌 (−)", F(36), RED)
    for i,t in enumerate(["벽/장애물에 가까워지면 −","코앞에서 충돌하면 −−","가만히 멈춰 있으면 −"]):
        ctext(d,(930,280+i*70),t, F(27), NAVY, "mm")
    ctext(d,(640,610),"로봇은 '보상을 최대화'하도록 스스로 학습 → 벽을 피해 열린 길로 주행", F(25), NAVY)
    save(im,"diag_reward")


# ── 6) 전체 시스템 구성도 ─────────────────────────────────────────────
def diag_system():
    im=canvas(bg=WHITE); d=ImageDraw.Draw(im)
    ctext(d,(640,50),"전체 시스템 구성", F(44), NAVY)
    comps=[(300,250,"웹캠",SKY),(640,250,"Jetson\nOrin Nano",BLUE),(980,250,"L298N",ORANGE),
           (980,480,"DC 모터 ×2",GREEN),(300,480,"배터리 12V",RED)]
    for x,y,t,c in comps:
        box(d,x-110,y-70,x+110,y+70, c, NAVY, 3, 18)
        ctext(d,(x,y),t, F(30), WHITE)
    arrow(d,(410,250),(530,250), NAVY,6,16)   # 웹캠->jetson
    arrow(d,(750,250),(870,250), NAVY,6,16)    # jetson->l298n
    arrow(d,(980,320),(980,410), NAVY,6,16)    # l298n->모터
    arrow(d,(410,480),(870,480), RED,6,16)     # 배터리->모터전원
    ctext(d,(640,290),"USB", F(20), GRAY); ctext(d,(860,290),"GPIO", F(20), GRAY)
    ctext(d,(640,620),"웹캠으로 보고 → Jetson이 판단 → L298N이 모터를 돌린다", F(28), NAVY)
    save(im,"diag_system")


if __name__ == "__main__":
    diag_wiring(); diag_diffdrive(); diag_cv_flow()
    diag_sim2real(); diag_reward(); diag_system()
    print("다이어그램 생성 완료")
