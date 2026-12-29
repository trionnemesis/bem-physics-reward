"""Rebuild the frozen Traditional Chinese manuscript with Python and Pandoc.
Run from the project root using python3 thesis/figures.py runs/figures
and python3 thesis/manuscript.py runs/figures runs/paper.
This manuscript reproduces this experiment only. Prose and discussion
must be rechecked by a human before adapting to a different dataset.
"""
from pathlib import Path
import csv,json,math,subprocess,zipfile,io,copy,os,statistics as st,sys,re
from lxml import etree as ET
from docx import Document
from docx.shared import Pt,Cm,Inches,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH as A,WD_TAB_ALIGNMENT as TA,WD_TAB_LEADER as TL
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT as TAB,WD_CELL_VERTICAL_ALIGNMENT as CV
from docx.opc.constants import RELATIONSHIP_TYPE as RT
Z=Path(__file__).resolve().parents[1]
DEST=Path(sys.argv[2]) if len(sys.argv)>=3 else Z/'runs'/'paper'
DEST.mkdir(parents=True,exist_ok=True)
R=Z/'report'
Y=Path(sys.argv[1]) if len(sys.argv)>=2 else Z/'runs'/'figures'
doc=Document();LATE=[];REFS=[];bookmarks={};figs=[];tables=[];front=[];toc=[];refs={}
pageid=0
CH='Noto Serif CJK TC';SA='Noto Sans CJK TC';LA='Times New Roman';nav='14384A';ink='151D22';teal='006A65';gray='475F6A';red='A94021'
title='鋸齒裂縫擴展的自適應邊界元素分析'
subtitle='以機器學習代理選擇網格並預測擴展路徑'
english='Adaptive Boundary Element Analysis of Zigzag Crack Growth Using a Learning-Based Agent'
doc.core_properties.title=title
doc.core_properties.author=''
doc.core_properties.last_modified_by=''
doc.core_properties.keywords='邊界元素法, 混合模態, 疲勞裂縫, 自適應網格, 機器學習, C++'
doc.core_properties.subject=subtitle
doc.core_properties.comments=''
def node(t,**params):
    z=OxmlElement(t)
    for k,v in params.items():z.set(qn('w:'+k),str(v))
    return z
def read(path):
    with open(path,encoding='utf-8') as f:return list(csv.DictReader(f))
def asdict(rows,k='group'):
    return {r[k]:r for r in rows}
def numeric(r,k,d=3,s=1):
    return f'{s*float(r[k]):.{d}f}'
def fmt(e,sz=12,b=False,color=ink,ea=CH,latin=LA):
    e.font.name=latin;e.font.size=Pt(sz);e.font.bold=b;e.font.color.rgb=RGBColor.from_string(color)
    pr=e._element.get_or_add_rPr()
    fonts=pr.rFonts
    for v in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme']:fonts.attrib.pop(qn('w:'+v),None)
    fonts.set(qn('w:eastAsia'),ea)
    pr.append(node('w:lang',val='en-US',eastAsia='zh-TW'))
    return e
def run(p,v,sz=12,b=False,col=ink,ea=CH,latin=LA):
    return fmt(p.add_run(v),sz,b,col,ea,latin)
def style(name,sz,b,ea,color=ink,line=20,after=0,before=0):
    if name not in doc.styles:doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
    a=doc.styles[name];fmt(a,sz,b,color,ea);f=a.paragraph_format
    f.space_before=Pt(before);f.space_after=Pt(after);f.line_spacing=Pt(line)
    for child in a.element.xpath('./w:pPr/w:pBdr'):child.getparent().remove(child)
    return a
style('Normal',12,False,CH,ink,20,5)
style('Title',21,True,SA,nav,32,10)
style('Heading 1',18,True,SA,nav,29,13)
style('Heading 2',14,True,SA,nav,22,6,10)
style('Heading 3',12.5,True,SA,teal,19,5,7)
style('Caption',10.5,True,SA,nav,16,6)
doc.styles['Caption'].font.italic=False
style('Bibliography',11.5,False,CH,ink,16,6)
style('TOC Entry',11.5,False,CH,ink,18,3)
style('Equation',12,False,CH,ink,20,4)
style('ShortNote',10,False,SA,gray,15,6)
style('ProcessLine',10.5,False,SA,nav,16,4)
style('CodeLine',10.5,False,SA,nav,15,4)
for s in ('Normal','Heading 1','Heading 2','Heading 3','Title','Caption','Bibliography','TOC Entry','ShortNote','Equation'):
    pr=doc.styles[s].element.get_or_add_pPr()
    pr.append(node('w:snapToGrid',val=0))
    pr.append(node('w:widowControl',val=1))
for font in doc.settings.element.xpath('.//m:mathFont'):
    font.set(qn('m:val'),'Latin Modern Math')
def native(p,ins,default='1',sz=10,col=gray):
    r=run(p,'',sz,False,col);r._r.append(node('w:fldChar',fldCharType='begin'))
    c=node('w:instrText');c.set('{http://www.w3.org/XML/1998/namespace}space','preserve');c.text=' '+ins+' ';r._r.append(c)
    r._r.append(node('w:fldChar',fldCharType='separate'))
    run(p,str(default),sz,False,col)
    run(p,'',sz,False,col)._r.append(node('w:fldChar',fldCharType='end'))
def outline(par,key):
    assert key not in bookmarks, key
    k=len(bookmarks)+1;bookmarks[key]=k
    start=node('w:bookmarkStart',id=k,name=key);end=node('w:bookmarkEnd',id=k)
    par._p.insert(1 if par._p.pPr is not None else 0,start);par._p.append(end)
def link(p,url,t,sz=10,col=teal,b=False,ea=CH):
    hl=OxmlElement('w:hyperlink')
    if url.startswith('#'):hl.set(qn('w:anchor'),url[1:])
    else:hl.set(qn('r:id'),p.part.relate_to(url,RT.HYPERLINK,is_external=True))
    r=run(p,t,sz,b,col,ea);hl.append(r._r);p._p.append(hl)
def rule(p,edge='bottom',size=5,space=4,c='CFDCDE'):
    pr=p._p.get_or_add_pPr();z=node('w:pBdr');z.append(node('w:'+edge,val='single',sz=size,color=c,space=space));pr.append(z)
def space(p,before=0,after=0,line=20):
    f=p.paragraph_format;f.space_before=Pt(before);f.space_after=Pt(after);f.line_spacing=Pt(line)
    return p
def secsetup(sec,kind='cover'):
    # A4 paper commonly used in Traditional Chinese engineering reports.
    sec.page_width=Cm(21);sec.page_height=Cm(29.7)
    sec.top_margin=Cm(2.55);sec.bottom_margin=Cm(2.35)
    sec.left_margin=Cm(2.9);sec.right_margin=Cm(2.5)
    sec.header_distance=Cm(1.24);sec.footer_distance=Cm(1.18)
    sec.header.is_linked_to_previous=False;sec.footer.is_linked_to_previous=False
    if kind!='cover':
        pr=sec._sectPr
        for v in list(pr):
            if v.tag==qn('w:pgNumType'):pr.remove(v)
        pr.append(node('w:pgNumType',start=1,fmt='lowerRoman' if kind=='front' else 'decimal'))
        f=sec.footer.paragraphs[0];f.alignment=A.CENTER;space(f,0,0,16)
        native(f,'PAGE','i' if kind=='front' else '1',11,gray)
        if kind=='body':
            h=sec.header.paragraphs[0];h.style='Normal';space(h,0,0,15)
            h.paragraph_format.tab_stops.add_tab_stop(Cm(15.6),TA.RIGHT)
            run(h,title,9.2,False,gray,SA)
            run(h,'\t大學專題研究',9.2,False,gray,SA);rule(h)
def section(kind):
    s=doc.add_section(WD_SECTION.NEW_PAGE)
    x=doc.paragraphs[-1];space(x,0,0,1);run(x,'',1)
    secsetup(s,kind)
def center(t,sz=12,b=False,ea=CH,col=ink,before=0,after=0,line=None,style=None):
    p=doc.add_paragraph(style=style);p.alignment=A.CENTER
    space(p,before,after,line or max(sz*1.55,16));run(p,t,sz,b,col,ea)
    return p
def para(t,lead='',indent=True,sz=12,line=22,before=0,after=6,align=A.JUSTIFY,ea=CH,col=ink,style='Normal'):
    p=doc.add_paragraph(style=style);space(p,before,after,line);p.alignment=align
    if indent and not lead:p.paragraph_format.first_line_indent=Pt(2*sz)
    if lead:run(p,lead+'　',sz,True,nav,SA)
    for i,part in enumerate(t.split('**')):
        if part:run(p,part,sz,i%2==1,nav if i%2 else col,SA if i%2 else ea)
    return p
def note(t):
    return para(t,before=3,indent=False,sz=10,line=15,after=7,align=A.LEFT,ea=SA,col=gray,style='ShortNote')
def code(t):
    p=doc.add_paragraph(style='CodeLine');space(p,2,7,16);p.paragraph_format.left_indent=Cm(.4)
    run(p,t,10,False,nav,SA,'Liberation Mono')
    return p
def hd(t,key=None,lv=1,new=False,cn=False,record=True):
    p=doc.add_paragraph(style='Heading '+str(lv))
    f=p.paragraph_format;f.keep_with_next=True;f.page_break_before=new
    if cn or lv==1:p.alignment=A.CENTER
    if new or lv==1:f.space_before=Pt(0)
    run(p,t,{1:18,2:14,3:12.5}[lv],True,nav if lv<3 else teal,SA)
    if key:
        outline(p,key)
        if record:toc.append((lv,t,key))
    return p
def h2(t,key=None,new=False,record=True):return hd(t,key,2,new,record=record)
def h3(t):return hd(t,None,3)
def cap(t,key,above):
    p=doc.add_paragraph(style='Caption');p.alignment=A.CENTER
    p.paragraph_format.keep_with_next=above
    space(p,6 if above else 2,5 if above else 7,16)
    run(p,t,10.5,True,nav,SA);outline(p,key)
    (tables if above else figs).append((t,key))
    return p
def figure(id,t,width=15.5):
    p=doc.add_paragraph();p.alignment=A.CENTER
    f=p.paragraph_format;f.line_spacing=1.;f.space_after=Pt(2);f.space_before=Pt(3);f.keep_with_next=True
    pic=p.add_run().add_picture(str(Y/(id+'.png')),width=Cm(width))
    pic._inline.docPr.set('descr',t)
    return cap(t,'fig_'+id,False)
def table(rows,widths=None,nums=(),fs=10.5,lh=16,hl=(),pad=58,align=(),caption=None,first=False):
    if caption:cap(caption[1],caption[0],True)
    n=len(rows[0]);assert all(len(row)==n for row in rows)
    if widths is None:widths=[1]*n
    widths=[15.53*w/sum(widths) for w in widths];assert len(widths)==n
    tb=doc.add_table(rows=len(rows),cols=n);tb.alignment=TAB.CENTER;tb.autofit=False
    for j,w in enumerate(widths):tb.columns[j].width=Cm(w)
    bd=node('w:tblBorders')
    for nm,c,size in [('top','416270',8),('bottom','416270',7),('insideH','CCDADD',4)]:
        bd.append(node('w:'+nm,val='single',color=c,sz=size))
    tb._tbl.tblPr.append(bd)
    margin=node('w:tblCellMar')
    for k,num in zip(['left','right','top','bottom'],[76,76,pad,pad]):
        margin.append(node('w:'+k,w=num,type='dxa'))
    tb._tbl.tblPr.append(margin)
    for i,row in enumerate(rows):
        pr=tb.rows[i]._tr.get_or_add_trPr();pr.append(node('w:cantSplit'))
        if i==0:pr.append(node('w:tblHeader'))
        for j,v in enumerate(row):
            cell=tb.cell(i,j);cell.width=Cm(widths[j]);cell.vertical_alignment=CV.CENTER
            if not i or i in hl:
                cell._tc.get_or_add_tcPr().append(node('w:shd',fill='E6EEF1' if i==0 else 'E6F4F0'))
            p=cell.paragraphs[0];space(p,0,0,lh)
            p.alignment=A.RIGHT if j in nums else A.CENTER if j in align else A.LEFT
            b=(not i)or(i in hl)or (first and j==0)
            if v=='E、S_H':
                run(p,'E、S',fs,b,nav,SA)
                run(p,'H',fs,b,nav,SA).font.subscript=True
            else:
                run(p,str(v),fs,b,teal if i in hl else nav if b else ink,SA if b else CH)
    return tb
def eq(tex,label=None,height=0):
    p=doc.add_paragraph(style="Equation")
    f=p.paragraph_format;f.space_before=Pt(1);f.space_after=Pt(6);f.line_spacing=1.
    if height:f.line_spacing=Pt(height)
    if label:
        f.tab_stops.add_tab_stop(Cm(7.34),TA.CENTER);f.tab_stops.add_tab_stop(Cm(15.45),TA.RIGHT)
        run(p,'\t')
    else:p.alignment=A.CENTER
    marker=run(p,'__MATH__')
    LATE.append((marker._r,tex))
    if label:run(p,'\t('+label+')',11,False,gray)
    return p
def make_equations():
    if not LATE:return
    text='\n\n'.join('$'+v+'$' for _,v in LATE)
    z=subprocess.run(['pandoc','-f','markdown+tex_math_dollars','-t','docx','-o','-'],input=text.encode(),capture_output=True,check=True)
    if z.stderr: print('pandoc:',z.stderr.decode()[:450])
    tree=ET.fromstring(zipfile.ZipFile(io.BytesIO(z.stdout)).read('word/document.xml'))
    mats=tree.findall('.//'+qn('m:oMath'))
    if len(mats)!=len(LATE):raise ValueError((len(mats),len(LATE)))
    for (loc,tex),e in zip(LATE,mats):
        loc.getparent().replace(loc,e)
frontnums=dict(abs='i',absEN='ii',figList='v',tabList='vi',symbols='vii')
toc_cache=Path(__file__).with_name('page_numbers.json')
toc_nums=json.loads(toc_cache.read_text()) if toc_cache.exists() else {}
def toc_entry(title,key,lv=2,sz=11,lh=18):
    p=doc.add_paragraph(style='TOC Entry');space(p,4 if lv==1 else 0,3 if lv==1 else 2,lh)
    if lv==3:p.paragraph_format.left_indent=Cm(.56)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(15.4),TA.RIGHT,TL.DOTS)
    link(p,'#'+key,title,sz,nav if lv==1 else ink,lv==1,SA if lv==1 else CH)
    run(p,'\t',sz)
    if key in frontnums:
        link(p,'#'+key,frontnums[key],sz,gray)
    else:
        native(p,'PAGEREF '+key+' \\h',str(toc_nums.get(key,1)),sz)
    REFS.append(key)
    return p
