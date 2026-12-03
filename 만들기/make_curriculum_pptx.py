#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Jetson 자율주행 100차시+ 강의자료 PPT 생성 (실제 작업물 기반).
생성: python3 make_curriculum_pptx.py
출력: ../강의자료/Jetson_자율주행_100차시_강의자료.pptx
"""
import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

import os
IMG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "그림")
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "강의자료", "Jetson_자율주행_100차시_강의자료.pptx")

NAVY=RGBColor(0x0D,0x1B,0x3A); BLUE=RGBColor(0x1F,0x6F,0xEB); SKY=RGBColor(0x50,0xAA,0xFF)
GRAY=RGBColor(0x44,0x4A,0x55); LIGHT=RGBColor(0xEF,0xF3,0xFC); WHITE=RGBColor(0xFF,0xFF,0xFF)
RED=RGBColor(0xDC,0x32,0x32); GREEN=RGBColor(0x1E,0xAA,0x46); ORANGE=RGBColor(0xF0,0x96,0x14)
PURPLE=RGBColor(0x8C,0x5A,0xC8); TEAL=RGBColor(0x14,0xA0,0xA0)
CODEBG=RGBColor(0x1E,0x24,0x30); CODEFG=RGBColor(0xE6,0xED,0xF3)
GREENC=RGBColor(0x7E,0xC6,0x99); YELC=RGBColor(0xFF,0xD5,0x70)
FONT="Noto Sans CJK KR"; MONO="DejaVu Sans Mono"

prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
BLANK=prs.slide_layouts[6]
MOD_COLORS=[BLUE,PURPLE,GREEN,ORANGE,RED,TEAL,BLUE,PURPLE,GREEN,TEAL]

def run(p,s,sz,c,b=False,mono=False):
    r=p.add_run(); r.text=s; r.font.size=Pt(sz); r.font.color.rgb=c; r.font.bold=b
    r.font.name=MONO if mono else FONT; return r
def tb(s,x,y,w,h,anc=MSO_ANCHOR.TOP):
    b=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)); b.text_frame.word_wrap=True
    b.text_frame.vertical_anchor=anc; return b.text_frame
def para(tf,s,sz,c,b=False,al=PP_ALIGN.LEFT,sp=7,mono=False,bu=False,lvl=0):
    first=(len(tf.paragraphs)==1 and not tf.paragraphs[0].runs)
    p=tf.paragraphs[0] if first else tf.add_paragraph()
    p.alignment=al; p.space_after=Pt(sp); p.level=lvl
    run(p,("• "+s) if bu else s,sz,c,b,mono); return p
def rect(s,x,y,w,h,fill,line=None,lw=1.5,r=14):
    sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb=fill
    if line: sh.line.color.rgb=line; sh.line.width=Pt(lw)
    else: sh.line.fill.background()
    sh.shadow.inherit=False; return sh
def pic(s,path,x,y,w=None,h=None):
    if not os.path.exists(path): return None
    kw={}
    if w: kw["width"]=Inches(w)
    if h: kw["height"]=Inches(h)
    try: return s.shapes.add_picture(path,Inches(x),Inches(y),**kw)
    except Exception: return None

PAGE=[0]
def band(s,c=NAVY):
    rect(s,0,0,13.333,1.1,c,r=0)
def foot(s,label):
    PAGE[0]+=1
    tf=tb(s,0.3,7.04,12.73,0.4); p=tf.paragraphs[0]; p.alignment=PP_ALIGN.RIGHT
    run(p,f"{label}    ·    p.{PAGE[0]}",11,GRAY)

# ── 슬라이드 템플릿 ──
def s_cover():
    s=prs.slides.add_slide(BLANK); rect(s,0,0,13.333,7.5,NAVY,r=0)
    rect(s,0,3.0,13.333,0.07,SKY,r=0)
    para(tb(s,0.9,1.5,11.5,1.2),"Jetson으로 만드는",38,SKY,True)
    para(tb(s,0.9,2.9,11.5,1.6),"AI 자율주행 로봇",58,WHITE,True)
    para(tb(s,0.9,4.8,11.5,0.9),"강화학습(Sim-to-Real)으로 배우는 차동구동 2륜 로봇",26,RGBColor(0xC8,0xD6,0xF0))
    para(tb(s,0.9,5.6,11.5,0.7),"Jetson Orin Nano · L298N · YOLO · Isaac Lab",21,GRAY)
    para(tb(s,0.9,6.4,11.5,0.6),"학생용 전과정 (100+차시) · NVMe/JetPack 설치부터 실제 주행까지",19,SKY)

def s_module(num,title,sub,color):
    s=prs.slides.add_slide(BLANK); rect(s,0,0,13.333,7.5,NAVY,r=0)
    rect(s,0,2.5,13.333,2.5,color,r=0)
    para(tb(s,0.9,2.65,11.5,0.8),f"모듈 {num}",26,WHITE,True)
    para(tb(s,0.9,3.35,11.5,1.1),title,46,WHITE,True)
    para(tb(s,0.9,5.2,11.5,1.2),sub,23,RGBColor(0xC8,0xD6,0xF0))

def s_lesson_title(no_range, title, label):
    """차시 묶음 제목 슬라이드"""
    s=prs.slides.add_slide(BLANK); band(s)
    para(tb(s,0.55,0.2,12.2,0.75,MSO_ANCHOR.MIDDLE),f"[{no_range}] {title}",30,WHITE,True)
    foot(s,label); return s

def s_bullets(no,title,items,label,img=None,note=None,color=BLUE):
    s=prs.slides.add_slide(BLANK); band(s)
    para(tb(s,0.55,0.2,12.2,0.75,MSO_ANCHOR.MIDDLE),f"{no}. {title}",26,WHITE,True)
    has=img and os.path.exists(img)
    bw=6.6 if has else 12.0
    tf=tb(s,0.7,1.45,bw,5.3)
    for it in items:
        if isinstance(it,tuple): txt,lv=it
        else: txt,lv=it,0
        para(tf,txt,24 if lv==0 else 20,NAVY if lv==0 else GRAY,lv==0,bu=(lv==0),sp=11,lvl=min(lv,1))
    if has:
        pic(s,img,7.45,1.5,w=5.5)
        if note: para(tb(s,7.45,6.5,5.5,0.5),note,15,GRAY,al=PP_ALIGN.CENTER)
    foot(s,label); return s

def s_image(no,title,img,caption,label):
    s=prs.slides.add_slide(BLANK); band(s)
    para(tb(s,0.55,0.2,12.2,0.75,MSO_ANCHOR.MIDDLE),f"{no}. {title}",26,WHITE,True)
    if os.path.exists(img): pic(s,img,2.0,1.35,w=9.3)
    if caption: para(tb(s,0.55,6.55,12.2,0.5),caption,19,GRAY,al=PP_ALIGN.CENTER)
    foot(s,label); return s

def s_code(no,title,lines,label,desc=None):
    s=prs.slides.add_slide(BLANK); band(s)
    para(tb(s,0.55,0.2,12.2,0.75,MSO_ANCHOR.MIDDLE),f"{no}. {title}",26,WHITE,True)
    y=1.45
    if desc: para(tb(s,0.7,1.3,12,0.6),desc,21,NAVY,True); y=2.0
    h=min(4.9,0.4*len(lines)+0.4)
    rect(s,0.7,y,11.95,h,CODEBG,r=10)
    tf=tb(s,1.0,y+0.14,11.4,h-0.25)
    for i,ln in enumerate(lines):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph(); p.space_after=Pt(2)
        c=CODEFG
        st=ln.strip()
        if st.startswith("#"): c=GREENC
        elif st.startswith("$") or st.startswith("sudo") or st.startswith("./"): c=YELC
        run(p,ln,16,c,mono=True)
    foot(s,label); return s

def s_check(title,items,label):
    s=prs.slides.add_slide(BLANK); band(s,GREEN)
    para(tb(s,0.55,0.2,12.2,0.75,MSO_ANCHOR.MIDDLE),f"✅ {title}",26,WHITE,True)
    tf=tb(s,0.9,1.6,11.4,5)
    for it in items: para(tf,"☑  "+it,24,NAVY,True,sp=14)
    foot(s,label); return s

def img(n): return f"{IMG}/{n}"

# ── 커리큘럼 데이터로 빌드 ──
import curriculum_data as CD
CD.build(dict(globals()))

prs.save(OUT)
print(f"총 {len(prs.slides._sldIdLst)} 슬라이드 → {OUT}")
