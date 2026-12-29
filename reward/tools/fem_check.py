"""Independent P2 plane-stress FEM + domain J audit for selected unit-load cases.
Optional validation, never used to generate training targets. Coordinates in 100 mm.
"""
import sys,math
import numpy as np
import gmsh
from scipy.sparse.linalg import spsolve
from skfem import MeshTri,Basis,FacetBasis,ElementVector,ElementTriP2,LinearForm,asm,condense
from skfem.models.elasticity import linear_elasticity
from skfem.helpers import sym_grad

def mesh(a,x,y,r,scale):
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal",0)
        gmsh.model.add("plate")
        g=gmsh.model.geo
        pts=[g.addPoint(X,Y,0) for X,Y in [(-1,-2),(1,-2),(1,2),(-1,2)]]
        edges=[g.addLine(pts[i-1],pts[i]) for i in range(4)]
        loops=[g.addCurveLoop(edges)]
        if r>0:
            mid=g.addPoint(0,1,0)
            circle=[g.addPoint(r*math.cos(q),1+r*math.sin(q),0) for q in np.arange(4)*math.pi/2]
            arcs=[g.addCircleArc(circle[i-1],mid,circle[i]) for i in range(4)]
            loops.append(g.addCurveLoop(arcs))
        surface=g.addPlaneSurface(loops)
        tips=[g.addPoint(X,y,0) for X in [x-a,x+a]]
        crack=g.addLine(*tips)
        g.synchronize()
        gmsh.model.mesh.embed(1,[crack],2,surface)
        def h(dim,idx,X,Y,Z,lc):
            dist=math.hypot(abs(X-x)-a,Y-y)
            hole=abs(math.hypot(X,Y-1)-r) if r>0 else 100.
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
    i=np.flatnonzero((np.abs(X[:,0]-x)<a-1e-9)&(np.abs(X[:,1]-y)<1e-9))
    assert len(i)>2
    duplicate=np.arange(len(X)); duplicate[i]=len(X)+np.arange(len(i))
    below=X[T,1].mean(1)<y
    T[below]=duplicate[T[below]]
    X=np.concatenate((X,X[i]))
    return MeshTri(np.ascontiguousarray(X.T),np.ascontiguousarray(T.T))

@LinearForm
def load(v,w):
    return v[1]*np.sign(w.x[1])
def fields(a,x,y,r,scale):
    m=mesh(a,x,y,r,scale)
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

def solve(a,x,y,r,scale):
    basis,uh,eps,stress=fields(a,x,y,r,scale)
    W=.5*(eps*stress).sum((0,1))
    # Domain integral: q=1 around a single tip, decreases smoothly towards zero.
    v=np.einsum('ijab,iab->jab',stress,uh.grad[:,0]);v[0]-=W
    X,Y=basis.global_coordinates()
    k=[]
    for sign in [1.,-1.]:
        dx=X-x-sign*a;dy=Y-y;R=np.hypot(dx,dy)
        for size in [.70,.95]:
            R2=min(a,1.-abs(x+sign*a))*size
            R1=.35*R2
            t=np.clip((R-R1)/(R2-R1),0,1)
            grad=-6*t*(1-t)/(R2-R1)
            J=sign*np.sum(grad*(v[0]*dx+v[1]*dy)/R*basis.dx)
            k.append(math.sqrt(J/(math.pi*a)))
    return basis.N,*k
if __name__=='__main__':
    print("id,action,mesh_scale,dofs,R1,R2,L1,L2",flush=True)
    for x,d,a,j in [(0,0,30,0),(44,66,16,0),(44,66,16,4),(68,42,20,4),(30,42,20,4),(60,96,14,2)]:
        for scale in map(float,sys.argv[1:] or ('1','.62')):
            info=solve(a/100.,x/100.,-d/100.,math.sqrt(.4*j/math.pi),scale)
            print(f"{x}_{d}_{a}",j,scale,*info,sep=',',flush=True)