def cover():
    secsetup(doc.sections[0])
    center('學校名稱　＿＿＿＿＿＿＿＿＿＿＿＿＿＿',14,False,CH,ink,17,8)
    center('系所名稱　＿＿＿＿＿＿＿＿＿＿＿＿＿＿',14,False,CH,ink,0,36)
    center('大學專題研究報告',19,True,SA,nav,0,5)
    center('＿＿＿＿ 學年度',13,False,CH,ink,0,60)
    center(title,21,True,SA,ink,0,7,35,'Title')
    center(subtitle,15,False,CH,ink,0,16)
    center('Adaptive Boundary Element Analysis of Zigzag\nCrack Growth Using a Learning-Based Agent',15,True,CH,nav,0,77,21)
    for t in ['學生姓名','學　　號','指導教授']:
        center(t+'　＿＿＿＿＿＿＿＿＿＿＿＿',14,False,CH,ink,0,10)
    center('中華民國　＿＿＿　年　＿＿　月',14,False,CH,ink,79,2)
def save(name):
    make_equations()
    missing=set(REFS)-set(bookmarks)
    if missing:raise ValueError(missing)
    doc.save(name)
    print('Saved',name,'(equations, tables, figures, cross-links)',len(LATE),len(doc.tables),len(figs),len(REFS))



# ── front ──
reptest=asdict(read(R/'repeat/eval/agent/summary.csv'))['ALL']
cover();section('front')
hd('摘　要','abs',record=False)
para('鋸齒裂縫的每一步都會改變後續的應力場。若每一步都使用細網格，計算成本會隨折線段數增加。若只在起始幾何上比較應力強度因子，又難以得知微小的方向與步長誤差會如何累積。本研究探討機器學習代理能否在自行推進裂縫的同時，將細網格求解次數減少至少 90%。')
para('以 C++ 建立二維平面應力邊界元素程式，對外框與圓孔使用單層力分布，沿完整折線使用位移不連續元素。每步先求兩層低成本解，以嶺迴歸修正混合模態尖端係數，再由隨機化回歸樹估計增量誤差。當分數超過門檻或觸發保護條件時，追加兩層高解析度求解。方向由最大環向應力準則決定，長度由 Paris 型成長律計算。')
para('測試涵蓋未參與訓練或校準的 128 塊合成試片，每塊施加三種載重歷程，共 384 條路徑，各自走完 16 步。代理使用 309 次最細網格求解，全程細算使用 6,144 次，節省 94.97%。逐條取最大同步尖端偏差，其第 95 百分位為 0.004986 mm，最差為 0.008438 mm。平均絕對方位角差為 0.00980°，平均絕對相對步長差為 0.0321%。其中 64 條雙折角配偏心孔、剪力逐步換向的路徑節省 97.17%，對應偏差第 95 百分位為 0.005055 mm。')
para('固定模型另抽 384 條路徑，節省 '+numeric(reptest,'save_pct',2)+'%，最大同步偏差第 95 百分位為 '+numeric(reptest,'p95_max_mm',6)+' mm。主試驗有 70 條、重複組有 93 條路徑個別未省足 90%。另取兩塊試片的六條路徑僅省 75%。主要的誤差改善來自學習修正。等次數隨機加密與代理的配對平均差區間包含零，尚無法確認選時優勢。在相同 24 條路徑中，對參考網格再加密或將每步循環數減半，偏差第 95 百分位分別為 0.006565 mm 和 0.164632 mm。結果支持在固定求解條件下減少細算，實際裂縫路徑與疲勞壽命仍需材料標定和試驗檢驗。')
para('邊界元素法、鋸齒裂縫、混合模態、機器學習代理、自適應網格','關鍵詞',sz=11.5,line=20,before=10)

hd('Abstract','absEN',new=True,record=False)
center('Adaptive Boundary Element Analysis of Zigzag Crack Growth\nUsing a Learning-Based Agent',14,True,CH,ink,0,14,20)
def ep(t):return para(t,indent=False,sz=12,line=17.5,after=9,align=A.JUSTIFY)
ep('Errors in the direction and length of one crack increment change the geometry used to compute the next. We tested whether a learning-based agent could reproduce an independently propagated boundary element path while reducing the number of fine-grid solves by at least 90%.')
ep('The C++ plane-stress solver uses a single-layer potential on the exterior boundary and the hole, and displacement discontinuities along the crack. At each step, ridge regression corrects two coarse-grid estimates of the mixed-mode tip factors. Randomized trees estimate the error in the proposed displacement. A high score or a safeguard triggers two finer solves. The maximum tangential stress criterion determines the direction and a Paris-type law gives the increment length.')
ep('The held-out set contained 128 synthetic plates, three loading histories per plate and 16 increments per history. The agent requested 309 fine-grid solves instead of 6,144, a reduction of 94.97%. Seventy paths individually fell short of 90%. The 95th percentile of the maximum synchronized tip distance per trajectory was 0.004986 mm. The worst distance was 0.008438 mm. The mean absolute heading difference was 0.00980° and the mean absolute percentage difference in increment length was 0.0321%. For 64 double-kinked cracks with eccentric holes and alternating shear, the reduction reached 97.17%, with a corresponding distance percentile of 0.005055 mm.')
ep('A second set of 384 paths saved '+numeric(reptest,'save_pct',2)+'% with a 95th percentile of '+numeric(reptest,'p95_max_mm',6)+' mm. In this set, 93 paths fell short individually. A separate six-path test saved only 75%. The learned correction accounted for most of the accuracy gain. Risk-based timing showed no clear advantage over an equal-budget random schedule. On 24 matched trajectories, refining the reference mesh and halving the cycles per increment separately produced 95th percentile distances of 0.006565 and 0.164632 mm from the original reference, respectively. The results quantify agreement with a specified numerical model. Predicting service life would require material calibration and experimental validation.')
para('Boundary element method, zigzag crack growth, mixed-mode fracture, learning-based agent, adaptive refinement','Keywords',indent=False,sz=11.5,line=17,before=6,align=A.LEFT)

def marker(t,k):
    hd(t,k,new=True,record=False)
    p=doc.add_paragraph()
    space(p,0,0,1);run(p,'',1)
    return p
f1=marker('目　錄','contents')
f2=marker('目　錄（續）','contents2')
fi=marker('圖目錄','figList')
ti=marker('表目錄','tabList')
hd('符號與縮寫','symbols',new=True,record=False)
table([['符號','定義','單位或說明'],
['x、y','以板心為原點的平面座標','mm'],
['L、a','當下完整裂縫弧長、右尖端累計延伸量','mm 或 m，依式換算'],
['Δσ、η','垂直拉應力範圍與有號剪拉比','MPa、無因次'],
['E、ν','楊氏係數與泊松比','MPa、無因次'],
['FⅠ、FⅡ','兩模態無因次尖端係數','張開、面內滑移'],
['ΔKⅠ、ΔKⅡ','應力強度因子範圍，剪切保留符號','MPa√m'],
['θ、ψ','相對轉角、新段全域方位角','度'],
['C、p','Paris 型成長律的常數及指數','見表 2-1'],
['ΔN、Δa','每步循環數與擴展長度','次、mm'],
['N、m','短邊與一般裂縫段的元素數','個'],
['L、M、P、H、D','由粗到細的五種空間網格','見表 2-2'],
['r、e','決策前風險分數、原提案向量誤差','mm 或 µm'],
['d、D','同步尖端距離、逐條最大距離','mm 或 µm'],
['E、S_H','末端相對偏差、H 求解節省率','%'],
['P95','由小至大排序的第 95 百分位','採最近秩定義'],
['BEM、FEM','邊界元素法、有限元素法','兩種空間離散方法'],
['MTS','最大環向應力準則','決定每步轉向'],
['F、A、R','固定、交替與不規則剪力','載重歷程代號'],
['S、Z','初始直裂縫、初始雙折角裂縫','測試組別']],
[3.45,7.72,4.36],fs=10.3,lh=15.2,pad=61,first=True)
note('註　單獨的 L、D 可表示幾何量或網格代號，E 在材料式中表示楊氏係數，在評分式中表示末端相對偏差。正文依上下文及下標區分。1 mm = 1,000 µm。')
section('body')

# ── ch1 ──
# Body pages 1 to 3
hd('第一章　緒論','ch1')
h2('1.1　從起裂方向到完整路徑','c11')
para('在一塊受拉平板上開圓孔，移除多少重量可以直接由面積求出。若板內已經有裂縫，孔洞如何改變裂縫尖端的應力場，則取決於孔的位置、裂縫形狀及外力方向。同一個圓孔可能使一處尖端的張開作用減弱，同時增加另一處的剪切作用。只知道減重百分比，無法推得承載能力會損失多少。')
para('早期的邊界元素專題曾以直裂縫與鋸齒裂縫為出發點，關注應力強度因子及裂縫轉向。若要進一步追蹤擴展，困難在於前一步的答案會成為下一步的幾何。一次方向估計偏差會改變尖端位置與局部座標，進而改變下一個載重區塊的解。即使此時重新細算，已經走過的折線仍然存在。')
para('以一段長 1 mm 的裂縫增量為例，方位角誤差若為 1°，其橫向偏移約為 1 × sin 1° = 0.0175 mm。若只檢查終點，前幾次偏移可能因後續反向轉折而互相抵消。因此本研究在相同累積循環數下逐步對齊兩條軌跡，保留沿途最大的尖端距離。')
h2('1.2　研究目的','c12')
para('本研究以 C++ 建立可重算完整裂縫折線的邊界元素程式，並在每次擴展前讓代理判斷是否需要更細的離散。問題分成三項。',after=7)
para('在只取得目前幾何、當步載重與低成本求解結果的情況下，能否估計混合模態尖端參數，進而決定新段的方位與長度？','步進決策')
para('對訓練時沒有出現的雙折角與偏心孔組合，代理走出的路徑和全程細算結果相距多遠？誤差是否隨載重換向而增大？','幾何轉移')
para('若將細網格求解次數減少至少 90%，路徑差異能否留在事前設定的範圍內？相同次數改用隨機排程，結果又有何差異？','計算成本')

h2('1.3　相關研究','c13',True)
para('線彈性破壞力學利用尖端奇異場描述裂縫附近的應力。Hills 等人的專書整理分布差排求解裂縫問題的方法 [1]。Crouch 以位移不連續量建立平面彈性邊界元素模型 [2]，使裂縫面上的相對位移可以作為未知量。對折線裂縫而言，沿各段設定局部方向，可以保留前面每個轉折對尖端的作用。')
para('Di Pisa 與 Aliabadi 將雙重邊界元素法用於組合板結構的疲勞裂縫分析 [3]。Santana 與 Portela 進一步探討裂縫成長、交互作用與連結 [4]。本研究借用沿邊界離散的思路，在一塊板內僅追蹤一條裂縫，外框與孔洞採單層力分布，裂縫另採常數位移不連續元素。')
para('Erdogan 與 Sih 的最大環向應力準則提供混合模態下的轉向依據 [5]。Paris 與 Erdogan 討論以應力強度因子範圍描述疲勞裂縫成長率 [6]。Cotterell 與 Rice 則分析小幅彎曲與折角的裂縫 [7]。本文把轉向與成長率合併為一個離散步進模型，並以當步完整幾何重新求解，避免把小角度近似直接套用到多次大幅折轉。')
h2('1.4　學習方法扮演的角色','c14')
para('多精度計算可用低成本模型取得大量資訊，再將高成本模型用於需要較高可信度的狀態 [8]。Foucart 等人研究以深度強化學習做自適應網格細化 [9]。Hao 與 Hossain 則研究將力學資訊加入異質材料的裂縫路徑預測 [10]。這些工作分別涉及網格選擇與路徑學習，不能直接提供本文的細算節省率。')
para('本文選用監督式學習。第一個模型根據兩層網格的差異修正尖端係數，第二個模型預估位移增量的誤差，再由決策規則選擇是否加密。程式會觀測、選擇動作、更新幾何並再次觀測，因此下文稱此控制流程為「代理」。所有決策都在本機以數值特徵完成，未訓練大型語言模型，也未透過獎勵函數訓練強化學習策略。')

h2('1.5　研究範圍與驗收條件','c15',True)
para('本研究固定圓孔與初始裂縫後，針對同一個試片求兩條獨立路徑。參考組每步都用細網格估計應力強度因子，代理組依自己的風險判斷追加求解。兩組共用載重歷程、擴展律及步數，不共用中途的裂縫頂點。')
para('為避免依測試結果調整判準，先在本機版本控制中記錄容許值與比較方式，再產生測試試片。判定涵蓋全部路徑，以及初始雙折角且剪力逐步換向的子組。兩者都必須符合表 1-1。')
table([
['指標','統計方式','要求'],
['路徑完整性','走完 16 步，已解元素中心開口為正','全數符合'],
['最大同步偏差','逐條取最大尖端距離，再取第 95 百分位','≤ 0.10 mm'],
['末端相對偏差','末端距離除以參考新增弧長，取第 95 百分位','≤ 1%'],
['方位角差','所有步之最短角距離平均','≤ 1°'],
['步長差','所有步之絕對相對誤差平均','≤ 1%'],
['細算使用率','實際 H 求解數除以全程 H 求解數','≤ 10%']],
[3.02,9.55,2.97],nums=(2,),caption=('t11','表 1-1　兩個主要判定群體共同適用的事前條件'),pad=69)
note('註　H 為本研究部署時最細的網格。百分位採升冪排序後第 ⌈0.95n⌉ 筆。最大同步偏差與末端相對偏差分別判定，另統計兩項同時合格的條數。')
h3('為什麼同時使用兩個距離尺度')
para('0.10 mm 是板寬的 0.05%。若參考裂縫只向前走 3 mm，末端偏差 0.08 mm 在絕對尺度看來不大，換成新增弧長的比例卻達 2.67%。兩個尺度並列，可以防止短路徑的相對誤差被忽略。')
para('表中條件用於比較兩種計算流程，沒有對應特定材料、公差或安全規範。本文沒有搜尋最佳孔徑，也沒有量測斷裂載重。早期構想中的減重與強度保留比例只能作為研究動機。')

