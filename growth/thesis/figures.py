"""Rebuild the quantitative figures, with a Traditional Chinese font.
python3 thesis/figures.py figure_dir [report_dir] [test.csv] [--setup]
"""
from pathlib import Path
import csv,math,sys,tempfile
import numpy as np
import matplotlib as mpl
mpl.use('Agg')
from matplotlib import pyplot as plt
from matplotlib import font_manager as fm
import matplotlib.patches as patch
from matplotlib.ticker import MaxNLocator,FuncFormatter
home=Path(__file__).resolve().parents[1]
args=[a for a in sys.argv[1:] if a!='--setup']
out=Path(args[0]) if args else Path('runs/figures')
out.mkdir(parents=True,exist_ok=True)
root=Path(args[1]) if len(args)>1 else home/'report'
cases=Path(args[2]) if len(args)>2 else home/'data/test.csv'
# On Linux matplotlib may only pick the first member of a TTC.
cache=tempfile.TemporaryDirectory()
for wt in ['Regular','Bold']:
    base=Path(f'/usr/share/fonts/opentype/noto/NotoSansCJK-{wt}.ttc')
    if base.exists():
        from fontTools.ttLib import TTFont
        font=TTFont(base,fontNumber=3)
        dst=Path(cache.name)/(wt+'.otf')
        font.save(dst);fm.fontManager.addfont(dst)
mpl.rcParams.update({'font.family':['Noto Sans CJK TC','DejaVu Sans'],'font.size':10,
    'axes.unicode_minus':False,'axes.spines.top':False,'axes.spines.right':False,
    'axes.spines.left':False,'axes.edgecolor':'#ABC1C8','axes.linewidth':.65,
    'xtick.color':'#3A5463','ytick.color':'#3A5463','text.color':'#18384A',
    'axes.labelcolor':'#294956','xtick.labelsize':9,'ytick.labelsize':9,
    'axes.titlesize':10.5,'axes.titleweight':'bold','legend.fontsize':9.1,
    'legend.frameon':False,'legend.borderpad':.15,'axes.axisbelow':True})
nav='#18394F';teal='#00756F';rust='#B24525';slate='#596E83';muted='#ACC1C6';grid='#D9E3E6';plum='#695289'
def read(path):
    with open(path,encoding='utf-8') as f:return list(csv.DictReader(f))
def save(fig,n):
    fig.savefig(out/(n+'.png'),dpi=310,facecolor='white');plt.close(fig)
def axes(ax,which='y'):
    ax.grid(axis=which,color=grid,linewidth=.65);ax.tick_params(axis='y',length=0,pad=4);ax.tick_params(axis='x',length=3)
def tag(ax,t):ax.set_title(t,loc='left',pad=8)
def arrow(ax,a,b,c='k',lw=1.15,ms=9):
    ax.add_patch(patch.FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=ms,color=c,linewidth=lw,shrinkA=0,shrinkB=0))
