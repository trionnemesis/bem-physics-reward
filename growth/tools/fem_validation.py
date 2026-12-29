"""Optional P2 plane-stress FEM, signed interaction integral for x-monotone internal polylines.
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

def mesh(tipxy,r,scale,hx,hy):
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
        crack=[g.addLine(i,j) for i,j in zip(tips,tips[1:])]
        g.synchronize()
        gmsh.model.mesh.embed(1,crack,2,surface)
        def h(dim,idx,X,Y,Z,lc):
            dist=min(math.hypot(X-u,Y-v) for u,v in tipxy)
            hole=abs(math.hypot(X-hx,Y-hy)-r) if r>0 else 100.
            return scale*min(.11,.000048+.154*dist,.026+.32*hole)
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
    # Retain one node at each end. At internal bends the two faces
    # are separated by the same piecewise graph used by the CAD mesh.
    xs,ys=np.array(tipxy).T
    assert (np.diff(xs)>0).all()
    surface=np.abs(X[:,1]-np.interp(X[:,0],xs,ys))<1.e-9
    i=np.flatnonzero(surface & (X[:,0]>xs[0]+1.e-9) & (X[:,0]<xs[-1]-1.e-9))
    assert len(i)>2
    duplicate=np.arange(len(X)); duplicate[i]=len(X)+np.arange(len(i))
    cent=X[T].mean(axis=1)
    below=cent[:,1]<np.interp(cent[:,0],xs,ys)
    T[below]=duplicate[T[below]]
    X=np.concatenate((X,X[i]))
    m=MeshTri(np.ascontiguousarray(X.T),np.ascontiguousarray(T.T))
    # Exactly two copies of every fracture edge, no spurious free edges.
    vf=m.facets[:,m.boundary_facets()]
    xy=X[vf].mean(axis=0)
    ext=(np.abs(xy[:,0])>1-1.e-9)|(np.abs(xy[:,1])>2-1.e-9)
    if r>0:
        ext|=np.all(abs(np.hypot(*(X[vf]-[hx,hy]).transpose(2,0,1))-r)<1.e-8,axis=0)
    slit=xy[~ext]
    assert len(slit)==2*(len(i)+1)
    assert np.allclose(slit[:,1],np.interp(slit[:,0],xs,ys),atol=1.e-9,rtol=0)
    return m

@LinearForm
def load(v,w):
    return v[0]*w.tau*w.n[1]+v[1]*(w.n[1]+w.tau*w.n[0])
def fields(tipxy,r,scale,hx,hy,tau):
    m=mesh(tipxy,r,scale,hx,hy)
    elem=ElementVector(ElementTriP2())
    basis=Basis(m,elem,intorder=5)
    facets=m.facets_satisfying(lambda X: np.isclose(np.abs(X[1]),2)|np.isclose(np.abs(X[0]),1))
    nu=.30;lam=nu/(1.-nu**2);mu=.5/(1.+nu)
    A=asm(linear_elasticity(lam,mu),basis)
    f=asm(load,FacetBasis(m,elem,facets=facets),tau=tau)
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

def mixed(tipxy,r,scale,hx,hy,tau):
    basis,uh,eps,sigma = fields(tipxy,r,scale,hx,hy,tau)
    a=.5*np.linalg.norm(np.diff(tipxy,axis=0),axis=1).sum()
    # The entire integration annulus lies on the final straight leg.
    x,y=tipxy[-1]
    ds=np.array([x,y])-tipxy[-2]
    leg=np.linalg.norm(ds)
    c,s=ds/leg
    Rmat=np.array([[c,-s],[s,c]])
    # R has the local tangent and normal as columns.
    rotate=lambda T:np.einsum('ij,ikab,kl->jlab',Rmat,T,Rmat,optimize=True)
    grad=rotate(uh.grad)
    sigma=rotate(sigma)
    X,Y = basis.global_coordinates()
    nu = .3
    vals = []
    for fraction in (.85,.58):
        dx=(X-x)*c+(Y-y)*s
        dy=-(X-x)*s+(Y-y)*c
        R=np.hypot(dx,dy)
        edge=min(1-abs(x),2-abs(y))
        clear=math.hypot(x-hx,y-hy)-r if r>0 else 1.e6
        R2=fraction*min(a,leg,edge,clear)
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

def main():
    root=Path(__file__).resolve().parents[1]
    cases=list(csv.DictReader(open(root/'data/kinks.csv')))
    output=csv.writer(sys.stdout,lineterminator='\n')
    output.writerow(['id','scale','dofs','FI_85','FII_85','FI_58','FII_58'])
    for row in cases:
        if len(sys.argv)>1 and row['id'] not in sys.argv[1:]:
            continue
        hx,hy,r=[.01*float(row[v]) for v in ['hx_mm','hy_mm','r_mm']]
        p=[[.01*float(q) for q in pt.split(':')] for pt in row['vertices_mm'].split('|')]
        for scale in (1.,.65):
            n,f=mixed(p,r,scale,hx,hy,float(row['tau']))
            output.writerow([row['id'],scale,n,*f])
            sys.stdout.flush()
if __name__=='__main__':main()