# ── ch2a ──
hd('第二章　裂縫擴展的力學模型','ch2',new=True)
h2('2.1　幾何、載重與基本假設','c21')
para('考慮寬 200 mm、高 400 mm 的等厚平板，原點位於板心。材料均質、等向、線彈性，採平面應力，泊松比為 0.30。忽略體力與慣性效應，將每個載重區塊視為一個準靜態問題。應力平衡、應變與本構關係為')
eq(r'\nabla\cdot\boldsymbol{\sigma}=\mathbf{0},\quad \boldsymbol{\varepsilon}=\tfrac12(\nabla\mathbf u+\nabla\mathbf u^{T}),\quad\boldsymbol{\sigma}=\mathbf C:\boldsymbol{\varepsilon}','2-1')
para('板內可有一個圓孔。用均勻背景應力表示外框的牽引力範圍，其中 Δσ 為垂直拉應力範圍，η 為有號剪拉比，n 為外法向量。孔緣與裂縫面不受外力。')
eq(r'\Delta\boldsymbol{\sigma}^{\infty}=\Delta\sigma\begin{pmatrix}0&\eta\\ \eta&1\end{pmatrix},\qquad \Delta\mathbf t=\Delta\boldsymbol{\sigma}^{\infty}\mathbf n','2-2')
figure('plate','圖 2-1　平板的牽引方向、既有裂縫與右尖端局部座標',14.55)
para('裂縫由左至右依序連接，左尖端不推進。以最後一段切向量 t 為局部正軸，其左法向量為 n。程式對每一段檢查橫座標嚴格遞增、端點位於板內，且線段與孔保持正間隙。這使計算排除了回折、自交、接觸與孔緣合併。')
note('圖中板與圓孔採示範試片的幾何，載重箭頭表示正剪拉比時的方向。右圖為局部放大示意。')

h2('2.2　應力強度因子與轉向','c22',True)
para('當裂縫尖端外的小尺度塑性區可以忽略時，線彈性近場應力的首項與距尖端距離 ρ 的平方根成反比。I 型表示裂縫張開，II 型表示面內滑移。對同一區塊內的比例載重，兩個應力強度因子範圍可由式（2-3）的係數描述 [1]。')
eq(r'\Delta\sigma_{ij}(\rho,\theta)=\frac{\Delta K_I f_{ij}^{I}(\theta)+\Delta K_{II} f_{ij}^{II}(\theta)}{\sqrt{2\pi\rho}}+O(1)','2-3')
para('求解器以板半寬 100 mm 為長度單位。令 L 為當下完整裂縫弧長，包含初始段與全部新增段。由無因次係數 F 轉回強度因子時，將 L 換成公尺，使輸出為 MPa√m。')
eq(r'\Delta K_\alpha=\Delta\sigma\,F_\alpha\sqrt{\pi L/2},\qquad \alpha\in\{\mathrm I,\mathrm{II}\}','2-4')
h3('最大環向應力準則')
para('對張開中的尖端，使用最大環向應力準則（maximum tangential stress, MTS）[5]。以上一段切線為零度，逆時針為正。沿候選角 θ 的奇異項強度為')
eq(r'\Delta K_{\theta}=\cos^2\!\frac{\theta}{2}\left(\Delta K_I\cos\frac{\theta}{2}-3\Delta K_{II}\sin\frac{\theta}{2}\right)','2-5')
para('對 θ 微分，令導數為零。取對應最大張應力、且連續通過純張開解的分支。將根式有理化，即可避免分母在 II 型分量趨近於零時消失。')
eq(r'\Delta K_I\sin\theta+\Delta K_{II}(3\cos\theta-1)=0')
eq(r'\theta_j=2\tan^{-1}\!\left(\frac{-2\Delta K_{II}}{\Delta K_I+\sqrt{\Delta K_I^2+8\Delta K_{II}^2}}\right)','2-6')
para('純 I 型時 θ = 0，正的純 II 型極限約為 −70.53°。本文的 II 型強度範圍保留符號，換向時可改變轉角正負。若把剪切強度先取絕對值，鏡射試片就可能被誤判成朝同一側偏轉。')
para('MTS 給出局部起裂方向。本文以有限直線段實作這個方向，再於下一個頂點重新求解。此離散路徑對步長有依賴性，第五章將以相同總循環數檢查。')

h2('2.3　從每循環成長率換算每步長度','c23',True)
para('決定方向後，仍須指定裂縫在該方向前進多少。本文參照 Paris 成長律 [6]，以式（2-5）沿當步 MTS 方向的 ΔKθ 作為混合模態驅動量。這是為數值實驗選用的等效方式，沒有用特定材料的疲勞試驗標定。')
eq(r'\frac{\mathrm da}{\mathrm dN_c}=C(\Delta K_\theta)^p,\qquad \Delta a_j=10^3\,\Delta N_c\,C(\Delta K_{\theta,j})^p','2-7')
para('式（2-7）中 a 為右尖端累計延伸量。左端固定，每步的完整弧長 L 增加 Δa。式（2-4）的 L／2 只用作正規化基準。右式取區塊起點的驅動量，乘以 10³ 後將增量換成 mm。以 ψ 表示相對板水平軸的方位角，則右尖端位置 p 的更新為')
eq(r'\psi_j=\psi_{j-1}+\theta_j,\qquad \mathbf p_{j}=\mathbf p_{j-1}+\Delta a_j\begin{pmatrix}\cos\psi_j\\ \sin\psi_j\end{pmatrix}','2-8')
table([
['參數','本研究設定','物理意義'],
['Δσ','78 至 84 MPa','同一試片在全部區塊保持固定'],
['ΔN','20,000 次','每條路徑共 320,000 次循環'],
['p','3','強度範圍對步長的冪次'],
['C','10⁻¹¹','單位為 m／循環／(MPa√m)³'],
['尖端','僅向右推進','左端參與求解，位置固定']],
[2.2,4.2,9.1],caption=('t21','表 2-1　載重區塊與示例成長律參數'),pad=66)
h3('步長對尖端誤差的敏感度')
para('若 ΔKθ 為 15 MPa√m，則一個區塊延伸 0.675 mm。強度範圍提高 1% 時，步長變成原來的 1.01³ 倍，約增加 3.03%。這是判定加密時同時考慮方向和長度的原因。僅以轉角大小判斷，可能低估大步長造成的位移誤差。')
para('主試驗沒有為步長設下限、上限或固定值。模型忽略門檻值、過載遲滯、塑性、閉合與快速斷裂上限。在本研究中，循環數用來對齊兩組的計算進度，不能解讀成試片實際可承受的壽命。')

# ── ch2b ──
h2('2.4　折線裂縫的邊界元素離散','c24',True)
para('在已滿足平衡方程的均勻應力場上疊加兩類解。矩形外框及圓孔以 Kelvin 點力基本解沿直線元素積分，未知量為各元素的常數力密度 f。裂縫將每一段再細分為直線小段，以常數位移跳量表示兩面相對位移，保留每一個舊轉折點 [1, 2]。')
para('在平面應力下以 U = E[u]／(4π) 縮放位移跳量，E 為楊氏係數。對任一來源小段，方向由端點 A 指向 B。定義向量 r 為觀測點與來源端點之差，並引入下列二階矩陣。')
eq(r'\mathbf G(\mathbf r)=-\log\|\mathbf r\|\,\mathbf I+\frac{\mathbf r\mathbf r^T}{\|\mathbf r\|^2},\qquad\mathbf T(\mathbf r,\mathbf t)=-\partial_{\mathbf t}\mathbf G(\mathbf r)','2-9')
para('當觀測點 x 位於裂縫元素中點，該處左法向的牽引力由兩個端點差排的貢獻相減。觀測元素切向量使用當地的 t，來源的 U 保持在全域座標。')
eq(r'\Delta\mathbf t_{AB}(\mathbf x)=[\mathbf T(\mathbf x-\mathbf B,\mathbf t)-\mathbf T(\mathbf x-\mathbf A,\mathbf t)]\mathbf U_{AB}','2-10')
para('在長度為 ℓ 的同一元素上，自作用矩陣簡化為 −4I／ℓ。對外框與孔，沿觀測元素取牽引力平均，使用式（2-9）的端點差積分。外框循逆時針，孔洞循順時針，兩者均取線段的右法向。')
h3('固定邊界與變動裂縫分開求解')
para('用 A、B、C、D 表示兩類未知量的四個作用矩陣。前兩式的 b、d 用來抵銷背景應力造成的多餘牽引力。A 另含去除剛體自由度的平衡條件。')
eq(r'\mathbf A\mathbf f+\mathbf B\mathbf U=\mathbf b,\qquad \mathbf C\mathbf f+\mathbf D\mathbf U=\mathbf d','2-11')
eq(r'(\mathbf D-\mathbf C\mathbf A^{-1}\mathbf B)\mathbf U=\mathbf d-\mathbf C\mathbf A^{-1}\mathbf b','2-12')
para('先對不隨裂縫移動的 A 做一次 LU 分解，其後透過線性求解完成消去。每個程式、孔形與網格層可重用分解結果。B、C、D 隨折線更新，每一步都重新組裝，沒有沿用其他路徑的尖端解。')

h2('2.5　尖端係數的恢復與網格層級','c25',True)
para('常數位移不連續元素無法直接表示尖端的平方根變化。本文以同一組弧長分割的直裂縫作校正。令首尾節點弧長分別為 0 與 L，第 i 個小段的中點為 ξᵢ。以單位遠場牽引力求得末段跳量尺度 R，將末段的 U 投影到尖端局部軸。')
eq(r'R=\frac{L}{2}\prod_{i=0}^{M-1}\frac{L-\xi_i}{L-s_i},\qquad F_I=\frac{\mathbf U_{M}\cdot\mathbf n}{R},\quad F_{II}=\frac{\mathbf U_{M}\cdot\mathbf t}{R}','2-13')
para('式（2-13）中的 M 是裂縫小段總數。它在無限板直裂縫、均勻牽引下可由離散方程推得，推導列於附錄 A。對折線與有限板，沿用相同校正屬數值近似，需另以網格加密及獨立有限元素解檢查。')
table([
['層級','短邊 N','每段 m','用途'],
['L','16','3','低成本差異估計'],
['M','32','6','低成本主解與單網格對照'],
['P','48','10','精算時的第一層'],
['H','96','20','部署與參考共用的最細層'],
['D','192','40','另選 24 條路徑檢查網格敏感性']],
[1.65,2.32,2.33,9.25],nums=(1,2),caption=('t22','表 2-2　各層網格的邊界分割與功能'),pad=59)
note('註　長邊與圓孔各用 2N 個元素。初始第一段用 6m 個小段，後續既有段與新增段各用 m 個。以 (1 − cos(πi/n))／2 分割每段，在端點附近較密。')
h3('細算的定義')
para('對每一個分量，低成本外推值與參考值採用相同形式的一階誤差消去。')
eq(r'F_0=2F_M-F_L,\qquad F_\mathrm{ref}=2F_H-F_P,\qquad F_\mathrm{dense}=2F_D-F_H','2-14')
para('若主導誤差與網格尺度成正比，間距減半時兩層外推可消去該項。邊界曲率、急轉折與裂縫尖端的離散誤差不必遵守相同階次，本文不預設其精度已達收斂。加密時全域切換外框、孔緣與裂縫的離散層級，沒有逐一挑選局部元素。')

# ── ch3a ──
hd('第三章　代理設計與驗證方法','ch3',new=True)
h2('3.1　每一步的觀測與動作','c31')
para('每進入一個載重區塊，代理讀入目前折線、孔洞資料與該步載重，計算 L、M 兩層解。它先產生一個低成本增量向量，再決定是否用 P、H 兩層重算當步。代理不能讀取全程細算路徑的頂點、下一步剪力或未來誤差。')
figure('loop','圖 3-1　代理在一個載重區塊內的決策流程')
para('代理對方向與長度的判定受式（2-5）至（2-8）約束。若風險低，便用回歸修正後的兩個尖端係數決定轉向與步長。若風險高，改用同一位置細算得到的係數。兩種情況均只加入一個新頂點，下一個區塊不回頭更正過去的頂點。')
h3('同一步精算能做什麼')
para('設代理在第 j 步開始前已向上偏移 0.01 mm。即使本步採用細算，求解的仍是向上偏移後的裂縫。這一次精算可以減少當步的近似誤差，卻不保證兩條路徑重新重合。本研究因此將「在相同幾何下的單步誤差」與「各自推進後的累積誤差」分開評估。')
para('當任何實際求解出現非正的法向位移跳量、非數值結果或非法幾何，程式停止並回報錯誤。這是本求解器的適用範圍檢查，無法代替接觸分析。')

h2('3.2　由兩層外推學習尖端修正','c32',True)
para('每個開發試片先由全程細算生成示範。在同一條示範折線上，另用 L、M 兩層計算可見特徵。這樣比較的高低精度差只反映當步的數值近似。訓練時使用示範狀態，測試則完全使用代理走出的狀態，兩者的分布未必相同。')
para('以 x 表示 28 個特徵，包含尖端係數、低成本解之差、最後幾個轉角、段長比例、孔洞相對位置及載重。完整定義列於附錄 B。回歸目標是參考兩分量與低成本外推兩分量之差，避免要求學習器從頭近似整個應力場。')
eq(r'\mathbf y_i=\mathbf F_{\mathrm{ref},i}-\mathbf F_{0,i},\qquad\widehat{\mathbf F}_i=\mathbf F_{0,i}+\mathbf B^T\boldsymbol{\phi}(\mathbf x_i)','3-1')
para('採嶺迴歸 [11]，對兩個分量共用特徵展開 φ，以平方殘差加上係數懲罰擬合。截距不施加懲罰，程式以 LAPACK 解線性方程組。')
eq(r'\min_{\mathbf B}\sum_i\|\mathbf y_i-\mathbf B^T\boldsymbol{\phi}(\mathbf x_i)\|_2^2+\lambda\sum_{k>0}\|\mathbf B_{k,:}\|_2^2','3-2')
h3('選擇模型時以試片為單位')
para('72 塊訓練試片分成六折，每折 12 塊。同一試片的三種載重和所有步驟都在同一折。每次使用其餘五折擬合，再預測留出的試片。將估計尖端量換算成增量向量後，取其與同位置細算向量的距離 e。模型選擇分數為 e 的平均加上 0.25 倍第 95 百分位。')
table([['特徵展開','最佳 λ','平均 e（µm）','P95（µm）','選擇分數（µm）']]+[[['一階','二階','部分三階'][d-1],f"{float(z['lambda']):g}",*(f"{1000*float(z[x]):.4f}" for x in ['mean_mm','p95_mm','objective_mm'])] for d in (1,2,3) for z in [min((v for v in read(R/'model/crossfit.csv') if int(v['degree'])==d),key=lambda r:float(r['objective_mm']))]],[3,2,3.35,3.35,4.1],nums=(1,2,3,4),hl=(3,),caption=('t31','表 3-1　六折留出預測中各階最佳設定'))
note('註　每種展開測試 λ = 0.001、0.01、0.1、1、10。三階只加入由 12 個指定變數組成的三次單項式。最終模型選 λ = 1，每一模態 799 個係數。P95 代表第 95 百分位。')