spec={q['id']:q for q in read(cases)}
demo=next((key for key in spec if key[0]=='Z' and key.endswith('-0004A')),next(k for k in spec if k[0]=='Z' and k[-1]=='A'))
def setup():
    # Plate positions and loads are those of the demonstration specimen.
    q=spec[demo]
    v=np.array([list(map(float,a.split(':'))) for a in q['vertices_mm'].split('|')])
    fig=plt.figure(figsize=(6.12,3.38))
    a=fig.add_axes([.012,.045,.39,.93]);a.set_aspect('equal');a.axis('off');a.set_xlim(-190,176);a.set_ylim(-260,263)
    a.add_patch(patch.Rectangle((-100,-200),200,400,facecolor='#eaf1f4',edgecolor=nav,lw=1.2))
    a.add_patch(patch.Circle((float(q['hx_mm']),float(q['hy_mm'])),float(q['r_mm']),fc='white',ec=nav,lw=.9))
    for xx in np.linspace(-85,85,5):
        for s in [-1,1]:arrow(a,(xx,200*s),(xx,235*s),nav,1,6.2)
    for s in [-1,1]:
        for yy in [-140,-45,45,140]:arrow(a,(101*s,yy),(101*s,yy+31*s),rust,1.1,6)
        arrow(a,(-35*s,206*s),(35*s,206*s),rust,1.05,6)
    a.plot(*v.T,c=teal,lw=2.4);a.add_patch(patch.Circle(v[-1],17,fc='none',ec=rust,lw=.9))
    a.text(0,249,r'$\Delta\sigma$',ha='center',va='center',fontsize=10,color=nav)
    a.text(-144,0,'400 mm',ha='center',rotation=90,va='center',fontsize=9)
    a.text(0,-256,'200 mm',ha='center',fontsize=9)
    a.text(126,70,r'$\Delta\tau$',ha='center',fontsize=10,color=rust)
    b=fig.add_axes([.415,.29,.555,.62]);b.axis('off');b.set_xlim(-1.8,4.8);b.set_ylim(-1.25,2.45)
    b.text(-1.77,2.22,'右尖端的局部座標',weight='bold',fontsize=11)
    b.text(-1.77,1.82,'示意圖，角度與長度未按比例',color=slate,fontsize=8.4)
    o=np.array([1.,0.]);t=np.array([1.,-.27]);n=np.array([.27,1.])
    pts=np.array([[-1.73,.05],[-.95,-.27],[-.3,.351],o]);b.plot(*pts.T,color=nav,lw=2.1)
    top=o+np.array([2.42,1.15]);arrow(b,o,top,teal,2.15,9)
    arrow(b,o,o+2.65*t,slate,1.05);arrow(b,o,o+1.50*n,slate,1.05)
    b.text(3.65,-.91,'t',color=slate);b.text(1.55,1.39,'n',color=slate)
    b.add_patch(patch.Arc(o,1.65,1.65,theta1=-15,theta2=26,ec=rust,lw=1.2))
    b.text(1.95,.045,r'$\theta_j$',color=rust,fontsize=10)
    b.text(2.75,1.38,'新增段 '+r'$\Delta a_j$',color=teal,fontsize=9.5)
    b.scatter(*o,s=18,color=rust,zorder=5);b.text(.55,-.54,r'$p_j$',fontsize=10)
    b.text(-1.69,-.82,'既有折線',fontsize=9.2)
    fig.text(.418,.195,'邊界牽引由拉伸與剪力疊加',weight='bold',fontsize=10.1)
    fig.text(.418,.105,'孔緣與裂縫面不受外力。',fontsize=9.2)
    fig.text(.418,.032,'左端位置固定，右端逐步延伸。',fontsize=9.2)
    save(fig,'plate')
    fig,axs=plt.subplots(3,1,figsize=(6.08,3.24),sharex=True)
    fig.subplots_adjust(left=.248,right=.98,top=.94,bottom=.145,hspace=.31)
    for ax,h,name,colour in zip(axs,'FAR',['固定剪力 F','交替剪力 A','不規則剪力 R'],[slate,teal,rust]):
        q=spec[demo[:-1]+h]
        z=[float(q['tau_ratio_'+str(i)]) for i in range(1,17)]
        ax.set_xlim(.5,16.5);ax.set_ylim(-.18,.18)
        axes(ax);ax.set_yticks([-.15,0,.15],['−0.15','0','0.15'])
        ax.stairs(z,np.arange(17)+.5,fill=True,color=colour,alpha=.11)
        ax.stairs(z,np.arange(17)+.5,color=colour,lw=1.6)
        ax.text(-.311,.47,name,transform=ax.transAxes,color=colour,weight='bold',fontsize=9,va='center',
                bbox={'facecolor':'white','edgecolor':'none','pad':1,'alpha':.95})
    axs[-1].set_xticks(range(1,17));axs[-1].set_xlabel('載重區塊 j',labelpad=1)
    save(fig,'loads')
    # Draw both branches with identical geometric endpoints.
    fig=plt.figure(figsize=(6.1,3.36));ax=fig.add_axes([0,0,1,1]);ax.set_xlim(0,100);ax.set_ylim(0,60);ax.axis('off')
    def box(x,y,w,h,label,fg=nav,bg='#EAF1F4',fs=9.7):
        ax.add_patch(patch.FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.15,rounding_size=.7',ec=fg,lw=.85,fc=bg))
        ax.text(x+w/2,y+h/2,label,ha='center',va='center',color=fg,fontsize=fs,linespacing=1.4)
    box(1,47,23,10,'目前裂縫折線\n與本步載重')
    box(31,47,25,10,'求解 L、M\n兩層邊界元素')
    box(63,47,35,10,'修正兩個尖端係數\n估計步末位移誤差')
    for start,stop in [(24,31),(56,63)]:arrow(ax,(start,52),(stop,52),slate)
    arrow(ax,(80.5,47),(80.5,38),slate)
    box(62,26,36,12,'風險超過門檻\n或需強制加密？',rust,'#FFF1E9')
    arrow(ax,(62,32),(46,32),rust);ax.text(53.8,34,'是',ha='center',color=rust,fontsize=9)
    box(15,26,31,12,'解 P、H 兩層\n採用細算外推值',rust,'#FFF1E9')
    arrow(ax,(80.5,26),(80.5,15),teal);ax.text(82.4,19,'否，採學習修正',color=teal,fontsize=8.7)
    arrow(ax,(30.5,26),(30.5,15),rust)
    box(15,3,83,12,'最大環向應力決定轉角，Paris 型律決定長度\n加入新頂點，保留所有已走過的裂縫段',teal,'#E3F4F0')
    ax.plot([15,4,4],[9,9,42],c=slate,lw=1);arrow(ax,(4,42),(4,47),slate)
    ax.text(6,23,'下\n一\n步',ha='left',va='center',fontsize=9,color=slate)
    save(fig,'loop')
setup()
if '--setup' in sys.argv:sys.exit()

def bykey(rows,key='group'):return {r[key]:r for r in rows}
def bypath(rows):
    groups={}
    for r in rows:groups.setdefault(r['id'],[]).append(r)
    return groups
def series(rows,key):return np.array([float(u[key]) for u in rows])
def points(rows):
    return np.array([[float(rows[0]['x0_mm']),float(rows[0]['y0_mm'])]]+[[float(v['x_mm']),float(v['y_mm'])] for v in rows])
def simple_axes(a,xmax=16):
    axes(a);a.set_xticks(np.arange(1,xmax+1));a.set_xlim(.5,xmax+.5)
ref=bypath(read(root/'truth/reference/steps.csv'))
agent=bypath(read(root/'blind/agent/steps.csv'))
metric=bypath(read(root/'eval/agent/steps.csv'))
paths=read(root/'eval/agent/paths.csv')
main=bykey(read(root/'eval/agent/summary.csv'))
def convergence():
    r=read(root/'analysis/static.csv')
    fig,a=plt.subplots(figsize=(6.1,2.65));fig.subplots_adjust(left=.126,bottom=.16,right=.865,top=.86)
    axes(a)
    for i,c in enumerate([muted,plum,nav,slate,rust,teal]):
        sub=[v for v in r if v['id']=='S'+str(i)]
        y=series(sub,'max_abs_F')*1.e3
        a.plot([1,2,3,4],y,lw=1.6,marker=['o','s','D','^','o','s'][i],ms=4.6,markeredgewidth=.6,markeredgecolor='white',color=c,label='S'+str(i))
    a.set_yscale('log');a.set_ylim(.003,5.);a.set_xlim(.9,4.1)
    a.set_yticks([.005,.01,.03,.1,.3,1,3],['0.005','0.01','0.03','0.1','0.3','1','3']);a.tick_params(which='minor',left=False)
    a.set_xticks([1,2,3,4],['32 / 6','48 / 10','96 / 20','192 / 40'])
    a.legend(bbox_to_anchor=(1.01,1.02),loc='upper left',handlelength=1.4,handletextpad=.5,fontsize=8.9)
    tag(a,'與有限元素法的最大分量差（×10⁻³）')
    a.text(1.,1.06,'橫軸為外推的較細層 N / m',transform=a.transAxes,ha='right',fontsize=8.9,color=slate)
    save(fig,'convergence')
def groups():
    keys=['SF','SA','SR','ZF','ZA','ZR']
    labels=['S 固定','S 交替','S 不規則','Z 固定','Z 交替','Z 不規則']
    y=np.arange(6)
    obs=[main[k] for k in keys]
    lo=1000*series(obs,'p50_max_mm');mid=1000*series(obs,'p95_max_mm');hi=1000*series(obs,'worst_mm')
    use=100-series(obs,'save_pct')
    fig,(a,b)=plt.subplots(1,2,figsize=(6.1,3.06),gridspec_kw={'width_ratios':[1.28,1.]})
    fig.subplots_adjust(left=.145,right=.975,bottom=.16,top=.79,wspace=.25)
    for ax in [a,b]:
        axes(ax,'x');ax.set_ylim(5.56,-.56);ax.set_yticks(y);ax.axhspan(3.52,4.48,color='#e5f4f1',zorder=-2)
    a.set_yticklabels(labels);b.set_yticklabels([])
    a.set_xlim(0,9.3);a.set_xticks([0,2,4,6,8]);b.set_xlim(0,12);b.set_xticks([0,3,6,9,12])
    tag(a,'逐條最大尖端偏差（µm）');tag(b,'細算使用率（%）')
    a.hlines(y,lo,hi,color=muted,lw=2)
    a.scatter(lo,y,color='white',edgecolor=slate,s=18,zorder=4,lw=1.05,label='中位數')
    a.scatter(mid,y,color=teal,s=25,zorder=5,label='P95')
    a.scatter(hi,y,color=nav,s=20,zorder=4,marker='|',label='最大值')
    a.legend(loc='upper left',bbox_to_anchor=(-.05,1.29),ncol=3,fontsize=8,handlelength=.8,columnspacing=1.,handletextpad=.25)
    b.barh(y,use,color=[slate,teal,rust]*2,height=.54)
    b.axvline(10,c=rust,ls='--',lw=1.)
    b.text(10,1.205,'上限 10%',ha='center',color=rust,transform=b.get_xaxis_transform(),fontsize=8.6)
    for j,d in enumerate(use):b.text(d-.19 if d>8 else d+.16,j,f'{d:.2f}',fontsize=8.7,ha='right' if d>8 else 'left',va='center',color='white' if d>8 else nav)
    save(fig,'groups')
def specimen():
    fig=plt.figure(figsize=(6.1,3.84))
    a=fig.add_axes([.089,.505,.883,.355]);b=fig.add_axes([.089,.113,.883,.245])
    z=points(ref[demo]);w=points(agent[demo]);x0=z[0].copy()
    v=np.array([list(map(float,t.split(':'))) for t in spec[demo]['vertices_mm'].split('|')])
    z-=x0;w-=x0;v-=x0
    k=series(agent[demo],'H').astype(bool)
    a.plot(*v.T,color=muted,lw=2.5)
    a.plot(*w.T,color=teal,lw=2.6,label='代理')
    a.plot(*z.T,ls=(0,(3,2)),lw=1.05,c=nav,label='全程細算')
    a.scatter(*w[1:][k].T,edgecolor=rust,facecolor='white',s=39,zorder=5,lw=1.55,label='加密步末')
    a.scatter([0],[0],s=12,c=nav,zorder=6)
    a.set_xlim(-.83,max(w[-1,0],z[-1,0])+.25)
    a.set_aspect('equal',adjustable='datalim',anchor='C');a.yaxis.set_major_locator(MaxNLocator(integer=True,nbins=3))
    a.set_xticks(np.arange(0,z[-1,0]+.01,1 if z[-1,0]<12 else 2))
    axes(a,'both')
    fig.text(.089,.945,'相對初始右尖端的軌跡（mm）',fontsize=10.1,weight='bold')
    a.legend(loc='center right',bbox_to_anchor=(1.02,1.25),ncol=3,handlelength=1.45,fontsize=8.3,handletextpad=.35,columnspacing=.76)
    a.set_ylabel('Δy',labelpad=2);a.set_xlabel('Δx',labelpad=0)
    err=series(metric[demo],'separation_mm')*1000
    simple_axes(b);b.set_ylim(0,1.23*max(err))
    b.bar(np.arange(1,17),err,color=np.where(k,rust,teal),width=.65)
    for i in np.flatnonzero(k):
        b.text(i+1,err[i]+max(err)*.035,'H',ha='center',fontsize=8.9,weight='bold',color=rust)
    b.text(.0,1.10,'同步尖端距離（µm）',transform=b.transAxes,weight='bold',fontsize=10.2)
    b.text(1.,1.10,'H 表示該步加密',transform=b.transAxes,ha='right',color=rust,fontsize=8.7)
    b.set_xlabel('步數',labelpad=0)
    save(fig,'specimen')
def evolution():
    z=read(root/'analysis/profile.csv');t=np.arange(1,17)
    fig,(a,b)=plt.subplots(2,1,figsize=(6.1,3.72),sharex=True,gridspec_kw={'height_ratios':[1.4,1.]})
    fig.subplots_adjust(left=.08,right=.975,top=.88,bottom=.128,hspace=.51)
    for g,label,c,marker in [('F','固定',slate,'s'),('A','交替',teal,'o'),('R','不規則',rust,'^')]:
        sub=[v for v in z if v['group']==g]
        a.plot(t,1000*series(sub,'p95_mm'),c=c,marker=marker,ms=3.8,lw=1.7,label=label)
    a.set_ylim(bottom=0);tag(a,'同一步的尖端距離 P95（µm）')
    a.legend(loc='lower right',bbox_to_anchor=(1,1.02),ncol=3,handlelength=1.25,handletextpad=.32,columnspacing=1.)
    obs=series([v for v in z if v['group']=='ALL'],'H')
    b.bar(t,obs,color=[rust if i==2 or i>12 else slate for i in t],width=.68)
    b.set_ylim(0,80);b.set_yticks([0,30,60]);tag(b,'全部試片的細算次數')
    for i,s in zip(t,obs):b.text(i,s+2,str(int(s)),ha='center',color=nav,fontsize=8.5)
    for x in (a,b):simple_axes(x)
    b.set_xlabel('載重區塊 j',labelpad=1)
    save(fig,'evolution')
convergence();groups();specimen();evolution()

def comparison():
    modes=['learned','matched','periodic']
    names=['僅學習修正','等次數隨機','固定第 8 步']
    rows=[r for r in read(root/'analysis/bootstrap.csv') if r['group']=='ALL']
    d=bykey(rows,'metric')
    rows=[d['mean_max_agent_minus_'+i+'_mm'] for i in modes]
    fig,a=plt.subplots(figsize=(6.1,2.28));fig.subplots_adjust(left=.205,right=.935,bottom=.255,top=.795)
    axes(a,'x');a.axvline(0,color=nav,ls=(0,(3,2)),lw=1.05)
    for i,row in enumerate(rows):
        lo,mid,hi=[1000*float(row[k]) for k in ['q025','estimate','q975']]
        a.errorbar(mid,i,xerr=[[mid-lo],[hi-mid]],fmt='o',color=teal if hi<0 else slate,capthick=1.1,capsize=4,ms=5.7,lw=1.6)
        a.text(mid,i-.22,f'{mid:+.3f}',fontsize=8.7,ha='center',color=nav,bbox=dict(facecolor='white',edgecolor='none',pad=.4))
    a.set_yticks([0,1,2],names);a.set_ylim(2.44,-.58);a.set_xlim(-.255,.10)
    a.set_xticks([-.25,-.2,-.15,-.10,-.05,0,.05,.1],['−0.25','−0.20','−0.15','−0.10','−0.05','0','0.05','0.10'])
    a.set_xlabel('代理減對照的平均最大偏差（µm）',labelpad=1.2)
    a.text(0.,1.11,'負值表示代理偏差較小',transform=a.transAxes,color=teal,fontsize=9.6,weight='bold')
    a.text(1.,1.11,'正值表示對照偏差較小',transform=a.transAxes,ha='right',color=slate,fontsize=9.5)
    save(fig,'comparison')
def exampleload():
    fig,ax=plt.subplots(figsize=(6.1,2.56));fig.subplots_adjust(left=.105,right=.965,bottom=.197,top=.8)
    axes(ax,'both')
    for h,n,c,sty in [('F','固定',slate,'--'),('A','交替',teal,'-'),('R','不規則',rust,'-.')]:
        z=points(ref[demo[:-1]+h]);z=z-z[0]
        ax.plot(*z.T,ls=sty,color=c,marker='o' if h=='A' else None,ms=2.8,lw=1.55,label=n)
        ax.scatter(*z[-1],s=20,c=c,zorder=6)
    ax.set_aspect('equal',adjustable='datalim');ax.set_xlabel('Δx（mm）',labelpad=1);ax.set_ylabel('Δy（mm）',labelpad=1)
    ax.legend(ncol=3,bbox_to_anchor=(1,1.01),loc='lower right',columnspacing=1.,handletextpad=.4)
    tag(ax,'同一幾何的三條參考路徑')
    save(fig,'exampleload')
def worst():
    key=main['ALL']['worst_id']
    a=points(ref[key]);b=points(agent[key]);theta=np.arctan2((a[-1]-a[0])[1],(a[-1]-a[0])[0])
    t=np.array([np.cos(theta),np.sin(theta)]);n=np.array([-t[1],t[0]])
    fig,ax=plt.subplots(figsize=(6.1,2.5));fig.subplots_adjust(left=.095,right=.977,bottom=.2,top=.796)
    simple_axes(ax);s=np.arange(1,17)
    for vec,c,ds,name in [(t,nav,'-','沿弦線'),(n,teal,'--','垂直弦線')]:
        off=1000*((b-a)@vec)[1:]
        ax.plot(s,off,marker='o' if ds=='-' else 's',ms=3.65,color=c,label=name,ls=ds,lw=1.5)
    ax.axhline(0,color=muted,lw=.9)
    tag(ax,'最大偏差案例的位移差（µm）')
    ax.legend(ncol=2,bbox_to_anchor=(1.01,1.02),loc='lower right',columnspacing=1.25)
    ax.set_xlabel('載重區塊 j',labelpad=1)
    save(fig,'worst')
def efficiency():
    cells=['train','cal','model','blind/agent','truth/reference']
    vals=[float(read(root/k/('fit.csv' if k=='model' else 'timing.csv'))[0]['wall_s']) for k in cells]
    base=sum(vals[:3]);p,q=vals[-2:]
    fig,a=plt.subplots(figsize=(6.12,2.55));fig.subplots_adjust(left=.138,right=.947,bottom=.227,top=.80)
    n=np.arange(0,6)
    axes(a);a.plot(n,(base+n*p)/60,lw=1.9,color=teal,marker='o',ms=5,label='建立一次模型再重用')
    a.plot(n,n*q/60,lw=1.8,color=nav,marker='s',ms=4.4,label='每批全程細算')
    a.set_xticks(n);a.set_xlim(-.1,5.16);a.set_ylim(0,60)
    a.set_ylabel('累計分鐘',labelpad=2);a.set_xlabel('重複處理批數（每批 384 條）',labelpad=1)
    a.legend(loc='lower left',bbox_to_anchor=(.0,1.025),ncol=2)
    v=base/(q-p);a.scatter(v,v*q/60,s=55,ec=rust,fc='white',lw=1.55,zorder=4)
    a.annotate(f'約 {v:.2f} 批',xy=(v,v*q/60),xytext=(.17,32),color=rust,fontsize=9.4,
               arrowprops={'arrowstyle':'->','color':rust,'lw':.9})
    save(fig,'efficiency')
comparison();exampleload();worst();efficiency()

def audit():
    z=read(root/'analysis/risk_deciles.csv')
    t=series(z,'decile');score=series(z,'mean_score_mm')*1000;obs=series(z,'mean_error_mm')*1000
    fig,a=plt.subplots(figsize=(6.1,2.72))
    fig.subplots_adjust(left=.1,right=.958,bottom=.214,top=.803)
    axes(a);a.set_xticks(t);a.set_ylim(0,.44);a.set_xlim(.4,10.6)
    a.bar(t,obs,width=.63,color=teal,label='原提案的實際平均誤差')
    a.plot(t,score,color=rust,lw=1.7,marker='D',ms=4.1,label='決策前平均風險分數')
    a.legend(loc='lower right',bbox_to_anchor=(1.,1.026),ncol=2,columnspacing=1.1,handlelength=1.3)
    tag(a,'單步距離（µm）')
    a.set_xlabel('風險分組（1 最低，10 最高）',labelpad=2)
    save(fig,'audit')
if (root/'analysis/risk_deciles.csv').exists():audit()
def sensitivity():
    a=read(root/'study/eval_agent/paths.csv')
    base=[r['id'] for r in a]
    idx={a:i for i,a in enumerate(base)}
    x=['agent','dense','half'];labels=['代理與參考','更細網格與參考','半步與參考'];colors=[teal,nav,rust]
    fig,ax=plt.subplots(figsize=(6.1,2.73));fig.subplots_adjust(left=.252,bottom=.252,top=.853,right=.955)
    axes(ax,'x');ax.set_xscale('log')
    rg=[]
    for i,m in enumerate(x):
        d=bykey(read(root/('study/eval_'+m+'/paths.csv')),'id')
        y=np.array([float(d[j]['max_mm']) for j in base])
        rg+=y.tolist()
        order=y.argsort();pos=np.zeros(len(y))
        for k in range(len(order)):pos[order[k]]=-.2+.4*(((k*5)%7)/6)
        ax.scatter(y,i+pos,s=15,color=colors[i],alpha=.72,lw=0,zorder=3)
        ax.scatter([np.sort(y)[math.ceil(.95*len(y))-1]],i,s=70,facecolor='none',edgecolor=colors[i],marker='D',lw=1.1,zorder=4)
    ax.set_ylim(2.54,-.53);ax.set_yticks([0,1,2],labels)
    ax.set_xlim(10**math.floor(np.log10(min(rg))),10**math.ceil(np.log10(max(rg)*1.2)))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v,i:f'{v:g}'));ax.tick_params(axis='x',which='minor',length=0)
    ax.set_xlabel('各路徑的最大同步偏差（mm，對數軸）',labelpad=3)
    tag(ax,'相同的 24 條路徑')
    ax.text(1,1.073,'空心菱形為 P95',transform=ax.transAxes,ha='right',fontsize=9,color=slate)
    save(fig,'sensitivity')
