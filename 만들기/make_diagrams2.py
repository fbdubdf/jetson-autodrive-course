#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""강의자료 추가 다이어그램 (실제 작업물 기반). 기존 make_diagrams.py 보완."""
from PIL import Image, ImageDraw, ImageFont

import os
IMG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "그림")
FB="/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
NAVY=(13,27,58); BLUE=(31,111,235); SKY=(80,170,255); GRAY=(90,96,105)
LIGHT=(240,244,255); WHITE=(255,255,255); RED=(220,50,50); GREEN=(30,170,70)
ORANGE=(240,150,20); YEL=(250,210,70); PURPLE=(140,90,200); TEAL=(20,160,160)

def F(s): return ImageFont.truetype(FB,s)
def C(w=1280,h=720,bg=WHITE): return Image.new("RGB",(w,h),bg)
def t(d,xy,s,f,fill,a="mm"): d.text(xy,s,font=f,fill=fill,anchor=a)
def box(d,x1,y1,x2,y2,fill,ol=None,w=3,r=16): d.rounded_rectangle([x1,y1,x2,y2],radius=r,fill=fill,outline=ol,width=w)
def arr(d,p1,p2,fill,w=6,hd=16):
    import math; d.line([p1,p2],fill=fill,width=w)
    a=math.atan2(p2[1]-p1[1],p2[0]-p1[0])
    for s in(-1,1): d.line([p2,(p2[0]-hd*math.cos(a-s*0.5),p2[1]-hd*math.sin(a-s*0.5))],fill=fill,width=w)
def save(im,n): im.save(f"{IMG}/{n}.png"); print("저장",n)

# ── TB6612FNG 배선도 (권장 드라이버) ──────────────────────────────────
def tb6612_wiring():
    im=C(bg=LIGHT); d=ImageDraw.Draw(im)
    t(d,(640,46),"TB6612FNG ↔ Jetson Orin Nano 배선도 (권장)",F(40),NAVY)
    box(d,70,130,500,650,WHITE,NAVY,4); t(d,(285,170),"Jetson Orin Nano",F(30),NAVY); t(d,(285,206),"(40핀 헤더)",F(22),GRAY)
    pins=[("1","VCC (3.3V 로직)"),("6","GND (공통접지)"),("29","STBY (HIGH=동작)"),
          ("33","PWMA (좌속도)"),("35","AIN1 (좌방향1)"),("37","AIN2 (좌방향2)"),
          ("32","PWMB (우속도)"),("36","BIN1 (우방향1)"),("38","BIN2 (우방향2)")]
    y=245
    for pin,lab in pins:
        box(d,100,y,168,y+38,SKY,NAVY,2,8); t(d,(134,y+19),pin,F(22),NAVY)
        t(d,(185,y+19),lab,F(21),GRAY,"lm"); y+=44
    box(d,760,130,1210,650,WHITE,GREEN,4); t(d,(985,170),"TB6612FNG 드라이버",F(30),GREEN)
    rp=["VCC","GND","STBY","PWMA","AIN1","AIN2","PWMB","BIN1","BIN2"]
    y=245
    for p in rp:
        box(d,800,y,884,y+38,YEL,GREEN,2,8); t(d,(842,y+19),p,F(21),NAVY); y+=44
    y1=264; y2=264
    for i in range(9):
        col=GRAY if rp[i] in("VCC","GND") else BLUE
        arr(d,(168,y1),(800,y2),col,2,9); y1+=44; y2+=44
    box(d,70,662,1210,712,(255,240,200),ORANGE,3,10)
    t(d,(640,687),"VM=별도 모터배터리(+)  ·  A01/A02=좌모터  B01/B02=우모터  ·  STBY를 꼭 HIGH로!",F(20),(150,80,0))
    save(im,"diag_tb6612")

