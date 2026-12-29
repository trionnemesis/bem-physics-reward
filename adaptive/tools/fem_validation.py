"""Optional P2 plane-stress FEM, signed interaction integral for rotated internal cracks.
Optional validation, never used to generate training targets. Coordinates in 100 mm.
"""
import sys,math,csv
from pathlib import Path
import numpy as np
import gmsh
from scipy.sparse.linalg import spsolve
from skfem import MeshTri,Basis,FacetBasis,ElementVector,ElementTriP2,LinearForm,asm,condense
from skfem.models.elasticity import linear_elasticity
from skfem.helpers import sym_grad

def mesh(a,x,y,r,scale,phi,hx,hy):
    c,s=math.cos(phi),math.sin(phi)
    tipxy=[(x+t*a*c,y+t*a*s) for t in (-1,1)]
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal",0)
        gmsh.model.add("plate")
        g=gmsh.model.geo
        pts=[g.addPoint(X,Y,0) for X,Y in [(-1,-2),(1,-2),(1,2),(-1,2)]]
        edges=[g.addLine(pts[i-1],pts[i]) for i in range(4)]
        loops=[g.addCurveLoop(edges)]
        if r>0:
            mid=g.addPoint(hx,hy,0)
            circle=[g.addPoint(hx+r*math.cos(q),hy+r*math.sin(q),0) for q in np.arange(4)*math.pi/2]
            arcs=[g.addCircleArc(circle[i-1],mid,circle[i]) for i in range(4)]
            loops.append(g.addCurveLoop(arcs))
        surface=g.addPlaneSurface(loops)
        tips=[g.addPoint(X,Y,0) for X,Y in tipxy]
        crack=g.addLine(*tips)
        g.synchronize()
        gmsh.model.mesh.embed(1,[crack],2,surface)
        def h(dim,idx,X,Y,Z,lc):
            dist=min(math.hypot(X-u,Y-v) for u,v in tipxy)
            hole=abs(math.hypot(X-hx,Y-hy)-r) if r>0 else 100.
            return scale*min(.11,.00065+.145*dist,.026+.32*hole)
        gmsh.model.mesh.setSizeCallback(h)
        gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary",0)
        gmsh.option.setNumber("General.NumThreads",1)
        gmsh.option.setNumber("Mesh.Algorithm",6)
        gmsh.model.mesh.generate(2)
        ids,xyz,_=gmsh.model.mesh.getNodes()
        X=xyz.reshape(-1,3)[:,:2]
        tags=gmsh.model.mesh.getElementsByType(2)[1].reshape(-1,3)
        ids_sort=ids.argsort()
        T=ids_sort[np.searchsorted(ids[ids_sort],tags)]
    finally:gmsh.finalize()
    # Remove auxiliary points, duplicate only the slit-interior nodes.
    used,new=np.unique(T,return_inverse=True)
    X=X[used];T=new.reshape(-1,3)
    aligned=(X-np.array([x,y]))@np.array([[c,-s],[s,c]])
    i=np.flatnonzero((np.abs(aligned[:,0])<a-1e-9)&(np.abs(aligned[:,1])<1e-9))
    assert len(i)>2
    duplicate=np.arange(len(X)); duplicate[i]=len(X)+np.arange(len(i))
    below=aligned[T,1].mean(1)<0
    T[below]=duplicate[T[below]]
    X=np.concatenate((X,X[i]))
    return MeshTri(np.ascontiguousarray(X.T),np.ascontiguousarray(T.T))

@LinearForm
def load(v,w):
    return v[1]*np.sign(w.x[1])
def fields(a,x,y,r,scale,phi,hx,hy):
    m=mesh(a,x,y,r,scale,phi,hx,hy)
    elem=ElementVector(ElementTriP2())
    basis=Basis(m,elem,intorder=5)
    facets=m.facets_satisfying(lambda X: np.isclose(np.abs(X[1]),2))
    nu=.30;lam=nu/(1.-nu**2);mu=.5/(1.+nu)
    A=asm(linear_elasticity(lam,mu),basis)
    f=asm(load,FacetBasis(m,elem,facets=facets))
    i,j=[np.argmin((m.p[0]-s)**2+(m.p[1]+2)**2) for s in [-1.,1.]]
    D=np.r_[basis.nodal_dofs[:,i],basis.nodal_dofs[1,j]]
    A0,b,u,ix=condense(A,f,D=D)
    u[ix]=spsolve(A0,b)
    uh=basis.interpolate(u)
    eps=sym_grad(uh)
    stress=2*mu*eps+lam*np.eye(2)[:,:,None,None]*np.trace(eps,axis1=0,axis2=1)
    return basis,uh,eps,stress