if (root/'study/eval_agent/paths.csv').exists():sensitivity()


def reflection():
    raw=bykey(read(root/'reflection/eval_direct/paths.csv'),'id')
    norm=bykey(read(root/'reflection/eval_normalized/paths.csv'),'id')
    fig,aa=plt.subplots(1,2,figsize=(6.15,2.7),sharey=True)
    fig.subplots_adjust(left=.106,right=.967,wspace=.18,top=.805,bottom=.16)
    for a,g,t in zip(aa,'SZ',['直裂縫起始','既有雙折角']):
        axes(a);a.set_ylim(-.55,30.55);a.set_yticks([0,10,20,30])
        a.set_xlim(-.25,1.3);a.set_xticks([0,1],['原座標','轉換後'])
        keys=[k for k in raw if k.startswith(g)]
        n=0
        for k in keys:
            x,y=[1000*float(v[k]['max_mm']) for v in (raw,norm)]
            if x>y:n+=1
            a.plot([0,1],[x,y],lw=.72,color=teal if x>y else rust,alpha=.38 if x>y else .95,marker='o',ms=2.1)
        tag(a,g+'　'+t);a.text(1.,1.064,f'{n}／{len(keys)} 降低',ha='right',color=teal,fontsize=9.2,transform=a.transAxes)
    aa[0].set_ylabel('最大同步偏差（µm）',labelpad=1)
    save(fig,'reflection')
