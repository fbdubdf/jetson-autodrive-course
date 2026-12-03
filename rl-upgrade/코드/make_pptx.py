#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_pptx.py — '강화학습 개선판' 설명 PPTX 생성 (구체적 수치/그림 포함).
학습 로그(progress.csv)·평가(eval_summary.json)·학습곡선(learning_curve.png)을
읽어 실제 수치로 채운다. 출력: 설명자료/강화학습_개선판_설명.pptx
"""
import os, sys, csv, json
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
OUTDIR = os.path.join(ROOT, "설명자료"); os.makedirs(OUTDIR, exist_ok=True)
OUT = os.path.join(OUTDIR, "강화학습_개선판_설명.pptx")
VERIFY = os.path.join(ROOT, "검증"); LOGS = os.path.join(ROOT, "로그")

NAVY=RGBColor(0x0D,0x1B,0x3A); BLUE=RGBColor(0x1F,0x6F,0xEB); SKY=RGBColor(0x50,0xAA,0xFF)
GRAY=RGBColor(0x44,0x4A,0x55); WHITE=RGBColor(0xFF,0xFF,0xFF); GREEN=RGBColor(0x1E,0xAA,0x46)
ORANGE=RGBColor(0xF0,0x96,0x14); RED=RGBColor(0xDC,0x32,0x32); TEAL=RGBColor(0x14,0xA0,0xA0)
CODEBG=RGBColor(0x1E,0x24,0x30); CODEFG=RGBColor(0xE6,0xED,0xF3); YELC=RGBColor(0xFF,0xD5,0x70)
FONT="Noto Sans CJK KR"; MONO="DejaVu Sans Mono"

prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
BLANK=prs.slide_layouts[6]; PAGE=[0]

def tb(s,x,y,w,h,anc=MSO_ANCHOR.TOP):
    b=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)); b.text_frame.word_wrap=True
    b.text_frame.vertical_anchor=anc; return b.text_frame
def run(p,t,sz,c,b=False,mono=False):
    r=p.add_run(); r.text=t; r.font.size=Pt(sz); r.font.color.rgb=c; r.font.bold=b
    r.font.name=MONO if mono else FONT; return r
def para(tf,t,sz,c,b=False,al=PP_ALIGN.LEFT,sp=7,mono=False,bu=False,lvl=0):
    first=(len(tf.paragraphs)==1 and not tf.paragraphs[0].runs)
    p=tf.paragraphs[0] if first else tf.add_paragraph()
    p.alignment=al; p.space_after=Pt(sp); p.level=lvl
    run(p,("• "+t) if bu else t,sz,c,b,mono); return p
def rect(s,x,y,w,h,fill,r=12):
    sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb=fill; sh.line.fill.background(); sh.shadow.inherit=False
    return sh
def pic(s,path,x,y,w=None,h=None):
    if not os.path.exists(path): return None
    kw={}
    if w: kw["width"]=Inches(w)
    if h: kw["height"]=Inches(h)
    return s.shapes.add_picture(path,Inches(x),Inches(y),**kw)
def band(s,c=NAVY): rect(s,0,0,13.333,1.1,c,r=0)
def foot(s,label):
    PAGE[0]+=1
    tf=tb(s,0.3,7.05,12.73,0.4); p=tf.paragraphs[0]; p.alignment=PP_ALIGN.RIGHT
    run(p,f"{label}  ·  p.{PAGE[0]}",11,GRAY)
def title(s,t,c=NAVY):
    band(s,c); para(tb(s,0.55,0.2,12.2,0.75,MSO_ANCHOR.MIDDLE),t,26,WHITE,True)
def bullets(t,items,label,img=None,color=BLUE,note=None):
    s=prs.slides.add_slide(BLANK); title(s,t,NAVY)
    has=img and os.path.exists(img); bw=6.6 if has else 12.0
    tf=tb(s,0.7,1.4,bw,5.4)
    for it in items:
        txt,lv=(it if isinstance(it,tuple) else (it,0))
        para(tf,txt,22 if lv==0 else 19,NAVY if lv==0 else GRAY,lv==0,bu=(lv==0),sp=10,lvl=min(lv,1))
    if has:
        pic(s,img,7.4,1.45,w=5.6)
        if note: para(tb(s,7.4,6.5,5.6,0.5),note,13,GRAY,al=PP_ALIGN.CENTER)
    foot(s,label); return s
def image_slide(t,img,caption,label):
    s=prs.slides.add_slide(BLANK); title(s,t)
    if os.path.exists(img): pic(s,img,1.9,1.35,w=9.5)
    if caption: para(tb(s,0.55,6.55,12.2,0.5),caption,16,GRAY,al=PP_ALIGN.CENTER)
    foot(s,label)
def code_slide(t,lines,label,desc=None):
    s=prs.slides.add_slide(BLANK); title(s,t)
    y=1.4
    if desc: para(tb(s,0.7,1.25,12,0.6),desc,19,NAVY,True); y=1.95
    h=min(5.0,0.33*len(lines)+0.4); rect(s,0.7,y,11.95,h,CODEBG,r=10)
    tf=tb(s,1.0,y+0.12,11.4,h-0.2)
    for i,ln in enumerate(lines):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph(); p.space_after=Pt(2)
        st=ln.strip(); c=CODEFG
        if st.startswith("#"): c=RGBColor(0x7E,0xC6,0x99)
        elif st.startswith("$") or st.startswith("python"): c=YELC
        run(p,ln,15,c,mono=True)
    foot(s,label)

# ── 데이터 로드 ──
def load_curve():
    rows=[]
    p=os.path.join(LOGS,"progress.csv")
    if os.path.exists(p):
        with open(p) as f: rows=list(csv.DictReader(f))
    return rows
def load_eval():
    p=os.path.join(VERIFY,"eval_summary.json")
    if os.path.exists(p):
        return json.load(open(p))
    return None

rows=load_curve(); ev=load_eval()
first_rew = float(rows[0]["ep_rew_mean"]) if rows else 0.0
last_rew  = float(rows[-1]["ep_rew_mean"]) if rows else 0.0
last_succ = float(rows[-1]["no_collision_rate"]) if rows else 0.0
total_ts  = int(rows[-1]["timesteps"]) if rows else 0

LB="강화학습 개선판"
# 1. 표지
s=prs.slides.add_slide(BLANK); rect(s,0,0,13.333,7.5,NAVY,r=0); rect(s,0,3.0,13.333,0.06,SKY,r=0)
para(tb(s,0.9,1.6,11.5,1.2),"강화학습 장애물 회피 — 개선판",40,SKY,True)
para(tb(s,0.9,2.95,11.5,1.4),"카메라로 보고 스스로 피하는 2륜 자율주행",30,WHITE,True)
para(tb(s,0.9,4.7,11.5,0.8),"선(line) 없이 · 확신도 기반 가변속도 · PPO 강화학습",22,RGBColor(0xC8,0xD6,0xF0))
para(tb(s,0.9,5.5,11.5,0.6),"NVIDIA Jetson Orin Nano · L298N",18,GRAY)

# 2. 목표/무엇이 달라졌나
bullets("1. 목표 — 선 없는 장애물 회피 자율주행",
    [("젯봇형 2륜 로봇이 카메라만으로 앞을 보고 장애물을 피해 주행",0),
     ("라인(선)·트랙 없음 — 순수하게 '보이는 장애물'로 판단",0),
     ("개선 포인트 3가지:",0),
     ("① 관측(obs)을 카메라 기반으로 재설계(실로봇=시뮬 동일 규격)",1),
     ("② 보상·파라미터·커리큘럼 대폭 개선 → 보상 극대화",1),
     ("③ '확신도' 도입 — 확실할수록 PWM↑(빠르게), 애매하면 느리게",1)],
    LB, color=TEAL)

# 3. 관측 설계
bullets("2. 카메라 기반 관측(obs) 설계 — sim=real 공유",
    [("전방 하단을 좌→우 5구역으로 나눠 '장애물 점유도' 측정",0),
     ("관측 9차원: 점유도[5] + 최청정방향 + 정면열림도 + 임박도 + 직전조향",0),
     ("실로봇: 웹캠 edge/YOLO로 점유도 계산",1),
     ("시뮬: 레이캐스트로 같은 점유도 계산 → 동일 obs → 정책 그대로 이식",1),
     ("핵심: obstacle_obs.make_obs() 한 곳에서 obs 규격을 정의(sim-to-real 일치)",0)],
    LB, img=os.path.join(VERIFY,"obs_diagram.png"), color=BLUE)

# 4. 보상 설계
bullets("3. 보상 설계 (빠르고 + 안전하게 피하기)",
    [("+ 전진 보상: 실제 앞으로 간 거리(빠를수록↑)",0),
     ("+ 청정방향 정렬: 가장 빈 방향으로 조향하면 +",0),
     ("+ 확신 가속 보너스: 확신 높을 때 빠르면 추가 보상",0),
     ("− 충돌: 큰 음수 + 종료 / − 근접·급조향·후진 패널티",0),
     ("→ 결과: '확실한 길은 빠르게, 애매하면 조심' 하는 주행을 학습",0)],
    LB, color=ORANGE)

# 5. 학습 설정
code_slide("4. 학습 설정 (PPO · 커리큘럼 · 대규모)",
    ["# 알고리즘: PPO (Stable-Baselines3), 정책망 MLP [256,256]",
     "# 병렬 환경 16개(SubprocVecEnv) · VecNormalize(관측/보상 정규화)",
     "# 커리큘럼: 난이도 0.3 → 0.6 → 0.9 → 1.2 단계적 상승",
     f"# 총 학습 스텝: {total_ts:,}",
     "n_steps=2048  batch=4096  n_epochs=10  gamma=0.99  gae=0.95",
     "ent_coef=0.01  lr=3e-4  clip=0.2  (체크포인트/최고모델 자동저장)"],
    LB, desc="GPU 없이 CPU 20코어로 병렬 학습")

# 6. 학습곡선
image_slide("5. 학습 결과 — 보상·무충돌율 상승",
    os.path.join(VERIFY,"learning_curve.png"),
    f"평균보상 {first_rew:.0f} → {last_rew:.0f},  무충돌율 {last_succ:.0%} (학습 스텝 {total_ts:,})",
    LB)

# 7. 평가 성공률 표(난이도별)
s=prs.slides.add_slide(BLANK); title(s,"6. 난이도별 평가 (무충돌 성공률)")
if ev and ev.get("eval"):
    tf=tb(s,0.9,1.5,11.4,4.5)
    para(tf,"난이도   성공률    평균보상   평균주행거리   평균확신도",20,NAVY,True,mono=True,sp=12)
    for diff,r in ev["eval"].items():
        para(tf,f"  {diff:4s}   {r['success_rate']:.0%}      {r['mean_return']:6.0f}      "
                f"{r['mean_traveled_m']:5.1f} m       {r['mean_conf']:.2f}",18,GRAY,mono=True,sp=10)
else:
    para(tb(s,0.9,1.6,11,1),"(평가 요약 생성 전 — export_and_eval.py 실행 후 자동 채움)",18,GRAY)
foot(s,LB)

# 8. 확신도 기반 가변 PWM
bullets("7. 확신도 기반 가변 PWM — '확실할수록 빠르게'",
    [("확신도(confidence) = 정면 열림도 · 안전마진 · 방향 뚜렷함의 가중합(0~1)",0),
     ("기본속도 = v_min + (v_max − v_min) × 확신도^γ  (γ>1: 확실할 때만 가속)",0),
     ("장애물 임박하면 추가 감속, 조향은 좌/우 바퀴 차등(PWM 차이)",0),
     ("예) 완전개방 확신0.80 → 빠름 / 정면막힘 0.24 → 느림 / 코앞 0.05 → 정지",0),
     ("설명가능: '정책 신뢰도'가 아니라 '상황이 명확·안전한 정도'로 속도 결정",0)],
    LB, img=os.path.join(VERIFY,"conf_speed.png"), color=GREEN)

# 9. 실로봇 파이프라인
code_slide("8. 실로봇 구동 (Jetson · L298N)",
    ["# 웹캠 → 관측 → 정책(ONNX) → 확신도 가변PWM → L298N",
     "웹캠 프레임  →  obs_from_frame()  →  obs[9]",
     "obs  →  avoid_rl.onnx (정규화 내장)  →  action[steer, go]",
     "action + 확신도  →  wheels_from_action()  →  (좌 PWM, 우 PWM)",
     "→ make_driver('l298n_hw').set_speed(left, right)",
     "# ONNX라 onnxruntime만 있으면 됨(가벼움)"],
    LB, desc="학습(PC·서버) → ONNX export → Jetson 추론: sim-to-real 완성")

# 10. 결과물/배포
bullets("9. 산출물 & 배포",
    [("모델: avoid_rl.onnx(정규화 내장), best_model.zip, vecnormalize.pkl",0),
     ("코드: obstacle_obs.py(공유 obs), avoid_env.py(시뮬), train_ppo.py, avoid_policy_rl.py",0),
     ("검증: learning_curve.png, eval_summary.json, 실주행 영상/로그",0),
     ("저장 위치: rl-upgrade/",0),
     ("Jetson 패키지 5번 아이콘('강화학습 주행')을 개선판 정책으로 교체",0)],
    LB, color=TEAL)

prs.save(OUT)
print(f"저장: {OUT} ({len(prs.slides._sldIdLst)} 슬라이드)")
