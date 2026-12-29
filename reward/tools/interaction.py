"""Optional independent interaction-integral reconstruction of signed F_I and F_II.

This file shares the P2 FEM mesh and solution with fem_check.py, not the BEM
basis. It differentiates the two unit-K Williams displacement fields. Local
axes for the left tip are the global axes rotated by pi. E=1, plane stress.
"""
import csv
import math
from pathlib import Path
import numpy as np
from fem_check import fields

P = Path(__file__).resolve().parents[1]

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

def mixed(a,x,y,r,scale):
    basis,uh,eps,sigma = fields(a,x,y,r,scale)
    X,Y = basis.global_coordinates()
    nu = .3
    vals = []
    for sign in (1,-1):
        dx,dy = (X-x-sign*a)*sign,(Y-y)*sign
        R = np.hypot(dx,dy)
        R2 = .95*min(a,1-abs(x+sign*a))
        R1 = .35*R2
        t = np.clip((R-R1)/(R2-R1),0,1)
        dq = np.stack((dx,dy))*(-6*t*(1-t)/(R2-R1)/R)
        for mode in (1,2):
            du = unit_gradient(dx,dy,mode)
            strain = .5*(du+du.swapaxes(0,1))
            aux = strain/(1+nu)+np.eye(2)[:,:,None,None]*np.trace(strain,axis1=0,axis2=1)*nu/(1-nu**2)
            flux = np.einsum('ijab,iab->jab',sigma,du[:,0])
            flux += np.einsum('ijab,iab->jab',aux,uh.grad[:,0])
            flux[0] -= (sigma*strain).sum((0,1))
            interaction = np.sum(flux*dq*basis.dx)
            vals.append(interaction/(2*math.sqrt(math.pi*a)))
    return basis.N,np.array(vals)

def peak_mts(values):
    # Independent numerical maximization, avoiding the half-angle formula.
    from scipy.optimize import minimize_scalar
    def strength(i,ii):
        def objective(angle):
            c,s = math.cos(angle/2),math.sin(angle/2)
            return -(i*c**3 - 3*ii*s*c*c)
        return -minimize_scalar(objective,bounds=(-math.pi/2,math.pi/2),method='bounded').fun
    return max(strength(*values[:2]),strength(*values[2:]))

def main():
    with open(P/'data/n96.csv') as f:
        table = {(r['id'],int(r['action'])):r for r in csv.DictReader(f)}
    print("id,action,mesh_scale,dofs,RI,RII,LI,LII,max_abs_F_error,FEM_MTS_S,BEM_MTS_S",flush=True)
    for x in (36,44,54):
        key = f"{x}_66_16"
        for j in (0,4):
            n,values = mixed(.16,x/100,-.66,math.sqrt(.4*j/math.pi),.62)
            row = table[key,j]
            reference = np.array([float(row[k]) for k in ('RI','RII','LI','LII')])
            error = np.max(np.abs(values-reference))
            peak,other = peak_mts(values),peak_mts(reference)
            if j==0: p0,q0 = peak,other
            print(key,j,.62,n,*values,error,p0/peak,q0/other,sep=',',flush=True)
            assert error<.005 and abs(p0/peak-q0/other)<.005
if __name__=='__main__':
    main()