if (root/'reflection/eval_normalized/paths.csv').exists():reflection()

def time_profiles():
    r16=bypath(read(root/'study/reference.csv'))
    r32=bypath(read(root/'study/half/steps.csv'))
    r64=bypath(read(root/'time_transfer/4/reference/steps.csv'))
    fig,aa=plt.subplots(1,2,figsize=(6.15,2.87))
    fig.subplots_adjust(left=.103,bottom=.214,right=.97,wspace=.34,top=.702)
    for a,id,txt in zip(aa,['S-732903-0001F','Z-732903-0004A'],['S-0001-F　固定剪力','Z-0004-A　交替剪力']):
        axes(a);tag(a,txt)
        for k,h,c,marker,ls in [(r16,r32,nav,'o','-'),(r32,r64,rust,'s','--')]:
            low,high=k[id],h[id]
            d=[0.0]+[1000*math.hypot(float(x['x_mm'])-float(y['x_mm']),float(x['y_mm'])-float(y['y_mm'])) for x,y in zip(low,high[1::2])]
            a.plot(np.linspace(0,32,len(d)),d,color=c,marker=marker,ms=2.85,lw=1.5,ls=ls,markevery=2 if len(d)>17 else 1,label=f'{len(low)} 與 {len(high)} 步')
        a.set_xticks([0,8,16,24,32]);a.set_xlim(-.5,32.7);a.set_ylim(bottom=0)
        a.yaxis.set_major_locator(MaxNLocator(nbins=4))
        a.set_xlabel('累積循環數（萬次）',labelpad=2)
    aa[0].set_ylabel('尖端距離（µm）',labelpad=1)
    fig.legend(*aa[0].get_legend_handles_labels(),bbox_to_anchor=(.54,.999),ncol=2,loc='upper center',handlelength=2.3)
    save(fig,'time_profiles')
if (root/'time_transfer/4/reference/steps.csv').is_file():time_profiles()