# ── NVMe + JetPack7 플래시 흐름 ───────────────────────────────────────
def flash_flow():
    im=C(bg=WHITE); d=ImageDraw.Draw(im)
    t(d,(640,46),"처음 1회: NVMe SSD에 JetPack 7.2 설치하기",F(38),NAVY)
    steps=[("①","우분투 PC 준비","SDK Manager 설치\n(host PC)",SKY),
           ("②","Jetson 복구모드","리커버리 점퍼\n+ USB-C 연결",BLUE),
           ("③","SDK Manager","JetPack 7.2 선택\nNVMe SSD에 플래시",PURPLE),
           ("④","부팅","Ubuntu 24.04\nL4T R39.2",TEAL),
           ("⑤","setup-jetson.sh","CUDA·PyTorch·YOLO\n자동 설치",GREEN)]
    x=50
    for n,ti,ds,c in steps:
        box(d,x,250,x+210,470,c,NAVY,3,16)
        t(d,(x+105,290),n,F(40),WHITE); t(d,(x+105,345),ti,F(23),WHITE)
        for j,ln in enumerate(ds.split("\n")): t(d,(x+105,392+j*28),ln,F(18),WHITE)
        if n!="⑤": arr(d,(x+210,360),(x+244,360),NAVY,6,15)
        x+=244
    t(d,(640,540),"JetPack 7.2 = L4T R39.2 · Ubuntu 24.04 · CUDA 13.2 · Python 3.12",F(24),NAVY)
    t(d,(640,585),"NVMe SSD에 설치하면 microSD보다 빠르고 안정적",F(22),GRAY)
    box(d,230,620,1050,678,(255,240,200),ORANGE,3,10)
    t(d,(640,649),"⚠ 이 과정은 '처음 1회'만. 이후엔 setup-jetson.sh 로 소프트웨어만 설치",F(20),(150,80,0))
    save(im,"diag_flash")

# ── 두 컴퓨터 역할 분담 (GPU 컴퓨터 / Jetson) ───────────────────────────────
def two_computers():
    im=C(bg=LIGHT); d=ImageDraw.Draw(im)
    t(d,(640,46),"왜 컴퓨터 2대로 나누나? (학습 vs 추론)",F(38),NAVY)
    box(d,70,150,610,560,(225,235,255),BLUE,4,20)
    t(d,(340,195),"학습용 GPU 컴퓨터",F(30),BLUE)
    t(d,(340,245),"🏋️ 학습 담당",F(30),NAVY)
    for i,x in enumerate(["Isaac Lab 시뮬레이션","가상 로봇 수천 대 동시 훈련",
                          "강화학습(PPO)으로 정책 생성","무겁고 전력 많이 씀"]):
        t(d,(340,305+i*52),"• "+x,F(22),GRAY,"mm")
    box(d,670,150,1210,560,(225,255,235),GREEN,4,20)
    t(d,(940,195),"Jetson Orin Nano (로봇)",F(30),GREEN)
    t(d,(940,245),"🤖 추론(실행) 담당",F(30),NAVY)
    for i,x in enumerate(["학습된 policy.onnx 실행","카메라→판단→모터(실시간)",
                          "작고 저전력(로봇 탑재)","학습은 못 함, 추론은 잘함"]):
        t(d,(940,305+i*52),"• "+x,F(22),GRAY,"mm")
    arr(d,(610,355),(670,355),ORANGE,9,24)
    t(d,(640,320),"policy.onnx",F(19),ORANGE)
    t(d,(640,600),"학습(무거움)은 GPU 컴퓨터가, 실제 주행(가벼움)은 Orin이 담당한다",F(24),NAVY)
    save(im,"diag_two_computers")