def unit_gradient(dx,dy,mode):
    # u = sqrt(r)/(2 mu sqrt(2 pi)) * f(theta), and fp = df/dtheta.
    nu = .30
    kappa = (3-nu)/(1+nu)
    theta = np.arctan2(dy,dx)
    r = np.hypot(dx,dy)
    c,s = np.cos(theta/2), np.sin(theta/2)
    C,S = dx/r, dy/r
    if mode == 1:
        f = np.stack((c,s))*(kappa-C)
        fp = np.stack((-.5*s,.5*c))*(kappa-C)+np.stack((c,s))*S
    else:
        p,q = kappa+2+C, kappa-2+C
        f = np.stack((s*p,-c*q))
        fp = np.stack((.5*c*p-s*S,.5*s*q+c*S))
    return np.stack((.5*C*f-S*fp,.5*S*f+C*fp),axis=1)*((1+nu)/np.sqrt(2*math.pi*r))

def mixed(a,x,y,r,scale,phi,hx,hy):
    basis,uh,eps,sigma = fields(a,x,y,r,scale,phi,hx,hy)
    c,s = math.cos(phi),math.sin(phi)
    Rmat=np.array([[c,-s],[s,c]])
    # R has the local tangent and normal as columns.
    rotate=lambda T:np.einsum('ij,ikab,kl->jlab',Rmat,T,Rmat,optimize=True)
    grad=rotate(uh.grad)
    sigma=rotate(sigma)
    X,Y = basis.global_coordinates()
    nu = .3
    vals = []
    for sign in (1,-1):
        dx=sign*((X-x)*c+(Y-y)*s)-a
        dy=sign*(-(X-x)*s+(Y-y)*c)
        R = np.hypot(dx,dy)
        xt,yt=x+sign*a*c,y+sign*a*s
        edge=min(1-abs(xt),2-abs(yt))
        clear=math.hypot(xt-hx,yt-hy)-r if r>0 else 1e6
        R2 = .95*min(a,edge,clear)
        R1 = .35*R2
        t = np.clip((R-R1)/(R2-R1),0,1)
        dq = np.stack((dx,dy))*(-6*t*(1-t)/(R2-R1)/R)
        for mode in (1,2):
            du = unit_gradient(dx,dy,mode)
            strain = .5*(du+du.swapaxes(0,1))
            aux = strain/(1+nu)+np.eye(2)[:,:,None,None]*np.trace(strain,axis1=0,axis2=1)*nu/(1-nu**2)
            flux = np.einsum('ijab,iab->jab',sigma,du[:,0])
            flux += np.einsum('ijab,iab->jab',aux,grad[:,0])
            flux[0] -= (sigma*strain).sum((0,1))
            interaction = np.sum(flux*dq*basis.dx)
            vals.append(interaction/(2*math.sqrt(math.pi*a)))
    return basis.N,np.array(vals)

def peak(vals):
    return max(math.hypot(*vals[:2]),math.hypot(*vals[2:]))

def main():
    # Predetermined before opening the N96 answers. First positive/negative
    # specimen of B, first specimen at each shifted hole in C for each tilt
    # sign, and the first D that invoked precision. No filtering by FEM error.
    root=Path(__file__).resolve().parents[1]
    cases=list(csv.DictReader(open(root/'data/holdout/cases.csv')))
    gates={row['id']:int(row['fine_mask']) for row in csv.DictReader(open(root/'report/blind/straight/gate.csv'))}
    jobs={}
    for row in cases:
        name=row['id']
        if row['group'] in ('B','C'):
            tag=(row['group'],row['hx_mm'],float(row['angle_deg'])>0)
            jobs.setdefault(tag,(row,4))
        elif row['group']=='D' and gates[name]:
            j=max(k for k in range(1,5) if gates[name]&(1<<k))
            jobs.setdefault('D',(row,j))
    assert len(jobs)==7
    keys=[row['id'] for row,j in jobs.values()]
    ref=Path(sys.argv[1]) if len(sys.argv)>1 else root/'report/oracle/n96.csv'
    with open(ref) as f:
        fine={(v['id'],int(v['action'])):np.array([float(v[col]) for col in ('RI','RII','LI','LII')])
              for v in csv.DictReader(f) if v['id'] in keys}
    output=csv.writer(sys.stdout,lineterminator='\n')
    output.writerow(['id','action','scale','dofs','RI','RII','LI','LII','max_abs_F_delta','FEM_S','BEM_S','abs_S_delta'])
    for row,j in jobs.values():
        x,d,a,hx,hy=[float(row[col])*.01 for col in ('x_mm','d_mm','a_mm','hx_mm','hy_mm')]
        name=row['id']
        phi=math.radians(float(row['angle_deg']))
        for scale in (1.,.62):
            for k in (0,j):
                r=math.sqrt(.4*k/math.pi)
                dofs,val=mixed(a,x,-d,r,scale,phi,hx,hy)
                exact=fine[name,k]
                if not k:
                    FEM0,BEM0=peak(val),peak(exact)
                S1,S2=FEM0/peak(val),BEM0/peak(exact)
                output.writerow([name,k,scale,dofs,*val,max(abs(val-exact)),S1,S2,abs(S1-S2)])
                sys.stdout.flush()
if __name__=='__main__':main()