h2('3.3　學習何時應該加密','c33',True)
para('風險模型的訓練標籤來自上一節的六折留出結果。若用已經看過同一條路徑的模型產生誤差標籤，可能會低估遇到新試片時的偏差。每一筆資料除了原有的 28 項特徵，另加推估步長、轉角與修正幅度等八項。')
para('依極度隨機化樹的原理 [12]，建立 64 棵回歸樹。每個節點抽取 24 個變數與切分點的候選組合，選擇平方誤差降低最多者。樹深上限為 11，每葉至少八筆。每棵樹預測局部位移向量的誤差大小。')
eq(r'e_j=\|\widehat{\mathbf v}_j-\mathbf v_{\mathrm{ref},j}\|_2,\qquad r_j=\max\{\mu_j+w s_j,\ f\|\widehat{\mathbf v}_j-\mathbf v_{0,j}\|_2\}','3-3')
para('其中 v₀ 為單用雙網格外推所走的增量，帶帽記號代表經學習修正的候選增量。μ 和 s 分別為各棵樹預測的平均與母體標準差。第二項讓修正幅度很大時仍保有風險下限。e 僅在開發或事後驗證時計算。')
h3('校準與鎖定')
para('32 塊校準試片提供 1,536 個步進狀態。比較 w 為 0、0.25、1 及 f 為 0.05、0.10、0.15 的九個組合。每組都以自身風險分數的第 95 百分位為門檻，計算加密後剩下的單步均方誤差，選出 w = 0.25、f = 0.05。超過門檻即採用兩層細算結果。')
eq(r'r_j>0.0003372954415\ \mathrm{mm}\quad\Longrightarrow\quad\mathbf F_j=2\mathbf F_{H,j}-\mathbf F_{P,j}','3-4')
para('即使分數未超過門檻，只要校正後開口型係數不合法、方向改變超過 3°，或步長變化超過修正後步長的 5%，仍要求細算。這些比較以低成本外推為起點，與上一段的自然轉角無關。全程未設細算配額。')
para('以選定策略在校準集重新獨立推進，細算 76 次，逐條最大偏差的 P95 為 0.00388 mm。風險分數有長度單位，只用來選擇動作，不能解讀為每步誤差上限、量測解析度或信賴界限。')

# ── ch3b ──
h2('3.4　試片與載重歷程','c34',True)
para('以 C++ 的 mt19937_64 產生合成試片。初始右尖端橫座標介於 −16 與 12 mm，縱座標介於 −90 與 −66 mm。首段長 18 至 22 mm，相對水平軸的角度介於 −8° 與 8°。既有短折段長 0.6 至 1.2 mm，相對首段方向左右交替偏轉 12° 至 21°。')
table([['集合','試片','初始折角','孔半徑（mm）','孔心（mm）'],
['訓練 T','72','0 或 1','0、20、25、30','(0, 0)'],
['校準 V','32','0 或 1','0、20、25、30','(0, 0)'],
['測試 S','64','0','0、20、25、30','(0, 0)'],
['測試 Z','64','2','22、29','(±7, 3)']],
[2.7,1.6,2.7,5.2,3.3],nums=(1,),caption=('t32','表 3-2　幾何分組與互斥的資料用途'))
note('註　半徑為 0 表示無孔。訓練與校準各有一半為直裂縫。測試 Z 同時改變孔與折角，無法把差異單獨歸因於其中一項。')
para('固定剪力 F 的 η 在 −0.065 至 0.065 間取值後保持不變。交替剪力 A 固定振幅 0.08 至 0.145，每一步換號。不規則剪力 R 的振幅每步在 0.045 至 0.16 間取值，連續 1 至 4 步同號後換號。每塊試片各做三種歷程。')
figure('loads','圖 3-2　示範試片的剪拉比 η 隨載重區塊變化',14.2)
note('註　橫軸是區塊編號，縱軸為剪應力與垂直拉應力範圍之有號比值。每個區塊內只施加比例載重，區塊間的剪力反轉由輸入檔給定。')

h2('3.5　對照策略與盲測順序','c35',True)
para('在所有組別中，裂縫尖端的推進一律使用相同的 MTS 與 Paris 型律。除全程細算外的六種策略先分別跑完，寫出逐步紀錄，再用 SHA-256 計算檔案摘要並提交本機版本控制。封存後才逐條計算全程參考解，並檢查封存紀錄沒有改動。')
table([['方法','每步做的事','追加 P、H 的條件'],
['單網格','只解 M','不追加'],
['雙網格外推','解 L、M，取兩層外推值','不追加'],
['僅學習修正','在雙網格外推上加回歸修正','不追加'],
['固定排程','同上','固定第 8 步'],
['隨機排程','同上','等總次數、不放回抽樣'],
['自適應代理','同上，另估計誤差風險','超過門檻或觸發保護'],
['全程細算','直接解 P、H，取細算外推值','每一步']],
[3.15,7.35,5.05],caption=('t33','表 3-3　七種獨立推進策略與其網格選擇'),hl=(6,),pad=72)
note('註　隨機排程只取得代理的全批細算總數，在所有區塊位置中抽取。固定與隨機排程都執行學習模型，但風險分數不決定加密。')
h3('避免把參考答案帶入測試')
para('一塊試片的三條路徑共用初始形狀。若把同一試片的不同載重分到訓練與測試，第一步的幾何便會重複出現。為避免此問題，資料先按試片切分，再展開三種載重，並檢查三個用途的完整初始頂點序列沒有交集。')
para('訓練、校準、測試種子依序為 732901、732902、732903。指標和主要群體的事前紀錄見 PROTOCOL.md，最終決策規則見 LOCK.md。這些是本機可追溯的紀錄，未經第三方預註冊。')
para('每次外框分解、逐步求解及輸出記錄的時間均計入各流程。比較的是同一台主機依序執行的一次整批時間，另外保存 CPU 累計秒數。不同程式的實測時間會受系統負載與數值函式庫影響。')

h2('3.6　如何比較兩條已經走過的路徑','c36',True)
para('令 a 與 b 分別為代理及參考的步末座標，j 表示已完成的載重區塊數。每一條路徑的最大同步偏差 D 與相對末端偏差 E 定義如下。')
eq(r'd_j=\|\mathbf a_j-\mathbf b_j\|_2,\qquad D=\max_{1\leq j\leq16} d_j,\qquad E=\frac{d_{16}}{\sum_{j=1}^{16}\Delta a^{\mathrm{ref}}_j}\times100\%','3-5')
para('D 對沿途最偏離的位置敏感，E 則指出累積偏移占參考新增弧長的比例。初始裂縫在兩組相同，故不把它列入 E 的分母。另以所有步的平均絕對方位角差和平均絕對相對步長差評估每次決策。')
eq(r'e_{\psi,j}=\left|\mathrm{wrap}_{[-180^\circ,180^\circ]}(\psi_j-\psi_j^{\mathrm{ref}})\right|,\qquad e_{a,j}=\frac{|\Delta a_j-\Delta a_j^{\mathrm{ref}}|}{\Delta a_j^{\mathrm{ref}}}','3-6')
h3('分開衡量前進速度與曲線形狀')
para('若一條路徑只是走得稍快，同步距離仍會增大。本文另將兩組新增弧長各自正規化為 0 至 1，比較相同弧長比例下的最大距離。再對兩條曲線共同涵蓋的橫座標範圍，比較其最大縱向差。兩組折線在各分段上的差是仿射函數，距離為凸函數，取所有分段端點聯集即可得到最大值。')
para('鋸齒形狀另以反向次數描述。捨去局部轉角絕對值小於 3° 的段，再計算相鄰保留轉角的變號次數。門檻可濾掉微小擺動，但也可能讓相當接近的兩條路徑得到不同計數。')
h3('節省率與抽樣不確定性')
eq(r'S_H=\left(1-\frac{N_{H,\mathrm{agent}}}{N_{H,\mathrm{ref}}}\right)100\%','3-7')
para('同一試片的三條路徑彼此相關。因此每次在 S、Z 組內各有放回抽取 64 塊試片，保留抽中試片的三種載重與所有方法。以種子 731771 重抽 5,000 次，取第 2.5 與第 97.5 百分位。區間描述本試片生成規則下的變異，沒有涵蓋材料參數和模型形式的不確定性。')

# ── ch4a ──
# Primary measurements from the sealed run
models=['medium','extrapolate','learned','periodic','matched','agent']
mn=['單網格','雙網格外推','僅學習修正','固定第 8 步','等次數隨機','自適應代理']
metrics={m:asdict(read(R/'eval'/m/'summary.csv')) for m in models}
U=metrics['agent']
measure=asdict(read(R/'eval/agent/paths.csv'),'id')
allrows=read(R/'blind/agent/steps.csv')
refrows=read(R/'truth/reference/steps.csv')
demokey='Z-732903-0004A'
demo=[r for r in allrows if r['id']==demokey]
demoref=[r for r in refrows if r['id']==demokey]
demod=[r for r in read(R/'eval/agent/steps.csv') if r['id']==demokey]
hd('第四章　數值驗證與主要結果','ch4',new=True)
h2('4.1　靜態尖端解是否可信','c41')
para('無限板斜直裂縫的兩端係數與解析解最大絕對差為 1.31 × 10⁻¹¹。由於尖端校正本來就使用直裂縫解，這項檢查主要驗證組裝與正負號。有限板含孔直裂縫另以 28 個 Chebyshev 模態為裂縫基底，與同一外框 N = 48、裂縫 m = 10 和 20 外推的結果相比，最大分量差為 1.91 × 10⁻⁶。')
para('為避免兩種解法共用外框模型而漏掉系統誤差，再以二次三角形有限元素獨立離散六個靜態案例。利用交互作用積分取得右尖端的兩個有號分量 [13]。網格採 Gmsh，有限元素組裝採 scikit-fem [14, 15]。詳細條件與核對方式列於附錄 A。')
static96=[r for r in read(R/'analysis/static.csv') if r['N']=='96']
table([['例','BEM I','FEM I','BEM II','FEM II','最大分量差']]+[
[r['id']]+[numeric(r,k,6) for k in ('bem_I','fem_I','bem_II','fem_II','max_abs_F')] for r in static96],
[1.1,2.65,2.65,2.8,2.8,3.35],nums=tuple(range(1,6)),hl=(5,),fs=10.3,lh=15,pad=48,caption=('t41','表 4-1　六個靜態案例的無因次尖端係數比較'))
note('註　S0、S1 是直裂縫，其餘四例含轉折。本表的 S0 至 S5 是靜態案例編號，與路徑測試的 S 組分開。BEM 採 P、H 兩層外推，FEM 為較細網格與外半徑係數 0.85 的解。')
figure('convergence','圖 4-1　各層外推與較細有限元素解的距離',13.8)
para('最大絕對差出現在 S4。S5 的 II 型係數非常接近零，兩法異號，但轉向角只差 0.0432°。此時相對誤差可能因分母太小而失真，故採絕對差。',line=20)

h2('4.2　未見試片的路徑偏差與細算量','c42',True)
para('兩組均走完全部 384 條路徑。代理在 6,144 個區塊內追加 309 次 H 求解，少算 5,835 次，節省 94.97%。最難直接由訓練資料涵蓋的雙折角交替組 Z-A 共 64 條，1,024 步中有 29 步加密。兩個主要判定群體均通過表 1-1 的全部條件。')
table([
['主要指標','全部路徑','Z-A 子組','事前條件'],
['完整路徑','384／384','64／64','全數完成'],
['最大同步偏差 P95','0.004986 mm','0.005055 mm','≤ 0.10 mm'],
['末端相對偏差 P95','0.0732%','0.0678%','≤ 1%'],
['平均絕對方位角差','0.00980°','0.01058°','≤ 1°'],
['平均絕對相對步長差','0.0321%','0.0394%','≤ 1%'],
['細算使用率','5.03%','2.83%','≤ 10%']],
[5.1,3.75,3.65,3.0],nums=(1,2,3),hl=(6,),fs=10.3,lh=15,pad=52,caption=('t42','表 4-2　主要試驗與雙折角交替剪力子組的驗收結果'))
figure('groups','圖 4-2　六組試片的偏差分布與細算使用率',14.65)
note('註　各列 64 條。S 為直裂縫起始，Z 為既有雙折角。左圖以 µm 顯示數值解的差，1 µm = 0.001 mm。右圖虛線為 10% 細算使用率。')
para('全部路徑的末端平均距離為 0.002277 mm。以試片分層重抽，細算節省率的 95% 區間為 93.73% 至 96.13%，最大同步偏差 P95 的區間為 0.00470 至 0.00558 mm。這兩個區間反映試片抽樣的變動。',line=20)

h2('4.3　從一條鋸齒路徑檢查代理的決策','c43',True)
para('圖 4-3 採用 Z 組第 4 塊試片的交替剪力歷程。這是依輸入順序，第一條在兩步要求加密的 Z-A 路徑。示例在產生全程參考答案前選定。孔心位於 (7, 3) mm，孔半徑 29 mm，拉應力範圍 82.39 MPa。起始折線與載重資料保存在 data/demo.csv。')
figure('specimen','圖 4-3　Z-0004-A 的實際比例路徑與加密步末偏差')
para('前兩步的方位角分別為 −9.26° 和 27.78°，對應長度 0.361 與 0.662 mm。剪力換號後，模型計算所得的方向及步長一起改變。圖上兩條折線幾乎重合，下面的長條圖將兩尖端的距離改以微米表示。')
para('第 4 步的風險為 0.5791 µm，高於 0.3373 µm 的門檻。代理加密後，當步方位角只差 0.00145°，但同步位置偏差仍從 0.375 µm 增為 0.390 µm。第 6 步也加密，當步位置偏差則由 0.451 µm 降為 0.427 µm。這兩步說明加密無法消除先前的路徑差。')
para('16 步後，代理新增弧長 9.4042 mm，參考新增 9.4013 mm。兩尖端相距 0.002770 mm。這條路徑細算兩次，節省率為 87.5%，低於整批目標。逐步資料列於附錄 C。')

