#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
확장 프로젝트 아이디어집 + 학생 질문노트(워크북) + 심화 탐구교재.
생성: python3 make_workbook_pptx.py
출력: ../확장교재_질문노트/자율주행_확장교재_질문노트.pptx
"""
import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "확장교재_질문노트", "자율주행_확장교재_질문노트.pptx")
import os
IMG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "그림")

NAVY=RGBColor(0x0D,0x1B,0x3A); BLUE=RGBColor(0x1F,0x6F,0xEB); SKY=RGBColor(0x50,0xAA,0xFF)
GRAY=RGBColor(0x55,0x5B,0x66); LIGHT=RGBColor(0xEF,0xF3,0xFC); WHITE=RGBColor(0xFF,0xFF,0xFF)
RED=RGBColor(0xDC,0x32,0x32); GREEN=RGBColor(0x1E,0xAA,0x46); ORANGE=RGBColor(0xF0,0x96,0x14)
PURPLE=RGBColor(0x8C,0x5A,0xC8); TEAL=RGBColor(0x14,0xA0,0xA0)
LINEC=RGBColor(0xB8,0xC2,0xD6)
FONT="Noto Sans CJK KR"

prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
BLANK=prs.slide_layouts[6]

def run(p,s,sz,c,b=False):
    r=p.add_run(); r.text=s; r.font.size=Pt(sz); r.font.color.rgb=c; r.font.bold=b; r.font.name=FONT; return r
def tb(s,x,y,w,h,anc=MSO_ANCHOR.TOP):
    b=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)); b.text_frame.word_wrap=True
    b.text_frame.vertical_anchor=anc; return b.text_frame
def para(tf,s,sz,c,b=False,al=PP_ALIGN.LEFT,sp=7,bu=False,lvl=0):
    first=(len(tf.paragraphs)==1 and not tf.paragraphs[0].runs)
    p=tf.paragraphs[0] if first else tf.add_paragraph()
    p.alignment=al; p.space_after=Pt(sp); p.level=lvl
    run(p,("• "+s) if bu else s,sz,c,b); return p
def rect(s,x,y,w,h,fill,line=None,lw=1.5,r=14):
    sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb=fill
    if line: sh.line.color.rgb=line; sh.line.width=Pt(lw)
    else: sh.line.fill.background()
    sh.shadow.inherit=False; return sh
def wline(s,x,y,w):  # 필기용 밑줄
    ln=s.shapes.add_connector(2,Inches(x),Inches(y),Inches(x+w),Inches(y))
    ln.line.color.rgb=LINEC; ln.line.width=Pt(1.2); return ln
def pic(s,path,x,y,w=None):
    if not os.path.exists(path): return None
    try: return s.shapes.add_picture(path,Inches(x),Inches(y),width=Inches(w) if w else None)
    except Exception: return None
def band(s,c=NAVY): rect(s,0,0,13.333,1.1,c,r=0)
PAGE=[0]
def foot(s,label):
    PAGE[0]+=1; tf=tb(s,0.3,7.05,12.73,0.4); p=tf.paragraphs[0]; p.alignment=PP_ALIGN.RIGHT
    run(p,f"{label}  ·  p.{PAGE[0]}",11,GRAY)

def cover(title,sub,sub2):
    s=prs.slides.add_slide(BLANK); rect(s,0,0,13.333,7.5,NAVY,r=0); rect(s,0,3.0,13.333,0.07,SKY,r=0)
    para(tb(s,0.9,1.7,11.5,1.4),title,50,WHITE,True)
    para(tb(s,0.9,3.3,11.5,0.9),sub,26,SKY)
    para(tb(s,0.9,4.4,11.5,1.6),sub2,20,RGBColor(0xC8,0xD6,0xF0))

def part(num,title,sub,color):
    s=prs.slides.add_slide(BLANK); rect(s,0,0,13.333,7.5,NAVY,r=0); rect(s,0,2.6,13.333,2.3,color,r=0)
    para(tb(s,0.9,2.75,11.5,0.8),f"PART {num}",26,WHITE,True)
    para(tb(s,0.9,3.45,11.5,1.1),title,44,WHITE,True)
    para(tb(s,0.9,5.15,11.5,1.1),sub,22,RGBColor(0xC8,0xD6,0xF0))

LEVEL_COLOR={"기초":GREEN,"중급":ORANGE,"심화":RED,"연구":PURPLE}
def idea(no,level,title,goal,skills,hint,check,label):
    s=prs.slides.add_slide(BLANK); band(s)
    para(tb(s,0.55,0.2,12.2,0.75,MSO_ANCHOR.MIDDLE),f"{no}. {title}",25,WHITE,True)
    c=LEVEL_COLOR.get(level,BLUE)
    rect(s,0.6,1.35,1.9,0.6,c); para(tb(s,0.6,1.35,1.9,0.6,MSO_ANCHOR.MIDDLE),f"난이도: {level}",18,WHITE,True,PP_ALIGN.CENTER)
    tf=tb(s,0.7,2.15,12,4.6)
    para(tf,"🎯 목표",21,c,True,sp=3); para(tf,goal,19,NAVY,sp=12)
    para(tf,"🛠 필요한 기술",21,c,True,sp=3); para(tf,skills,19,GRAY,sp=12)
    para(tf,"💡 힌트",21,c,True,sp=3); para(tf,hint,19,GRAY,sp=12)
    para(tf,"✅ 성공 확인",21,c,True,sp=3); para(tf,check,19,NAVY,sp=4)
    foot(s,label)

def worksheet(no,title,blocks,label,img=None):
    """blocks: list of (아이콘제목, 설명, 밑줄개수)"""
    s=prs.slides.add_slide(BLANK); band(s,TEAL)
    para(tb(s,0.55,0.2,12.2,0.75,MSO_ANCHOR.MIDDLE),f"{no}. {title}",24,WHITE,True)
    has=img and os.path.exists(img)
    bw=7.3 if has else 12.1
    y=1.35
    for head,desc,nlines in blocks:
        rect(s,0.6,y,0.14,0.5+0.34*nlines,TEAL,r=4)
        para(tb(s,0.85,y,bw-0.3,0.5),head,19,TEAL,True,sp=1)
        if desc: para(tb(s,0.85,y+0.4,bw-0.3,0.45),desc,15,GRAY)
        ly=y+(0.86 if desc else 0.5)
        for i in range(nlines):
            wline(s,0.9,ly+0.34*i+0.1,bw-0.6)
        y=ly+0.34*nlines+0.22
    if has: pic(s,img,8.1,1.4,w=4.7)
    foot(s,label)

def concept(no,title,items,label,img=None,note=None):
    s=prs.slides.add_slide(BLANK); band(s,PURPLE)
    para(tb(s,0.55,0.2,12.2,0.75,MSO_ANCHOR.MIDDLE),f"{no}. {title}",24,WHITE,True)
    has=img and os.path.exists(img); bw=6.7 if has else 12
    tf=tb(s,0.7,1.4,bw,5.2)
    for it in items:
        if isinstance(it,tuple): t,lv=it
        else: t,lv=it,0
        para(tf,t,22 if lv==0 else 19,NAVY if lv==0 else GRAY,lv==0,bu=(lv==0),sp=10,lvl=min(lv,1))
    if has:
        pic(s,img,7.5,1.5,w=5.4)
        if note: para(tb(s,7.5,6.5,5.4,0.5),note,14,GRAY,al=PP_ALIGN.CENTER)
    foot(s,label)

def img(n): return f"{IMG}/{n}"

import workbook_content as WC
WC.build(dict(globals()))
prs.save(OUT)
print(f"총 {len(prs.slides._sldIdLst)} 슬라이드 → {OUT}")