# ── STEP 0~5 실습 로드맵 ──────────────────────────────────────────────
def step_roadmap():
    im=C(bg=WHITE); d=ImageDraw.Draw(im)
    t(d,(640,46),"단계별 실습 로드맵 (STEP 0 → 5)",F(40),NAVY)
    steps=[("0","핀맵 확인","배선·GPIO 점검",GRAY),
           ("1","GPIO 블링크","핀 신호 테스트",SKY),
           ("2","모터 구동","바퀴 공중 테스트",BLUE),
           ("3","카메라","웹캠 캡처",TEAL),
           ("4","YOLO 탐지","물체 인식(CUDA)",PURPLE),
           ("5","통합 주행","비전→모터",GREEN)]
    y=150
    for n,ti,ds,c in steps:
        box(d,120,y,220,y+80,c,NAVY,3,14); t(d,(170,y+40),"STEP "+n,F(26),WHITE)
        box(d,250,y,760,y+80,LIGHT,c,2,12)
        t(d,(270,y+28),ti,F(27),NAVY,"lm"); t(d,(270,y+58),ds,F(20),GRAY,"lm")
        t(d,(900,y+40),f"python3 step{n}_...py",F(20),c,"lm")
        if n!="5": arr(d,(170,y+80),(170,y+88),NAVY,5,0); d.line([(170,y+80),(170,y+90)],fill=NAVY,width=4)
        y+=92
    save(im,"diag_steps")

# ── 상세 전체 시스템 구성도 ───────────────────────────────────────────
def system_detail():
    im=C(bg=WHITE); d=ImageDraw.Draw(im)
    t(d,(640,42),"전체 시스템 구성도 (상세)",F(40),NAVY)
    # 로봇 내부
    box(d,60,110,760,660,(248,250,255),BLUE,3,20); t(d,(410,140),"🤖 로봇 (Jetson Orin Nano)",F(26),BLUE)
    def nd(x,y,w,txt,c): box(d,x,y,x+w,y+70,c,NAVY,2,12); 
    items=[(100,190,"카메라(USB/CSI)",SKY),(100,290,"Jetson Orin Nano\n(AI 두뇌)",BLUE),
           (100,420,"TB6612FNG\n드라이버",GREEN),(100,540,"좌·우 DC 모터",TEAL)]
    for x,y,txt,c in items:
        box(d,x,y,x+280,y+80,c,NAVY,2,12)
        for j,ln in enumerate(txt.split("\n")): t(d,(x+140,y+(40 if "\n" not in txt else 28)+j*26),ln,F(21),WHITE)
    arr(d,(240,270),(240,290),NAVY,5,12)
    arr(d,(240,370),(240,420),NAVY,5,12); arr(d,(240,500),(240,540),NAVY,5,12)
    # 전원
    box(d,460,420,710,500,RED,NAVY,2,12); t(d,(585,460),"모터 배터리\n(별도, 7.4V↑)".split("\n")[0],F(20),WHITE,"mm")
    t(d,(585,478),"(별도, 7.4V↑)",F(18),WHITE)
    arr(d,(460,460),(382,460),RED,5,12)
    t(d,(600,540),"공통 GND 필수",F(18),RED)
    # GPU 컴퓨터 외부
    box(d,820,180,1220,420,(225,235,255),PURPLE,3,18); t(d,(1020,215),"GPU 컴퓨터",F(26),PURPLE)
    t(d,(1020,265),"Isaac Lab 학습",F(22),NAVY); t(d,(1020,305),"↓",F(30),GRAY); t(d,(1020,345),"policy.onnx 생성",F(22),NAVY)
    arr(d,(1020,420),(1020,470),ORANGE,6,16); arr(d,(900,490),(760,440),ORANGE,6,16)
    box(d,820,470,1220,540,ORANGE,NAVY,2,12); t(d,(1020,505),"scp 로 로봇에 복사",F(21),WHITE)
    t(d,(1020,600),"학습은 GPU 컴퓨터,",F(22),NAVY,"mm"); t(d,(1020,628),"주행은 로봇",F(22),NAVY)
    save(im,"diag_system_detail")

if __name__=="__main__":
    tb6612_wiring(); flash_flow(); two_computers(); step_roadmap(); system_detail()
    print("추가 다이어그램 완료")