# ── ch4b ──
h2('4.4　載重換向與鋸齒形狀','c44',True)
para('同一塊試片固定幾何與拉應力範圍，只改變剪力歷程，即可觀察裂縫擴展對外力方向的反應。圖 4-4 的三條全程參考路徑從同一個右尖端出發。')
figure('exampleload','圖 4-4　Z 組第 4 塊試片在三種剪力歷程下的參考路徑')
table([['剪力','條數','平均新增弧長','參考反向次數','代理計數相同'],
['固定 F','128','8.227 mm','0 至 1','127'],
['交替 A','128','9.274 mm','14 至 15','128'],
['不規則 R','128','9.037 mm','5 至 12','127']],
[3.,1.55,3.74,3.66,3.8],nums=(1,2,3,4),caption=('t43','表 4-3　不同剪力歷程下的弧長與有效轉角反向次數'),hl=(2,))
para('固定剪力下，128 條中有 80 條沒有有效反向，其餘 48 條只有一次。逐步交替時，93 條有 15 次反向，35 條有 14 次。鋸齒主要來自區塊間剪力換向，沒有在程式中預先指定哪一步向上或向下。')
para('按 3° 計數規則，代理有 382 條與參考相同。Z 組第 21 塊的固定剪力路徑，第 2 步分別為 3.013° 與 2.997°，因此計為 1 次與 0 次。第 58 塊的不規則剪力路徑，第 5 步為 −2.992° 與 −3.025°，這一段是否納入會影響前後兩次變號，結果為 7 次與 9 次。')
para('這兩個差異來自角度剛好跨過計數門檻。若只報轉折次數，會誇大兩條軌跡在幾何上的差異，因此仍須對照連續距離和方位角。')

h2('4.5　累積偏差和加密位置','c45',True)
para('前四步每個區塊各自計算的同步距離 P95 均小於 1 µm。走到第 16 步，全部路徑的 P95 為 4.986 µm。圖 4-5 各點是當步跨試片的分位數，前後兩點可能來自不同試片。')
figure('evolution','圖 4-5　三種剪力的同步距離與全部路徑的逐步細算量')
para('加密並非均勻分布。第 2 步有 48 次，第 13 至 16 步合計 171 次，占全部 309 次的 55.3%。本研究沒有把步數直接當作觸發條件，但已走過的段數及累計弧長可由幾何特徵反映。不能僅憑這張圖判定造成加密的唯一原因。')
para('按載重歷程加總，固定、交替、不規則三組分別加密 20、103、186 次。固定剪力的加密最少，卻有較大的末段偏差尾端。局部風險小，不代表每一步誤差會互相抵消。')
para('384 條中，253 條完全不加密，61 條加密一次，另有 70 條加密至少兩次。最多有兩條各加密八次。若把節省 90% 的要求放到每一條 16 步路徑，就只能加密一次或零次，符合者為 314 條，占 81.77%。')

h2('4.6　最大偏差發生在哪裡','c46',True)
para('最大同步偏差出現在 Z 組第 23 塊的固定剪力路徑，代理全程未要求額外細算。至第 16 步，代理尖端位於 (19.66141, −85.85573) mm，參考尖端位於 (19.66967, −85.85743) mm，兩者相距 0.008438 mm。')
figure('worst','圖 4-6　Z-0023-F 的位置差沿參考弦線分解')
para('以初始右尖端指向參考終點的直線為弦線。代理終點沿該方向落後 8.250 µm，沿其左法向偏移 1.770 µm。代理新增弧長 13.77017 mm，參考新增 13.77842 mm。此例的主要差異來自前進距離，橫向偏移較小。')
table([['比較方式','全部路徑 P95','Z-A 子組 P95'],
['同循環數下的最大距離','4.986 µm','5.055 µm'],
['同弧長比例下的最大距離','4.986 µm','5.055 µm'],
['共同橫座標範圍的最大縱向差','3.051 µm','4.582 µm']],
[8.1,3.75,3.75],nums=(1,2),caption=('t44','表 4-4　以三種對齊方式衡量新增裂縫折線'))
note('註　表列各路徑先取最大再跨路徑取 P95。前兩個指標在這批資料上取到相同分位數，兩者定義不同。')
para('在 6,144 個配對步驟中，最大方位角差為 0.0899°，最大絕對相對步長差為 0.288%。對末端相對偏差取最大值則為 0.1174%，出現在 Z 組第 26 塊的交替剪力歷程。絕對偏差與相對偏差最差的試片並不相同。')

# ── ch4c ──
h2('4.7　學習修正與加密時機各有多少作用','c47',True)
para('單用 M 網格雖然完全省去 H，逐條最大距離 P95 卻為 175.0 µm，超出 100 µm 的容許值。雙網格外推將它降到 30.6 µm，已通過原訂條件。加入學習修正而不加密，P95 進一步下降至 5.17 µm。')
table([['方法','H 次數','平均 D','P95 D','最差 D','步長差']]+[
[sn,v['H']]+[numeric(v,k,3,1000) for k in ['mean_max_mm','p95_max_mm','worst_mm']]+[numeric(v,'step_mape_pct',4)+'%'] for m,sn in zip(models,mn) for v in [metrics[m]['ALL']]],
[4.1,1.58,2.14,2.16,2.22,2.55],nums=(1,2,3,4,5),hl=(6,),caption=('t45','表 4-5　六種部署方法的全批路徑誤差與細算量'),fs=10.2,pad=50,lh=15)
note('註　D 為各路徑的最大同步距離（µm）。步長差為所有步的平均絕對相對差。')
figure('comparison','圖 4-7　代理與其他學習策略的配對差及 95% 重抽區間',14.8)
para('與僅用學習修正相比，加密讓平均 D 再降 0.158 µm，95% 重抽區間為降低 0.099 至 0.221 µm。與等次數隨機排程相比，平均 D 少 0.048 µm，差值區間由 −0.115 至 0.011 µm，包含零。')
para('固定排程比代理多用 75 次 H，平均 D 卻略低 0.013 µm。兩者配對差的區間同樣包含零。這批資料支持學習修正能降低外推偏差，但尚不足以認定風險選時比固定或等次數隨機排程穩定。',line=20)

# ── ch4d ──
h2('4.8　代理選中的步驟真的比較容易出錯嗎','c48',True)
para('全程參考與代理在後期已位於不同位置，兩者的增量差會混入先前誤差。為了只檢查加密決策，封存後另對代理實際經過的 6,144 個狀態各解一次 P 與 H。此處只取同一個起點的位移向量差，沒有將答案回傳給代理。')
figure('audit','圖 4-8　按決策前風險排序後，各組原提案的實際誤差',14.6)
note('註　每組 614 或 615 步。風險由小到大排序，實際誤差使用加密前的提案。第十組中有 309 步被選中。')
para('被選中的 309 步，原提案平均差為 0.343 µm。其餘 5,835 步平均差為 0.197 µm。前者約為後者的 1.75 倍。全部步驟的平均差由原提案的 0.204 µm 降至採用後的 0.187 µm，加密去除了 8.47% 的絕對距離總和與 14.31% 的平方距離總和。')
h3('選時的漏判')
para('將原提案依實際誤差降冪排列，取前 309 步，代理只選中其中 63 步，約占 20.4%。若等機率抽取 309 步，期望重合數約為 309²／6,144 = 15.5 步。代理傾向挑出較難的狀態，但距離理想排序仍遠。')
para('最大的未加密誤差發生在 Z 組第 43 塊的交替剪力歷程第 2 步。估計風險為 0.310 µm，未超過門檻，實際向量差卻達 1.469 µm。風險模型學到的是局部差異的大小，無法直接預知該差異會與後續偏移同向累積或互相抵消。')

# ── ch5a ──
hd('第五章　數值敏感性與計算成本','ch5',new=True)
h2('5.1　參考路徑會隨解析度改變多少','c51')
para('依事前安排，取 S、Z 各前四塊試片的三種載重，共 24 條。主參考用 P、H 外推。更細組改用 H、D 外推，步數仍為 16。半步組維持 P、H，每個載重區塊內分兩次各走 10,000 循環，中途重新計算方向與長度。')
sense={m:asdict(read(R/'study'/('eval_'+m)/'summary.csv')) for m in ['agent','dense','agent_vs_dense','half']}
table([['比較組合','平均 D','P95 D','最大 D','P95 E']]+[
    [name]+[numeric(v,k,6) for k in ['mean_max_mm','p95_max_mm','worst_mm']]+[numeric(v,'p95_end_pct',4)+'%'] for nm,name in [('agent','代理與主參考'),('dense','更細網格與主參考'),('agent_vs_dense','代理與更細網格'),('half','半步與主參考')] for v in [sense[nm]['ALL']]],
 [5.12,2.62,2.62,2.65,2.58],nums=(1,2,3,4),hl=(4,),fs=10.3,lh=15,pad=48,caption=('t51','表 5-1　同一批 24 條路徑的網格與步進敏感性'))
note('註　D 的單位為 mm，E 的分母為後者新增弧長。半步組在第 2、4、⋯、32 步與主參考第 1 至 16 步對齊。24 個值的 P95 為升冪第 23 筆。')
figure('sensitivity','圖 5-1　改變代理、空間網格或步進次數所引起的路徑差異',14.6)
para('在相同試片中，代理相對主參考的 P95 為 0.005170 mm，細化參考網格便有 0.006565 mm 的 P95 差異。直接改用更細組作基準，代理的 P95 升至 0.011613 mm，仍在事前的絕對偏差尺度內。',line=20)
para('時間步長的影響更大。半步對主參考的 P95 達 0.164632 mm，約為同批代理差的 32 倍。24 條中有 3 條最大同步距離超過 0.10 mm，20 條新增弧長變長。即使兩組都全程細算，沿原方向走完整個區塊，與走到一半重新轉向仍會形成不同折線。',line=20)

# ── ch5b ──
h2('5.2　裂縫移到上半板時的鏡射試驗','c52',True)
para('主要試片的裂縫都在板中心線下方，代理輸入含有帶正負號的位置。為測試它是否保留力學對稱性，主要評分後另抽 32 塊試片，使用種子 928113。把每個頂點與孔心的 y 座標、剪拉比 η 一起反號，在上半板生成 96 條載重歷程。')
para('一組直接將上半板座標送入代理。另一組先鏡射回下半板求解，再將路徑反射回上半板。反射時角度、剪拉比、II 型係數與 y 分量反號，I 型係數與長度保持。兩組都沒有改變模型與門檻。封存兩組預測後，才在上半板計算獨立的全程參考。')
refmirror={m:asdict(read(R/'reflection'/('eval_'+m)/'summary.csv')) for m in ('direct','normalized')}
table([['處理方式','H 次數','節省率','P95 D','最大 D','方位角差','步長差']]+[
   [titlem,v['H'],numeric(v,'save_pct',2)+'%',numeric(v,'p95_max_mm',3,1000),numeric(v,'worst_mm',3,1000),numeric(v,'angle_mae_deg',4)+'°',numeric(v,'step_mape_pct',4)+'%'] for m,titlem in [('direct','直接輸入'),('normalized','先轉換座標')] for v in [refmirror[m]['ALL']]],
 [3.05,1.7,2.04,1.85,1.85,2.4,2.65],nums=(1,2,3,4,5,6),hl=(2,),fs=10,lh=15,pad=46,caption=('t52','表 5-2　上半板 96 條路徑的座標轉換比較'))
note('註　兩欄 D 的單位為 µm。方位角與步長分別採平均絕對差和平均絕對相對差。兩組均與同一批上半板全程細算比較。')
figure('reflection','圖 5-2　鏡射前後每條路徑最大偏差的配對變化',14.2)
para('轉換後有 92 條偏差降低，4 條升高。直接輸入時，直裂縫子組的細算節省率僅 89.45%，使用對稱轉換後升至 91.54%。即使全批達標，個別幾何族群仍可能未達標。',line=20)
para('彈性方程與邊界條件具有鏡射對稱性，從下半板資料估計的回歸係數未受到同樣約束。當材料方向、邊界條件或載重無法一起鏡射時，這個轉換不一定成立。此補充結果未併入主測試。',line=20)

# ── ch5c ──
h2('5.3　一次部署真的省下多少時間','c53',True)
para('計算環境為 Linux、AMD EPYC 9V74、GCC 14.2、C++17 與 OpenBLAS 0.3.29。主程式以 OpenMP 同時處理四條路徑，單次矩陣運算只用一個 BLAS 執行緒。代理、對照與參考依序執行，包含每種網格的固定矩陣分解。')
def timeof(k):return read(R/k/('fit.csv' if k=='model' else 'timing.csv'))[0]
times=[timeof('blind/'+m) for m in models]+[timeof('truth/reference')]
def countrow(n,v):
    return [n]+[f'{int(v[l]):,}' for l in ['L','M','P','H']]+[f"{sum(int(v[l]) for l in 'LMPH'):,}",numeric(v,'wall_s',2),numeric(v,'cpu_s',1)]
table([['方法','L','M','P','H','總次數','經過秒','CPU 秒']]+[countrow(n,v) for n,v in zip(mn+['全程細算'],times)],
 [3.17,1.60,1.60,1.55,1.55,1.95,2.04,2.09],nums=(1,2,3,4,5,6,7),hl=(6,),fs=9.5,lh=15,pad=56,caption=('t53','表 5-3　384 條路徑的求解次數與同機實測時間'))
