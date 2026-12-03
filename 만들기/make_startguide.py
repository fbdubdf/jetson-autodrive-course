#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
'처음 시작하기' 가이드 이미지 생성.
 - 실제 캡처(cap_*.png) 위에 번호·화살표·강조박스로 '표식'을 그린다 (친절한 안내).
 - 플래시/첫부팅처럼 지금 캡처 불가한 화면은 '가짜 캡처' 대신 단계 다이어그램으로.
출력: ../그림/start_*.png
"""
from PIL import Image, ImageDraw, ImageFont
import math, os

import os
IMG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "그림")
FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
NAVY=(13,27,58); BLUE=(31,111,235); SKY=(80,170,255); GRAY=(90,96,105)
LIGHT=(240,244,255); WHITE=(255,255,255); RED=(220,50,50); GREEN=(30,170,70)
ORANGE=(240,150,20); YEL=(250,210,70); PURPLE=(140,90,200); TEAL=(20,160,160)

def F(s): return ImageFont.truetype(FB, s)
def C(w=1280,h=720,bg=WHITE): return Image.new("RGB",(w,h),bg)
def t(d,xy,s,f,fill,a="mm"): d.text(xy,s,font=f,fill=fill,anchor=a)
def box(d,x1,y1,x2,y2,fill,ol=None,w=3,r=16): d.rounded_rectangle([x1,y1,x2,y2],radius=r,fill=fill,outline=ol,width=w)
def arr(d,p1,p2,fill,w=6,hd=18):
    d.line([p1,p2],fill=fill,width=w)
    a=math.atan2(p2[1]-p1[1],p2[0]-p1[0])
    for s in(-1,1): d.line([p2,(p2[0]-hd*math.cos(a-s*0.5),p2[1]-hd*math.sin(a-s*0.5))],fill=fill,width=w)
def save(im,n): im.save(f"{IMG}/{n}.png"); print("저장",n)

def badge(d, xy, num, c=RED, r=22):
    """번호 원형 뱃지"""
    x,y=xy
    d.ellipse([x-r,y-r,x+r,y+r], fill=c, outline=WHITE, width=3)
    t(d,(x,y),str(num),F(26),WHITE)

def fit_on_canvas(cap_path, cw, ch, top=120):
    """캡처를 캔버스에 비율유지로 올리고 (붙인위치,스케일) 반환."""
    im=C(cw,ch,LIGHT); d=ImageDraw.Draw(im)
    if not os.path.exists(cap_path): return im,d,0,0,1.0
    cap=Image.open(cap_path).convert("RGB")
    maxw, maxh = cw-120, ch-top-60
    sc=min(maxw/cap.width, maxh/cap.height)
    nw,nh=int(cap.width*sc),int(cap.height*sc)
    ox,oy=(cw-nw)//2, top+10
    # 테두리
    bordered=Image.new("RGB",(nw+8,nh+8),NAVY); bordered.paste(cap.resize((nw,nh)),(4,4))
    im.paste(bordered,(ox-4,oy-4))
    return im,d,ox,oy,sc

# =====================================================================
# 0) 전체 로드맵: 개봉 → 플래시 → 첫부팅 → 네트워크 → 결선 → 검증
# =====================================================================
def start_roadmap():
    im=C(bg=WHITE); d=ImageDraw.Draw(im)
    t(d,(640,52),"처음 시작하기 — 전체 순서 (박스 개봉부터 첫 주행까지)",F(36),NAVY)
    steps=[("1","개봉·준비물","Jetson/카메라/\nNVMe/전원 확인",GRAY),
           ("2","JetPack 플래시","SDK Manager로\nSSD에 OS 설치",PURPLE),
           ("3","첫 부팅 설정","사용자·언어·\n와이파이(OOBE)",BLUE),
           ("4","네트워크 연결","유선랜 또는 WiFi\n(인터넷 필수)",TEAL),
           ("5","개발환경 설치","00-전체설치.sh\n(한글·CUDA·YOLO)",GREEN),
           ("6","결선·검증","L298N·웹캠 연결\n90-하드웨어검증",ORANGE)]
    x=40; y=250
    for n,ti,ds,c in steps:
        box(d,x,y,x+185,y+200,c,NAVY,3,16)
        badge(d,(x+30,y+32),n,WHITE if False else NAVY) if False else None
        t(d,(x+92,y+42),n,F(44),WHITE); t(d,(x+92,y+95),ti,F(21),WHITE)
        for j,ln in enumerate(ds.split("\n")): t(d,(x+92,y+135+j*26),ln,F(16),WHITE)
        if n!="6": arr(d,(x+185,y+100),(x+203,y+100),NAVY,6,14)
        x+=203
    box(d,120,500,1160,560,(225,255,235),GREEN,3,12)
    t(d,(640,530),"5~6단계는 이 패키지가 자동화 — 바탕화면 아이콘을 '순서대로' 누르면 됩니다",F(21),(20,110,50))
    box(d,120,580,1160,648,(255,240,200),ORANGE,3,10)
    t(d,(640,603),"⚠ 1~4단계(플래시·첫부팅·네트워크)는 사람이 직접 하는 '처음 1회' 과정",F(20),(150,80,0))
    t(d,(640,630),"이후 재사용 때는 5~6단계만 반복하면 됩니다",F(18),GRAY)
    save(im,"start_roadmap")

# =====================================================================
# 1) 개봉·준비물 체크리스트
# =====================================================================
def start_unboxing():
    im=C(bg=LIGHT); d=ImageDraw.Draw(im)
    t(d,(640,52),"1단계. 개봉 & 준비물 체크리스트",F(38),NAVY)
    left=[("Jetson Orin Nano 개발키트","로봇의 두뇌(보드+방열판)"),
          ("NVMe SSD (M.2)","OS 설치용 — 보드 밑면 슬롯에 장착"),
          ("USB-C 전원 어댑터","PD 지원 권장(부족하면 리부팅)"),
          ("USB 또는 CSI 카메라","로봇의 눈")]
    right=[("L298N 모터 드라이버","모터 제어(이 수업 표준)"),
           ("DC 기어모터 2 + 바퀴 2 + 캐스터","차동구동 바퀴"),
           ("모터용 배터리(별도!)","7.4V↑ (Orin 전원과 분리)"),
           ("점퍼선 다수 / 우분투 PC","배선 / 플래시용 host")]
    def col(items,x0):
        y=170
        for name,desc in items:
            box(d,x0,y,x0+34,y+34,WHITE,GREEN,3,6)
            d.line([(x0+7,y+18),(x0+15,y+27)],fill=GREEN,width=4); d.line([(x0+15,y+27),(x0+28,y+8)],fill=GREEN,width=4)
            t(d,(x0+50,y+8),name,F(23),NAVY,"lm")
            t(d,(x0+50,y+38),desc,F(18),GRAY,"lm"); y+=92
    col(left,70); col(right,660)
    box(d,70,620,1210,688,(255,240,200),ORANGE,3,10)
    t(d,(640,654),"※ 가장 중요: 모터 배터리는 반드시 '별도'. Orin 전원에서 모터를 끌면 보드가 리부팅/손상",F(19),(150,80,0))
    save(im,"start_unboxing")

# =====================================================================
# 2) JetPack 플래시 (SDK Manager) — 메뉴 경로 표식 다이어그램
# =====================================================================
def start_flash():
    im=C(bg=WHITE); d=ImageDraw.Draw(im)
    t(d,(640,50),"2단계. JetPack 7.2 플래시 (우분투 PC의 SDK Manager)",F(34),NAVY)
    # SDK Manager 창 모사(가짜 캡처 아님 — 단계 안내용 모형)
    box(d,80,110,1200,600,LIGHT,NAVY,3,14)
    box(d,80,110,1200,160,NAVY,None,0,14); t(d,(640,135),"NVIDIA SDK Manager (host PC에서 실행)",F(24),WHITE)
    rows=[("STEP 01","Development Environment","Product: Jetson / Target: Jetson Orin Nano / JetPack 7.2 선택"),
          ("STEP 02","Details and License","Target Components 체크 → 약관 동의 → Continue"),
          ("STEP 03","Setup Process","보드를 '복구모드'로: FC REC 핀 점퍼 후 USB-C로 PC 연결"),
          ("STEP 04","Flash to NVMe SSD","저장장치=NVMe 선택 → Flash → 완료까지 대기"),
          ("STEP 05","첫 부팅","케이블 분리 후 Jetson 단독 부팅")]
    y=185
    for i,(st,ti,ds) in enumerate(rows,1):
        c=[PURPLE,BLUE,RED,GREEN,TEAL][i-1]
        box(d,110,y,250,y+70,c,NAVY,2,10); t(d,(180,y+35),st,F(22),WHITE)
        box(d,270,y,1170,y+70,WHITE,c,2,10)
        t(d,(290,y+22),ti,F(23),NAVY,"lm"); t(d,(290,y+50),ds,F(18),GRAY,"lm")
        badge(d,(130,y+10),i,c,16)
        y+=82
    box(d,80,615,1200,688,(255,240,200),ORANGE,3,10)
    t(d,(640,641),"복구모드 진입: 'FC REC' 와 'GND' 핀을 점퍼로 연결한 채 전원 → PC가 Jetson을 인식",F(19),(150,80,0))
    t(d,(640,668),"NVMe에 설치하면 microSD보다 빠르고 안정적 (JetPack 7.2 = Ubuntu 24.04 · CUDA 13.2)",F(17),GRAY)
    save(im,"start_flash_sdkm")

# =====================================================================
# 3) 첫 부팅 (Ubuntu OOBE) — 설정 순서 다이어그램
# =====================================================================
def start_firstboot():
    im=C(bg=LIGHT); d=ImageDraw.Draw(im)
    t(d,(640,52),"3단계. 첫 부팅 — Ubuntu 초기 설정(OOBE)",F(36),NAVY)
    cards=[("①","언어·키보드","Language: 한국어\nKeyboard: Korean",BLUE),
           ("②","Wi-Fi (선택)","네트워크 목록에서\n선택·비밀번호 입력",TEAL),
           ("③","시간대","Asia/Seoul",PURPLE),
           ("④","사용자 계정","이름/컴퓨터이름/\n비밀번호 생성",GREEN),
           ("⑤","로그인","바탕화면 진입",ORANGE)]
    x=55; y=180
    for n,ti,ds,c in cards:
        box(d,x,y,x+215,y+230,WHITE,c,3,16)
        box(d,x,y,x+215,y+58,c,None,0,16); t(d,(x+107,y+29),n+" "+ti,F(22),WHITE)
        for j,ln in enumerate(ds.split("\n")): t(d,(x+107,y+100+j*34),ln,F(20),NAVY)
        if n!="⑤": arr(d,(x+215,y+115),(x+233,y+115),NAVY,6,14)
        x+=233
    box(d,120,470,1160,540,(225,235,255),BLUE,3,12)
    t(d,(640,494),"계정 이름/비밀번호는 꼭 기억! 이후 sudo(관리자)와 SSH 접속에 사용됩니다",F(20),NAVY)
    t(d,(640,522),"컴퓨터 이름(hostname)은 영문 소문자로(예: jetson) 권장",F(17),GRAY)
    box(d,120,560,1160,650,(255,240,200),ORANGE,3,10)
    t(d,(640,588),"Wi-Fi를 첫 부팅에서 못 잡았어도 OK — 4단계에서 유선랜/WiFi로 다시 연결",F(19),(150,80,0))
    t(d,(640,620),"인터넷은 '개발환경 설치(5단계)'에서 반드시 필요합니다",F(18),GRAY)
    save(im,"start_firstboot")

# =====================================================================
# 4) 네트워크 연결 (유선/무선)
# =====================================================================
def start_network():
    im=C(bg=WHITE); d=ImageDraw.Draw(im)
    t(d,(640,52),"4단계. 네트워크 연결 (인터넷 필수)",F(38),NAVY)
    # 유선
    box(d,70,140,620,560,(225,255,235),GREEN,3,18)
    t(d,(345,180),"방법 A. 유선 랜(권장)",F(28),GREEN)
    for i,s in enumerate(["랜 케이블을 Jetson RJ45 포트에 꽂기","공유기/허브에 연결",
                          "대부분 자동 연결(DHCP)","우측 상단 네트워크 아이콘에서 확인"]):
        t(d,(100,250+i*55),"• "+s,F(21),NAVY,"lm")
    t(d,(345,500),"가장 간단하고 안정적",F(20),GRAY)
    # 무선
    box(d,660,140,1210,560,(225,235,255),BLUE,3,18)
    t(d,(935,180),"방법 B. Wi-Fi",F(28),BLUE)
    for i,s in enumerate(["우측 상단 ▾ → Wi-Fi 선택","네트워크 목록에서 공유기 선택",
                          "비밀번호 입력 → 연결","Settings→Wi-Fi 에서 상태 확인"]):
        t(d,(690,250+i*55),"• "+s,F(21),NAVY,"lm")
    t(d,(935,500),"랜 포트가 없거나 이동형일 때",F(20),GRAY)
    box(d,120,585,1160,660,(255,240,200),ORANGE,3,10)
    t(d,(640,610),"연결 확인:  터미널에서  ping -c3 8.8.8.8   (응답이 오면 인터넷 OK)",F(21),(150,80,0))
    t(d,(640,640),"인터넷이 안 되면 5단계(개발환경 설치)에서 다운로드가 실패합니다",F(18),GRAY)
    save(im,"start_network")

# =====================================================================
# 실제 캡처 + 표식: jetson-io PWM 메뉴
# =====================================================================
def mark_jetsonio():
    im,d,ox,oy,sc=fit_on_canvas(f"{IMG}/cap_jetsonio.png",1280,760,top=120)
    t(d,(640,52),"[실제 화면] 40핀 헤더 PWM 핀 확인 (L298N 속도제어)",F(32),NAVY)
    t(d,(640,92),"터미널:  sudo /opt/nvidia/jetson-io/config-by-function.py -l enabled",F(19),GRAY)
    # 캡처 안에서 pwm5(33), pwm7(32) 줄을 강조 (상대 좌표 추정)
    cap=Image.open(f"{IMG}/cap_jetsonio.png")
    # pwm5/pwm7 '지원' 영역 대략 상단, 'enabled' 영역 중단
    # 강조 박스: enabled 목록의 pwm5/pwm7 (캡처 중앙 하단부)
    bx=ox+int(cap.width*sc*0.03); by=oy+int(cap.height*sc*0.655)
    bw=int(cap.width*sc*0.40); bh=int(cap.height*sc*0.075)
    d.rectangle([bx,by,bx+bw,by+bh], outline=RED, width=4)
    arr(d,(bx+bw+90,by+bh//2),(bx+bw+6,by+bh//2),RED,6,16)
    t(d,(bx+bw+100,by+bh//2),"ENA=33, ENB=32 활성!",F(20),RED,"lm")
    box(d,90,700,1190,752,(255,240,200),ORANGE,3,10)
    t(d,(640,726),"pwm5(33)=ENA, pwm7(32)=ENB 가 'Enabled'에 보이면 L298N 속도제어 준비 완료",F(19),(150,80,0))
    save(im,"start_cap_jetsonio")

def mark_power():
    im,d,ox,oy,sc=fit_on_canvas(f"{IMG}/cap_power.png",1280,720,top=120)
    t(d,(640,52),"[실제 화면] 전력 모드 확인·최대화",F(34),NAVY)
    t(d,(640,92),"터미널:  sudo nvpmodel -q   /   최대성능:  sudo nvpmodel -m 0 && sudo jetson_clocks",F(18),GRAY)
    cap=Image.open(f"{IMG}/cap_power.png")
    bx=ox+int(cap.width*sc*0.03); by=oy+int(cap.height*sc*0.14)
    bw=int(cap.width*sc*0.45); bh=int(cap.height*sc*0.14)
    d.rectangle([bx,by,bx+bw,by+bh], outline=RED, width=4)
    arr(d,(bx+bw+90,by+bh//2),(bx+bw+6,by+bh//2),RED,6,16)
    t(d,(bx+bw+100,by+bh//2),"현재 전력모드",F(20),RED,"lm")
    box(d,90,660,1190,712,(225,255,235),GREEN,3,10)
    t(d,(640,686),"00-전체설치.sh 가 자동으로 MAXN(최대성능)으로 설정합니다",F(20),(20,110,50))
    save(im,"start_cap_power")

def mark_verify():
    im,d,ox,oy,sc=fit_on_canvas(f"{IMG}/cap_verify.png",1280,720,top=120)
    t(d,(640,52),"[실제 화면] 6단계. 하드웨어·환경 검증 결과",F(34),NAVY)
    t(d,(640,92),"바탕화면 '2-환경검증' 아이콘 또는:  python3 90-하드웨어검증.py",F(18),GRAY)
    cap=Image.open(f"{IMG}/cap_verify.png")
    bx=ox+int(cap.width*sc*0.02); by=oy+int(cap.height*sc*0.355)
    bw=int(cap.width*sc*0.33); bh=int(cap.height*sc*0.065)
    d.rectangle([bx,by,bx+bw,by+bh], outline=GREEN, width=5)
    arr(d,(bx+bw+120,by+bh//2),(bx+bw+6,by+bh//2),GREEN,6,16)
    t(d,(bx+bw+130,by+bh//2),"6개 전부 PASS!",F(22),GREEN,"lm")
    box(d,90,660,1190,712,(225,255,235),GREEN,3,10)
    t(d,(640,686),"PyTorch(GPU)·웹캠·YOLO·GPIO·L298N PWM 이 전부 PASS면 실습 준비 완료",F(19),(20,110,50))
    save(im,"start_cap_verify")

def mark_desktop():
    im,d,ox,oy,sc=fit_on_canvas(f"{IMG}/cap_desktop.png",1280,760,top=120)
    t(d,(640,52),"[실제 화면] 바탕화면 — 실행 순서 아이콘",F(34),NAVY)
    t(d,(640,92),"번호 순서대로(0→5) 더블클릭하면 설치부터 자율주행까지 진행됩니다",F(19),GRAY)
    box(d,90,700,1190,752,(225,235,255),BLUE,3,10)
    t(d,(640,726),"0-처음시작하기 → 1-전체설치 → 2-환경검증 → 3-YOLO웹캠 → 4-알고리즘주행 → 5-강화학습주행",F(18),NAVY)
    save(im,"start_cap_desktop")

if __name__=="__main__":
    start_roadmap(); start_unboxing(); start_flash(); start_firstboot(); start_network()
    mark_jetsonio(); mark_power(); mark_verify(); mark_desktop()
    print("처음 시작하기 이미지 생성 완료")
