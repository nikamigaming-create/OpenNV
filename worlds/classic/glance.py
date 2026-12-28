"""A rough picture of what was built, without the game or a graphics card."""
import math
from functools import lru_cache
import numpy as np
from PIL import Image
def picture(stand,g,data,centre,path,span=9000,size=(1500,950),yaw=35.,pitch=32.):
    """Orthographic, lit, sampled from the finished meshes at their final places."""
    @lru_cache(None)
    def texture(name):
        with Image.open(data/name.replace('\\','/')) as im:
            im=im.convert('RGBA');im.thumbnail((256,256));return np.asarray(im,'f4')/255
    w,h=size;a,b=math.radians(yaw),math.radians(pitch);right=np.array([math.cos(a),math.sin(a),0]);into=np.array([-math.sin(a),math.cos(a),0]);up=into*math.sin(b)+np.array([0,0,math.cos(b)]);depth=into*math.cos(b)-np.array([0,0,math.sin(b)])
    sun=np.array([.45,-.5,.74]);k=w/span;deep=np.full(w*h,1e9);out=np.tile(np.array([.55,.63,.72],'f4'),(w*h,1))
    def splat(p,c):
        p=p-centre;x=(p@right*k+w/2).astype(int);y=(h/2-p@up*k).astype(int);z=p@depth;ok=(x>=0)&(x<w)&(y>=0)&(y<h);i=(y*w+x)[ok];z=z[ok];c=c[ok];order=np.argsort(-z);i,z,c=i[order],z[order],c[order]
        win=z<deep[i];deep[i[win]]=z[win];out[i[win]]=c[win]
    n=int(span*1.5/18);u,v=np.meshgrid(np.linspace(-.75,.75,n),np.linspace(-.75,.75,n));x=centre[0]+u.ravel()*span;y=centre[1]+v.ravel()*span*1.4
    i=np.clip(np.rint((x-g.x0)/128).astype(int)+1,1,len(g.x)-2);j=np.clip(np.rint((y-g.y0)/128).astype(int)+1,1,len(g.y)-2);c=g.albedo()[j,i]/255.*(.55+.6*np.clip((g.normals[j-1,i-1]/127.)@sun,0,1))[:,None];splat(np.stack((x,y,g.z(x,y)),1),c.astype('f4'))
    rng=np.random.default_rng(3)
    for name,at,turn,scale in stand.refs:
        if np.hypot(at[0]-centre[0],at[1]-centre[1])>span*1.1:continue
        t=-math.radians(turn);r=np.array([[math.cos(t),math.sin(t),0],[-math.sin(t),math.cos(t),0],[0,0,1]])*scale
        for m in stand.jobs[name][0]:
            p=m.v[m.t].astype('f8');area=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)*scale*scale/2;count=np.minimum(np.ceil(area*k*k*1.6),4000).astype(int)+1;f=np.repeat(np.arange(len(p)),count)
            s,q=rng.random((2,len(f)));flip=s+q>1;s[flip],q[flip]=1-s[flip],1-q[flip];wt=np.stack((1-s-q,s,q),1)[...,None]
            world=((p[f]*wt).sum(1)@r)+at;nn=(m.n[m.t][f]*wt).sum(1)@r/scale;uv=(m.uv[m.t][f]*wt).sum(1);im=texture(m.skin.diffuse);c=im[(np.floor((uv[:,1]%1)*im.shape[0])).astype(int)%im.shape[0],(np.floor((uv[:,0]%1)*im.shape[1])).astype(int)%im.shape[1]]
            keep=c[:,3]>.45;light=.55+.6*np.clip(nn@sun,0,1);colour=c[:,:3]*light[:,None]
            if m.c is not None:colour=colour*(m.c[m.t][f]*wt).sum(1)[:,:3]
            splat(world[keep],colour[keep].astype('f4'))
    Image.fromarray(np.clip(out.reshape(h,w,3)**.85*285,0,255).astype('u1')).save(path,quality=88)