note('註　經過秒為開始到完成所經過的時間。CPU 秒為各執行緒處理器時間的累計。每個方法只計時一次，不能據此分辨小幅效能差異。')
h3('總求解次數增加，時間仍然下降')
para('全程細算每步解 P 和 H，一共 12,288 次。代理先解 12,288 次 L 和 M，再追加 618 次 P 和 H，總計 12,906 次。低解析度系統的未知量較少，矩陣組裝與消去所需運算也較少。這是求解次數增加，總時間卻能下降的原因。')
eq(r'S_H=1-\frac{309}{6144}=94.97\%,\qquad S_t=1-\frac{76.30}{661.62}=88.47\%','5-1')
para('相對於整批全程細算，已訓練的代理用時 76.30 秒，約快 8.67 倍。固定第 8 步的排程雖多用了 75 次 H，本次卻早約 5 秒結束。後期的裂縫含更多舊段，細算成本隨步數改變，工作分配也會影響多執行緒時間。')
para('若唯一需求是符合表 1-1，雙網格外推已符合且不需建立模型。若希望在這批案例中進一步把路徑差異降至約 5 µm，學習修正才顯示出明顯價值。是否值得再花時間做風險判斷與加密，取決於容許偏差。')

h2('5.4　把建立模型的成本算回來','c54',True)
para('固定模型可重複使用時，建模成本只支付一次。這裡把訓練與校準示範以及最終選模擬合計入建模，校準後的自由推進、事後誤差複算、對照實驗、網格與時間步檢查、鏡射試驗等另列為研究驗證。')
devtimes=[timeof(k) for k in ['train','cal','model']]
buildtime=sum(float(v['wall_s']) for v in devtimes)
rt=float(times[-1]['wall_s']);at=float(times[-2]['wall_s'])
def costs(name,n,t):
    return [name,f'{n:,}',f'{t:.2f}',f'{t/3600*.12:.5f}',f'{t/3600*.12*3.5:.4f}',f'{t/3600*8:.3f}']
table([['工作','H 次數','經過秒','用電（度）','電費（元）','租金（元）'],
 costs('全程細算一批',6144,rt),costs('只做一次建模',4992,buildtime),costs('使用代理一批',309,at),costs('建模加跑一批',5301,at+buildtime)],
 [3.56,2.00,2.05,2.66,2.64,2.67],nums=(1,2,3,4,5),hl=(3,),fs=10,lh=15,pad=47,caption=('t54','表 5-4　建模與單批部署的成本試算'))
note('註　假設整機平均 120 W、電價每度新臺幣 3.50 元，或相同速度的主機每小時 8 元。電費與租金是兩種情境，分開估算。未量測功率，未計設備、人工與最低計費時間。')
figure('efficiency','圖 5-3　一次建模後重複部署的累計時間估算',14.0)
para('建立 3,456 筆訓練示範用時 424.27 秒，1,536 筆校準示範用時 187.34 秒，擬合用時 2.04 秒。連同首批部署，共 689.95 秒，較直接細算多用 28.33 秒。若各批規模與難度相同，處理第二批後累計時間便較少。',line=20)
para('含建模的第一批共解 H 5,301 次，只省 13.72%。令 b 為批數，欲使累計 H 節省率達 90%，須有 4,992 + 309b ≤ 0.1 × 6,144b，故至少要 17 批。若改用第 5.8 節重複組每批的 393 次 H，同一式子要 23 批。此估計假設不重訓，未計額外驗證。',line=20)

# ── ch5d ──
h2('5.5　步進頻率改變後，代理能否跟上','c55',True)
para('針對第 5.1 節相同的 24 條路徑，再將 20,000 循環分成四次各 5,000 循環，合計 64 步。代理每次都依目前循環數估計步長與風險，沿用僅以 16 步資料訓練的模型和原門檻。此為主要計分後的補充試驗，另行記錄於 TIME_STUDY.md。')
def subm(n,method):
    if n==16:
        ids=set(r['id'] for r in read(R/'study/cases.csv'))
        v=[r for r in read(R/'eval'/method/'paths.csv') if r['id'] in ids]
        assert len(v)==24
        def val(k):return [float(r[k]) for r in v]
        H=sum(int(r['H']) for r in v)
        return dict(H=H,save_pct=100*(1-H/384),p95_max_mm=sorted(val('max_mm'))[22],
                    angle_mae_deg=st.mean(val('angle_mae_deg')),step_mape_pct=st.mean(val('step_mape_pct')),
                    p95_end_pct=sorted(val('end_pct'))[22],worst_mm=max(val('max_mm')))
    return asdict(read(R/'time_transfer'/str(n//16)/('eval_'+method)/'summary.csv'))['ALL']
stdarray=[16,32,64]
subagents={n:subm(n,'agent') for n in stdarray}
table([['步數','每步循環','H 次數','節省率','P95 D','P95 E','方位角差','步長差']]+[
 [str(n),f'{320000//n:,}',str(r['H']),numeric(r,'save_pct',2)+'%',numeric(r,'p95_max_mm',3,1000),numeric(r,'p95_end_pct',3)+'%',numeric(r,'angle_mae_deg',4)+'°',numeric(r,'step_mape_pct',4)+'%'] for n,r in subagents.items()],
 [1.3,2.04,1.66,1.93,1.89,1.89,2.31,2.46],nums=tuple(range(8)),fs=9.6,lh=15,pad=49,caption=('t55','表 5-5　各步數的代理對同解析度全程細算'))
note('註　D 單位為 µm。每列皆包含相同的 24 條路徑，全程分別需要 384、768、1,536 次 H。32 步參考沿用半步解。64 步的部署輸出在新增全程解之前已封存。')
h3('對同一步數的參考比較')
v64=subagents[64]
para('由 16 步改為 32 步，代理和同解析度參考的最大距離 P95 由 5.170 µm 升至 6.693 µm。再改為 64 步後為 '+numeric(v64,'p95_max_mm',3,1000)+' µm。對應的細算使用量從 19 次增為 30 次，再降為 28 次。比較節省率時須同步改變全程參考的分母。')
def gcol(n,m):
    return numeric(subm(n,m),'p95_max_mm',3,1000)
table([['步數','雙網格外推','僅學習修正','自適應代理']]+[
 [str(n),gcol(n,'extrapolate'),gcol(n,'learned'),gcol(n,'agent')]for n in stdarray],
 [2.55,4.26,4.37,4.37],nums=(0,1,2,3),fs=10.2,lh=15,pad=46,caption=('t56','表 5-6　三種方法在相同步數下的最大距離 P95（µm）'))
para('32 和 64 步時，完全不加密的學習修正分別得到 6.094 與 7.584 µm，均略低於代理加密後的 6.693 與 7.869 µm。當步的修正未必使整條路徑的最大距離變小。每組只有 8 塊獨立試片，尾端指標容易受到單一歷程影響。',before=6,line=20)
para('較短的循環區塊也會改變段長比、當前段數和風險模型輸入。由 16 步資料選出的門檻在新步數下不再對應原本的校準比例。因此細算使用率變低，不能單獨證明誤差辨識能力變好。',line=20)

h2('5.6　步長縮短是否已足以代表收斂','c56',True)
resDiff=asdict(read(R/'time_transfer/4/eval_previous/summary.csv'))['ALL']
monthly=asdict(read(R/'time_transfer/4/eval_previous/paths.csv'),'id')
prior=asdict(read(R/'study/eval_half/paths.csv'),'id')
nSharper=sum(float(monthly[k]['max_mm'])<float(prior[k]['max_mm']) for k in prior)
para('本節只比較全程細算。先將 16 與 32 步依每 20,000 循環對齊，再將 32 與 64 步依每 10,000 循環對齊。前者的最大同步距離 P95 為 0.164632 mm，後者為 '+numeric(resDiff,'p95_max_mm',6)+' mm。24 條中有 '+str(nSharper)+' 條在第二次細分後的最大差異變小。唯一例外是 S 組第 1 塊的交替剪力歷程，由 0.05228 增至 0.07162 mm。')
figure('time_profiles','圖 5-4　兩條歷程在相鄰步數下的全程細算位置差',15.25)
note('註　左圖取第一次細分時最大差異的歷程，右圖為附錄 C 的鋸齒例。兩圖縱軸範圍不同。每條線只在兩組共同的累積循環數處計算差距。')
para('S 組第 1 塊的固定剪力歷程以相同的首步方向起始。16 步參考最後新增弧長 13.732 mm，32 步則為 14.009 mm。兩者末端幾乎只在水平方向相差 0.277 mm。即使剪力沒有換號，每次更新裂縫長度後，下一次計算的驅動量仍會改變。',line=21)
para('Z 組第 4 塊的交替剪力歷程在第一個載重區塊結束後才換號。把區塊切成兩半後，前兩個半步的方位角分別為 −9.225° 和 −9.368°，第三個半步才轉為 27.770°。步數增加保留了原來的剪力反轉時點，新增的彎折來自區塊內的再次求解。',line=21)
para('相鄰兩次離散的差異只能反映敏感性。細分同時改變裂縫折線及其邊界元素大小，無法由三個步數確認已達漸近收斂，也無法據此推定真實裂縫的物理方向。',line=21)

# ── ch5e ──
h2('5.7　只有兩塊試片時的反例','c57',True)
para('以新種子 732905 測試程式的換批功能時，從 S、Z 各生成一塊試片，分別為無孔直裂縫，以及半徑 22 mm 的偏心孔雙折角裂縫。六條新路徑共 96 步，代理使用 24 次 H，只省 75%。最大同步偏差為 0.004699 mm，仍符合精度要求。')
small=read(R/'small/eval/agent/paths.csv')
table([['試片與剪力','H 次數','節省率','最大差（µm）','相對末端差']]+[
    [r['id'],r['H'],f"{100*(1-int(r['H'])/16):.2f}%",numeric(r,'max_mm',3,1000),numeric(r,'end_pct',4)+'%'] for r in small],
    [4.48,2.07,2.43,3.42,3.13],nums=(1,2,3,4),fs=10.3,lh=15,pad=49,caption=('t57','表 5-7　另抽兩塊試片的全部六條路徑'))
note('註　六條歷程個別使用 3 至 5 次細算，全數超過個別預算。這項試跑在主評分後進行，不與 384 條主測試合併。')
h3('如何計算小批次超支的比例')
para('在主試片庫中分別從 S、Z 各取一塊，保留每塊的三條歷程。共有 64 × 64 = 4,096 種組合。每組最多只能用 9 次 H 才能省足 90%，有 595 種組合需要至少 10 次，未達比例為 14.53%。細算最多的一組用到 33 次，只省 65.63%。')
para('若每族改取 k 塊，可用多項式係數計算各種預算的組合數。令 hᵢ 為一塊試片三條歷程的 H 總數。對每族 g，定義')
eq(r'P_g(z,u)=\prod_{i\in g}(1+zu^{h_i}),\qquad A_{g,k}(u)=[z^k]P_g(z,u)','5-2')
para('將 S、Z 兩組對應 k 的多項式相乘，取 u 的各次方係數，就能得到 H 總次數分布。把 10H > 96k 的係數相加，再除以所有組合數。程式採整數遞迴，並與逐對列舉的 4,096 種結果比對。',line=20)

h2('5.8　固定模型再抽同樣規模的試片','c58',True)
para('小批次結果促成另一次同規模重複試驗。先另存 REPLICATION.md，固定新種子 732906，另抽 S、Z 各 64 塊，沿用全部六種策略。核對頂點未與開發、主測試或小批次重複，確認模型檔完全相同，再封存各策略輸出並求全程參考。',line=20)
repeatMetrics=asdict(read(R/'repeat/eval/agent/summary.csv'))
rep,repZ=repeatMetrics['ALL'],repeatMetrics['ZA']
def repRow(label,v):
    return [label,v['H'],numeric(v,'save_pct',2)+'%',numeric(v,'p95_max_mm',3,1000),numeric(v,'p95_end_pct',3)+'%',numeric(v,'angle_mae_deg',4)+'°',numeric(v,'step_mape_pct',4)+'%']
table([['批次','H 次數','節省率','P95 D','P95 E','方位角差','步長差'],
 repRow('主測試',U['ALL']),repRow('等量重複',rep),repRow('主測試 Z-A',U['ZA']),repRow('重複組 Z-A',repZ)],
 [2.98,1.7,2,1.88,2,2.42,2.52],nums=(1,2,3,4,5,6),fs=9.6,lh=15,pad=45,hl=(2,),caption=('t58','表 5-8　兩個各 384 條路徑的批次與其 Z-A 子組'))
note('註　D 以 µm 表示。每個 Z-A 子組各有 64 條路徑。重複組是同一程式與資料生成規則下的內部重複試驗，並未改用其他材料模型。')
rep_pass=(rep['pass']==repZ['pass']=='1')
para('重複組最差路徑的同步距離為 '+numeric(rep,'worst_mm',6)+' mm，個別未省足 90% 的有 '+rep['over_10pct_paths']+' 條。'+('重複組和其 Z-A 子組也同時符合表 1-1 的原定條件。' if rep_pass else '重複組與其 Z-A 子組未能同時通過表 1-1 的全部條件。')+'以下再以式（5-2）比較兩個試片庫的組合。',line=20)
bp=read(R/'batch/batches.csv');br=read(R/'repeat/batch/batches.csv')
def smallpct(q):
    return '0' if float(q)==0 else '<0.00001%' if float(q)<.00001 else f"{float(q):.5f}%"
table([['兩族各取','試片','路徑','允許 H','主測試未達','重複組未達']]+[
 [a['k_per_family'],a['plates'],a['paths'],a['allow_H'],smallpct(a['miss_pct']),smallpct(b['miss_pct'])] for a,b in zip(bp,br) if int(a['k_per_family'])!=48],
 [2.4,1.7,1.7,2.0,3.82,3.91],nums=(0,1,2,3,4,5),fs=10.2,lh=14.5,pad=34,caption=('t59','表 5-9　各試片庫中，細算節省率低於 90% 的組合占比'))
para('每一列皆在固定的兩族中等機率、無放回地抽取試片。不同組合會重複使用相同試片，因此表中的比例只描述該試片庫。即使某一列沒有超支的組合，也不能保證其他材料、孔位或載重有相同表現。',before=5,line=19)


h2('5.9　兩批試片中，哪些效果可以重複觀察','c59',True)
para('針對第二批另做描述性分析。沿用第 3.6 節試片分層重抽的程序，計算路徑最大偏差、細算節省率及各策略間平均差的區間。兩批依各自的樣本分別估計，不將兩批中的同號試片視為一對。')
repModes={m:asdict(read(R/'repeat/eval'/m/'summary.csv'))['ALL'] for m in models}
table([['方法','H 次數','平均 D','P95 D','最差 D','步長差']]+[
[sn,v['H']]+[numeric(v,k,3,1000) for k in ['mean_max_mm','p95_max_mm','worst_mm']]+[numeric(v,'step_mape_pct',4)+'%'] for m,sn in zip(models,mn) for v in [repModes[m]]],
[4.1,1.58,2.14,2.16,2.22,2.55],nums=(1,2,3,4,5),hl=(6,),caption=('t510','表 5-10　等量重複組六種方法的路徑差與細算量'),fs=10.2,pad=46,lh=15)
note('註　D 的單位為 µm。原主測試的數值見表 4-5。每批的隨機排程都使用該批代理的 H 總數，兩批的總數不同。')
def groupboot(folder):
    return asdict([u for u in read(folder/'analysis/bootstrap.csv') if u['group']=='ALL'],'metric')
bootA,bootB=groupboot(R),groupboot(R/'repeat')
def bi(v,s=1000,d=3):
    return numeric(v,'q025',d,s)+' 至 '+numeric(v,'q975',d,s)
para('等量重複組的節省率 95% 重抽區間為 '+bi(bootB['save_pct'],1,2)+'%，最大同步距離 P95 的區間為 '+bi(bootB['p95_max_mm'])+' µm。這些區間只衡量試片重抽後的變動，未重新訓練模型或變更隨機排程種子。',line=20)
h3('以同一條路徑的兩個最大偏差相減')
def bootrow(label,key):
    a,b=(x['mean_max_agent_minus_'+key+'_mm'] for x in (bootA,bootB))
    return [label,numeric(a,'estimate',4,1000),bi(a,d=4),numeric(b,'estimate',4,1000),bi(b,d=4)]
table([['對照','主組差','主組 95% 區間','重複組差','重複組 95% 區間']]+[bootrow(label,key) for label,key in [('僅學習修正','learned'),('固定第 8 步','periodic'),('等次數隨機','matched')]],
[3.06,1.93,4.13,2.24,4.16],nums=(1,2,3,4),fs=9.6,pad=51,lh=15,caption=('t511','表 5-11　代理減去各對照的平均 D 差及重抽區間（µm）'))
note('註　同一批內依試片、剪力歷程配對。負值表示代理的平均最大差較小。各區間均未對多重比較調整。')
def diff_sentence(k):
    r=bootB['mean_max_agent_minus_'+k+'_mm']
    if float(r['q025'])<=0<=float(r['q975']):return '區間包含零'
    return '區間全為負值' if float(r['q975'])<0 else '區間全為正值'
para('重複組對僅學習修正的差值'+diff_sentence('learned')+'，對等次數隨機排程的差值'+diff_sentence('matched')+'。判定選時的效益時，必須固定修正模型與細算總量。單看代理相對於 M 網格的改善，會把網格外推和學習修正的效果一起算進去。',line=20)

# ── ch6 ──
hd('第六章　結論與建議','ch6',new=True)
h2('6.1　研究問題的答案','c61')
para('在本文的試片、載重與 16 步設定下，C++ 代理可以逐步決定裂縫往哪裡走、走多遠，以及當步是否需要加密。對全部 384 條未見路徑，代理把最細網格求解由 6,144 次降至 309 次，少用 94.97%。384 條全部完成，方位、步長與路徑差都符合事前的驗收條件。','整批結果')
para('在最接近研究動機的 64 條雙折角、偏心孔、交替剪力路徑中，代理使用 29 次細算，少用 97.17%。逐條最大尖端偏差的 P95 為 0.005055 mm，最差為 0.006936 mm。64 條的有效轉角反向次數均與全程參考一致。剪力歷程由外部給定，每段的方向與長度仍由當下幾何與力學解決定。','鋸齒裂縫')
para('相同的低成本雙網格外推若不作修正，最大同步距離的 P95 為 30.60 µm。加入學習修正後降至 5.17 µm，再以風險選時加密則為 4.99 µm。學習修正帶來大部分改善。若僅要求通過原本的 0.10 mm 容許尺度，雙網格外推本身已是成本較低的可行選擇。','學習的價值')
para('風險較高的步驟確實有較大的平均局部偏差，但個別位置的誤差可能在後續累積，也可能抵銷。與等次數隨機加密相比，現有資料未能確認代理能穩定降低逐條最大偏差。70 條路徑個別使用的細算比例超過 10%，沒有單條預算保證。','選時的限制')
para('同一模型在另抽的 384 條路徑中用了 '+rep['H']+' 次最細網格，節省 '+numeric(rep,'save_pct',2)+'%，最大同步距離的 P95 為 '+numeric(rep,'p95_max_mm',6)+' mm。另一次只取兩塊試片、共六條路徑的測試卻只省 75%。決定預算時必須說明批量和試片分布。','換批結果')
h3('最需要分清楚的兩種精度')
para('在相同的 24 條試片歷程中，代理對主參考的偏差 P95 為 0.00517 mm。主參考本身改用更細網格後相差 0.00656 mm，改用半步推進後相差 0.16463 mm。再由 32 步細分至 64 步，兩次全程解的差異 P95 仍為 '+numeric(resDiff,'p95_max_mm',5)+' mm。若研究目的涉及真實裂縫的位置或成長速率，應優先檢查步進方式、材料成長律與試驗資料，再討論代理的微小偏差。')

h2('6.2　適用界線與後續研究','c62',True)
para('本研究只追蹤二維均質平板的一個內部裂縫右尖端。有限厚度、方向性材料、塑性區、殘餘應力、裂縫閉合、分岔、穿孔與過載遲滯都可能改變路徑。即使每一個離散點的法向開口為正，也不能由此推論整個載重循環始終張開。')
para('每一步使用固定循環數，擴展長度由當步的驅動量決定。代理能選擇空間網格層級，尚未決定下一步應跨越幾個循環。因此若要讓代理控制步進誤差，還需要獨立的時間誤差估計與動作。')
h3('方向一　同時控制更新時機與網格')
para('在載重換向處保持區塊邊界不變。對同一段循環，先以低成本網格分別作一次整步和兩次半步試走，用兩個終點的差作為步進風險，再與空間網格風險並列。前者大時縮短循環區間，後者大時才追加細網格。驗證時固定總循環數，另列每條路徑全部求解次數與實際時間，以免單靠增加步數改變節省率。')
h3('方向二　用實體試片連結開孔減重問題')
para('對等厚同材質的矩形板，單孔移除的質量比例為 πr²／(WH)。本試片若要移除 20% 質量，半徑約須 71.36 mm。本文最大半徑為 30 mm，只移除約 3.53%，兩者的孔邊間距及裂縫配置會有顯著差異。')
para('應先以無孔試片建立材料的疲勞成長曲線與破壞韌性，再安排數個孔徑與孔位，固定初始裂縫、邊界條件及載重比，量測裂縫座標、循環數和臨界載重。以同一破壞判準比較承載力保留率與減重率，才能檢驗減重 20% 時是否仍能保留 95% 承載力。')
para('若後續仍以代理選擇試片，可先用低成本計算排除幾何相交的候選，再對可能接近設計界線的試片細算並做實驗。評分應以漏判不安全試片的比例與量測差異為主。現有資料不足以選定安全孔徑。')

# ── bib ──
sources=json.loads(Path(__file__).with_name('references.json').read_text(encoding='utf-8'))
dois=('10.1007/978-94-015-8648-1 10.1002/nme.1620100206 10.1016/j.engfracmech.2012.09.032 10.1016/j.enganabound.2015.12.002 10.1115/1.3656897 10.1115/1.3656900 10.1007/BF00012619 10.1137/16M1082469 10.1016/j.jcp.2023.112381 10.1016/j.cma.2025.118601 10.1080/00401706.1970.10488634 10.1007/s10994-006-6226-1 10.1115/1.3153665 10.1002/nme.2579 10.21105/joss.02369').split()
authors=['D. A. Hills, P. A. Kelly, D. N. Dai, and A. M. Korsunsky','S. L. Crouch','C. Di Pisa and M. H. Aliabadi','E. Santana and A. Portela','F. Erdogan and G. C. Sih','P. Paris and F. Erdogan','B. Cotterell and J. R. Rice','B. Peherstorfer, K. Willcox, and M. Gunzburger','C. Foucart, A. Charous, and P. F. J. Lermusiaux','T. Hao and Z. Hossain','A. E. Hoerl and R. W. Kennard','P. Geurts, D. Ernst, and L. Wehenkel','J. F. Yau, S. S. Wang, and H. T. Corten','C. Geuzaine and J.-F. Remacle','T. Gustafsson and G. McBain']
hd('參考文獻','bib',new=True)
for no,(doi,aut) in enumerate(zip(dois,authors),1):
    if no==9:hd('參考文獻（續）',None,new=True,record=False)
    z=sources[doi]
    assert doi.lower()==z['DOI'].lower()
    dt=z.get('published-print',z.get('issued'))['date-parts'][0][0]
    p=doc.add_paragraph(style='Bibliography');space(p,0,9,16.6)
    p.paragraph_format.keep_together=True
    p.paragraph_format.left_indent=Cm(.91);p.paragraph_format.first_line_indent=Cm(-.91)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(.91),TA.LEFT)
    run(p,f'[{no}]\t',11,True,nav)
    run(p,aut+', ',11.5)
    nm=z['title'][0].replace('‐','-')
    if no ==1:
        run(p,nm,11.5).italic=True
        run(p,'. Dordrecht, Netherlands, Springer, 1996.',11.5)
    else:
        run(p,'“'+nm+ ',” ',11.5)
        run(p,z['container-title'][0],11.5).italic=True
        vol='vol. '+z['volume']
        if z.get('issue'):vol+=', no. '+z['issue']
        pp=z['page']
        pp='pp. '+pp.replace('-','–') if '-' in pp else 'Art. '+pp
        run(p,f', {vol}, {pp}, {dt}.',11.5)
    p.add_run().add_break()
    link(p,'https://doi.org/'+doi,'https://doi.org/'+doi,10.5)

# ── appA ──
hd('附錄 A　尖端校正與獨立核對','appA',new=True)
h2('A.1　無限板直裂縫的離散校正')
para('令 M 為小段總數，弧長節點從 0 遞增到 L。第 i 段的端點為 sᵢ₋₁、sᵢ，中心為 ξᵢ₋₁，對應常數跳量為 Uᵢ，i 由 1 起算。考慮單位均勻牽引，兩個分量在直裂縫上各自滿足同一個純量問題。')
para('由式（2-10）在直線上的端點差，把相鄰元素對節點的貢獻合併。令第一段之前與末段之後的虛擬跳量為零，裂縫線上牽引力的有理延拓可寫成')
eq(r'T(z)=1+\sum_{j=0}^{M}\frac{U_j-U_{j+1}}{z-s_j},\qquad T(\xi_i)=0\quad(0\le i<M).','A-1')
para('通分後分子為 M + 1 次首一多項式，已知 M 個零點為所有配點。留數總和因前後項相消而為零，所以展開式中沒有 1／z 項，分子的根總和必等於所有節點的總和。中點和比節點和少 L／2，因此剩餘的一根為 L／2。')
eq(r'T(z)=\frac{(z-L/2)\prod_{i=0}^{M-1}(z-\xi_i)}{\prod_{j=0}^{M}(z-s_j)}','A-2')
para('將式（A-2）乘以 z − L，再取 z 趨近 L 的極限。所得留數即最後小段的跳量，也就是式（2-13）的校正尺度。')
eq(r'R=U_M=\frac L2\prod_{i=0}^{M-1}\frac{L-\xi_i}{L-s_i}','A-3')
para('例如只有一個小段時，中點自作用為 −4／L，令總牽引為零得到 U₁ = L／4。式（A-3）也給出 L／4。此例可同時檢查符號與倍數。')
h3('校正的適用範圍')
para('推導只保證同一分割下均勻牽引直裂縫的尺度。對有折角或受孔洞擾動的裂縫，以末段跳量比估計尖端係數仍含離散誤差。直裂縫校正通過，無法取代折線算例的獨立檢查。')

h2('A.2　二次有限元素與交互作用積分','appA2',True)
para('有限元素核對採用 Gmsh [14] 與 scikit-fem [15] 另行建立網格。先沿裂縫嵌入線段，再把兩尖端以外的裂縫內部節點複製到另一面。兩側元素分別使用各自的節點，轉角也保留兩個自由表面。兩端尖點各保留一個共用節點。')
para('位移用二次三角形元素內插，平面應力取 E = 1、ν = 0.30。外框四邊均施加背景應力張量乘外法向的牽引。左下角約束兩個位移分量，右下角只約束垂直分量，以消除剛體運動。所有網格尺寸再乘上 0.65 複算一次。')
h3('當地座標與輔助解')
para('將應力和位移梯度轉到末段切向 1、法向 2 的局部座標。令星號為同一材料、同一尖端位置的單位 I 型或 II 型近場。依交互作用積分 [13]，以重複下標求和，可分別取出兩個帶正負號的分量。')
eq(r'I^*=\int_\Omega\left(\sigma_{ij}u^*_{i,1}+\sigma^*_{ij}u_{i,1}-\sigma_{ik}\varepsilon^*_{ik}\delta_{1j}\right)q_{,j}\,\mathrm d A','A-4')
eq(r'F^*=\frac{I^*}{2\sqrt{\pi L/2}}','A-5')
para('式（A-5）已帶入單位拉應力與 E = 1。採兩個積分環，外半徑為半弧長、末段長、至板邊距離與至孔緣距離中最小值的 0.85 或 0.58 倍。無孔時省去孔緣限制。內半徑為外半徑的 0.35 倍。')
eq(r't=\min\left(1,\max\left(0,\frac{r-R_1}{R_2-R_1}\right)\right),\qquad q=1-3t^2+2t^3','A-6')
para('案例資料見 data/kinks.csv。兩個網格尺寸、兩個積分環的原始分量均列在 report/fem.csv。核對時不用邊界元素的尖端跳量、網格或校正值，兩種方法只共用幾何、外力、平面假設與正規化方式。')

h3('有限元素解本身的敏感性')
para('六例中，較細網格各含 87,696 至 152,308 個自由度。固定 0.85 倍積分環，縮小網格後兩個分量的最大改變量為 0.000291。固定較細網格、將積分環由 0.85 倍改為 0.58 倍，最大改變量為 0.000065。兩種離散方法都仍有數值誤差。')

# ── appA3 ──
h2('A.3　外框與孔緣的牽引力矩陣','appA3',True)
para('為說明式（2-11）的固定矩陣如何組裝，令 r 為場點減去來源點、ρ 為距離、f 為點力。以平面應力的等效參數代入二維 Kelvin 基本解，得下式。')
eq(r'\bar{\nu}=\frac{\nu}{1+\nu},\qquad k=1-2\bar{\nu},\qquad c=-\frac{1}{4\pi(1-\bar{\nu})}','A-7')
eq(r'\sigma_{ij}=c\left[k\frac{r_i f_j+r_j f_i-\delta_{ij}r_l f_l}{\rho^2}+2\frac{r_i r_j r_l f_l}{\rho^4}\right]','A-8')
para('式（A-8）採重複指標求和。由來源元素沿線積分後乘以觀測點法向，可得裂縫配點上的牽引。若觀測點也在外框或孔緣，對觀測元素再取線平均。同一光滑直線元素的內側極限以 ½I 計入自作用。不同元素則使用對數與角度函數的解析積分，實作見 src/bem.hpp 的兩個 single 函式。')
para('以 b 表示外框及孔緣元素總數，ℓᵢ 為元素長度，(xᵢ, yᵢ) 為中點。為處理純牽引問題，對輔助力密度加上兩個合力與一個力矩條件，在矩陣增廣對應的三個未知量。')
eq(r'\sum_{i=1}^b \ell_i\mathbf f_i=\mathbf 0,\qquad\sum_{i=1}^b \ell_i(x_i f_{iy}-y_i f_{ix})=0','A-9')
h3('試算最後一步的系統規模')
para('以 Z 組有孔試片為例，第 16 步求解前已有 15 個新段與 3 個舊段。外框加孔共 8N 個元素，裂縫共 (6 + 2 + 15)m = 23m 個小段。固定矩陣的階數為 16N + 3，消去後的裂縫方程階數為 46m。')
table([['網格','L','M','P','H','D'],
['固定矩陣階數','259','515','771','1,539','3,075'],
['裂縫方程階數','138','276','460','920','1,840']],
[4.5,2.2,2.2,2.2,2.2,2.2],nums=(1,2,3,4,5),fs=10,lh=15,pad=46,caption=('tA1','表 A-1　有孔雙折角試片最後一步的矩陣大小'))
note('註　代理與全程參考的 max_aux 最大值分別為 1.86 × 10⁻⁵ 與 3.20 × 10⁻⁶。此欄為三個增廣係數的絕對最大值，僅供檢查組裝，並非尖端誤差界限。')

# ── appBC ──
hd('附錄 B　代理的輸入與特徵展開','appB',new=True)
para('程式將座標除以 100 mm 後計算。以下 n 為當前折線段數，ℓᵢ 為由左到右的各段長度，L 為長度總和。ψ 為末段方位角，χ 為首尾連線方位角。δ 為有號最短角差，角度均以度數表示。定義 a、b、c 為由新到舊最近三個轉角各除以 35°，缺少時補零。')
para('令 (p, q) = 2Fᴹ − Fᴸ，(u, v) = Fᴹ − Fᴸ，h 為孔心指向尖端的向量，g 為孔半徑除以 ‖h‖ 後的平方，無孔時 g = 0。xₜ 為當前尖端的橫座標。')
table([['編號','送入模型的無因次數值'],
['1–5','(p − 0.85)／0.17、q／0.24、u／0.009、v／0.009、‖(u, v)‖／0.012'],
['6–9','ψ／25、η／0.12、a、|a|'],
['10–13','b、|b|、c、δ(ψ, χ)／24'],
['14–16','ln(ℓₙ／0.006)、ln(ℓₙ／ℓₙ₋₁)、ln(ℓₙ₋₁／ℓₙ₋₂)'],
['17–20','n 等於 1、2、3 的三個指示值，以及 1／√n'],
['21–23','(ℓ₁ − 0.2)／0.02、(L − ℓ₁)／0.12、g／0.12'],
['24–28','g hₓ／0.024、hᵧ／0.80、首段方位角／8、xₜ／0.18、|q|／0.24']],
[2.45,13.08],caption=('tB1','表 B-1　尖端係數迴歸的 28 項基礎特徵'),fs=10.5,lh=16,pad=60)
note('註　編號 14、15、16 分別自 n ≥ 2、3、4 時使用，否則設為零。此處上標代表網格層級。h 的分量同樣以 100 mm 正規化。')
h3('回歸模型')
para('截距、一階項和含平方的二階項共 1 + 28 + 406 項。另以編號 1、2、3、4、5、8、9、10、14、15、20、23 建立允許重複的三次乘積，共 364 項。兩個分量各擬合 799 個係數。')
h3('風險模型')
para('新增八項依序為提案長度、提案絕對轉角、兩個係數的絕對修正量、提案和外推的向量差模長、兩者的絕對步長差、絕對方位角差，以及提案長度乘第 5 項。這裡的長度使用 mm，完整順序見 src/policy.hpp。')

hd('附錄 C　鋸齒路徑的逐步紀錄','appC',new=True)
h2('C.1　對齊 16 個載重區塊','appC1')
para('試片 Z-732903-0004A 的每一步均為 20,000 個循環。方位為新段相對全域正 x 軸的角度，正值表示逆時針。距離欄是在相同步末比較兩條獨立路徑所得。',line=21)
assert len(demo)==len(demoref)==len(demod)==16
rows=[['步','代理方位','參考方位','代理步長','參考步長','風險','H','距離']]
for a,b,c in zip(demo,demoref,demod):
    assert a['step']==b['step']==c['step']
    rows.append([a['step'],numeric(a,'angle_deg',3),numeric(b,'angle_deg',3),numeric(a,'step_mm',5),numeric(b,'step_mm',5),numeric(a,'score_mm',3,1000),a['H'],numeric(c,'separation_mm',3,1000)])
table(rows,[.96,2.28,2.28,2.34,2.34,1.76,.93,1.87],nums=(0,1,2,3,4,5,6,7),fs=9.8,pad=36,lh=15,hl=tuple(i for i,r in enumerate(demo,1) if r['H']=='1'),caption=('tC1','表 C-1　圖 4-3 的代理與全程細算逐步比較'))
note('註　方位的單位為度，步長為 mm，風險和距離為 µm。深色字列表示 H = 1。表中數字經過四捨五入，判斷使用未捨入數值。')
para('第 4 與第 6 步均因風險超過 0.3373 µm 而加密。儘管兩次都採用當下的高解析度解，尖端仍與參考位置有差距。此例在 16 步中用了兩次細算，節省 87.5%，低於全批的節省率。')
para('離線檢視器 BEM_Path.html 預設載入此例。另可切換至等量重複試驗和六條小批次路徑，下載任一歷程的逐步比較。主試驗的事後複算只用於檢視。')


h2('C.2　逐項重算第 4 步的擴展方向與長度','appC2',True)
para('第 4 步開始前，代理的右尖端位於 (−3.027852, −78.782276) mm，上一段方位為 −11.01945°。把初始折線和前三段的長度相加，得到 L = 24.142314 mm。當步的拉應力範圍為 82.3908 MPa，剪拉比為 −0.14089。')
r4=demo[3]
def demo_action(label,coeff):
    i,j=[sum(s*float(r4[k+t]) for k,s in coeff.items()) for t in ('I','II')]
    t=2*math.atan2(-2*j,i+math.hypot(i,math.sqrt(8)*j))
    k=math.sqrt(math.pi*24.142314081307624/2000)*float(r4['dsigma_MPa'])*math.cos(t/2)**2*(i*math.cos(t/2)-3*j*math.sin(t/2))
    return [label,f'{i:.6f}',f'{j:.6f}',f"{math.degrees(t)+float(r4['previous_deg']):.5f}",f'{2e-4*k**3:.6f}']
arows=[demo_action(tag,co) for tag,co in [('L',{'L_':1}),('M',{'M_':1}),('2M − L',{'M_':2,'L_':-1}),('學習提案',{'pred_':1}),('P',{'P_':1}),('H',{'H_':1}),('2H − P',{'H_':2,'P_':-1})]]
assert abs(float(arows[-1][-1])-float(r4['step_mm']))<.00000051
table([['當步解','FⅠ','FⅡ','全域方位（°）','步長（mm）']]+arows,[3.0,2.85,2.85,3.49,3.35],nums=(1,2,3,4),fs=10,lh=14.6,pad=39,hl=(4,7),caption=('tC2','表 C-2　同一起點採用不同尖端係數時的試算結果'))
note('註　方位和步長欄由各列的兩分量分別代入相同轉向及成長律所得。第 4 步實際採用末列。七列都在代理當步的相同幾何上計算。')
h3('從風險分數決定網格')
para('學習提案的風險為 0.579126 µm，超出門檻 0.337295 µm，因此追加 P 與 H。用式（2-14）分別外推兩個分量，再乘以應力強度的換算係數 16.04457 MPa√m，得 ΔKⅠ = 12.32803、ΔKⅡ = −4.96984 MPa√m。',line=20)
h3('從局部轉角換成下一個頂點')
para('由式（2-6）求得相對轉角 35.52852°。加上上一段方位後，新段方位為 24.50907°。此方向的驅動量為 14.772841 MPa√m。',line=20)
eq(r'\Delta a_4=10^3\times20\,000\times10^{-11}\times14.772841^3\simeq0.644796\ \mathrm{mm}','C-1')
para('將步長投影至兩軸，增量約為 (0.586697, 0.267485) mm。加回起點，右尖端到達 (−2.441155, −78.514791) mm。若採用原學習提案，當步增量會相差 0.6545 µm。表 C-1 的 0.390 µm 則包含兩條路徑在本步開始時就有的差異。',line=20)

# ── appD ──
hd('附錄 D　重現程序與資料來源','appD',new=True)
h2('D.1　從原始程式重算')
para('解壓縮後進入 BEM_Path 目錄。建議使用 Linux 或 Windows 的 WSL。安裝支援 C++17 和 OpenMP 的 GCC、GNU Make、LP64 版 BLAS 與 LAPACK、Bash、Python 3.9 以上。一般重算不需顯示卡、網路服務或付費模型。')
code('sha256sum -c MANIFEST.sha256\nbash run.sh quick\nbash run.sh demo')
para('第一行檢查交付檔案的摘要。第二行用保存的資料重新評分，並用 Python 核對應力強度、角度、步長、位置與網格次數。第三行實際求解附錄 C 的代理及全程參考，結果寫入新的 runs 子目錄。')
code('bash run.sh fresh 732905 1\nbash run.sh full')
para('第一行套用已訓練的模型，另抽 S、Z 各一塊新試片，合計六條路徑。第二行則重建開發集、擬合、代理和五個對照流程、全程參考、事後檢查及網格敏感性。用 bash run.sh audit-report 可核對全部封存結果。重做鏡射、細分循環與另批試片的指令均列於 README.md 及其連結。')
h3('如何追查一筆決策')
table([['檔案或目錄','可核對的資料'],
['data/test.csv','初始折線、孔洞與逐步載重'],
['report/model/policy.txt','模型係數、回歸樹與決策門檻'],
['report/blind/agent/steps.csv','當步提案、風險、求解次數與採用位置'],
['report/truth/reference/steps.csv','全程細算獨立推進的位置與尖端係數'],
['report/eval/agent/','逐步、逐條及各群體的比較表'],
['report/audit/steps.csv','在代理狀態上另行重算的向量差']],
[6.67,8.86],fs=10.3,lh=15.5,pad=49,caption=('tD1','表 D-1　核對附錄 C 與主要結論的檔案位置'))
note('註　以 id、step 連接逐步檔案。H = 1 代表當步新增一次最細層求解。未算的各層係數留空。動態程式庫與硬體差異可能改變末位數及執行時間。')

h2('D.2　試驗紀錄與研究透明度','appD2',True)
para('訓練、校準、測試與補充試片皆由程式生成。研究構想源於早期利用 Fortran 90 探討應力強度因子和鋸齒裂縫轉向的專題經驗。本研究採用重新設計的 C++ 模型，未將舊程式或先前研究中的數字當成本次測試的參考答案。')
h3('試驗順序')
table([['本機版本','當時保存的內容'],
['95bc240','主試驗事前條件、靜態檢查與求解器'],
['8a96597','模型與門檻，測試資料產生前確定'],
['4440f4b','六個部署流程的逐步輸出及其檔案摘要'],
['d9fa2ab','全程參考、主試驗評分與試片重抽分析'],
['ca74b36','另訂上半板鏡射檢查'],
['01e0a7a','封存上半板直接推進與轉換座標後的提案'],
['44c8427','另訂變更每步循環數的確認程序'],
['0e7ffc0','新增 64 步全程參考前封存補充試驗提案'],
['f8ff03a','保留小批次反例，先固定等量重複的種子與條件'],
['5808680','另批 384 條路徑的六種部署輸出與檔案摘要']],
[3.6,11.94],fs=10.5,lh=15.5,pad=52,caption=('tD2','表 D-2　主要試驗與補充試驗的本機版本紀錄'))
note('註　版本編號用於追溯本機工作底稿。壓縮包提供程式、輸出及檔案摘要，未含版本庫歷史。上述紀錄不等同獨立機構的時間驗證。')
h3('人工智慧工具的使用')
para('研究問題源自早期專題的破壞力學分析。OpenAI Codex 協助設計數值試驗、撰寫程式、執行計算、整理統計圖表及草擬報告。部署時的代理由 C++ 回歸模型與力學規則組成，不會呼叫對話模型。採用本報告者應自行重現核心結果、確認文獻與假設，並遵循所屬校系的學術誠信及工具揭露規定。')
para('本研究沒有真人或動物資料，也沒有材料試驗或現場載重紀錄。文中採用的數值容許值、電費及硬體租金均屬試驗設定。任何實際安全設計仍須取得材料資料及實驗證據。')

# Bookmarked table of contents and lists of illustrations.
def addto(h,t,k,lv=2,sz=11.4,lh=18.3):
    p=toc_entry(t,k,lv=lv,sz=sz,lh=lh)
    h._p.addprevious(p._p)
for t,k in [('中文摘要','abs'),('英文摘要','absEN'),('圖目錄','figList'),('表目錄','tabList'),('符號與縮寫','symbols')]:
    addto(f1,t,k,lv=2,lh=16.5)
h=f1
for lv,t,k in toc:
    if k=='ch4':h=f2
    if lv>1 and k.startswith('app'):continue
    addto(h,t,k,lv=1 if lv==1 else 3,sz=11.8 if lv==1 else 11.1,lh=17.1)
for m,data in [(fi,figs),(ti,tables)]:
    for t,k in data:addto(m,t,k,sz=11.3,lh=18.6 if m is ti else 22.6)
save(DEST/'BEM_Path.docx')
