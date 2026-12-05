import cv2,numpy as np
from PIL import Image
O=['cima-esquerda','cima','cima-direita','esquerda','centro','direita','baixo-esquerda','baixo','baixo-direita']
base=cv2.imread('centro.png');H,W=base.shape[:2]
PY=.67
def ss(a,b,x):t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def mask(im):return cv2.GaussianBlur(im.astype(np.float32).sum(2),(0,0),6)>260
def meas(im):
    m=mask(im);top=np.where(m[:,int(.3*W):int(.7*W)].sum(1)>15)[0][0]
    ws=[]
    for f in (.1,.16,.22,.28):
        y=int(top+f*(PY*H-top));xs=np.where(m[y-3:y+4].mean(0)>.5)[0];ws.append(np.ptp(xs))
    return top,np.array(ws,float)
def ed(im,fy):
    m=mask(im);y=int(fy*H);r=m[y-4:y+5,int(.2*W):int(.8*W)].mean(0)>.5;xs=np.where(r)[0]+int(.2*W);return float(xs[0]),float(xs[-1])
ims={k:(base if k=='centro' else cv2.imread(k+'_reg.png')) for k in O}
sz={k:meas(ims[k]) for k in O};tF,wF=sz['centro']
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
lc,rc=ed(base,PY)
S=[]
for k in O:
    im=ims[k]
    if k!='centro':
        t,w=sz[k];syk=(PY*H-tF)/(PY*H-t);sxk=float(np.clip(np.mean(wF/w),1.0,syk));s=(sxk,syk);l0,r0=ed(im,PY);px=(l0+r0)/2;py=PY*H
        r=ss(PY*H,.55*H,yy);sy=1+(syk-1)*r;sx=1+(sxk-1)*r
        im=cv2.remap(im,(px+(xx-px)/sx).astype(np.float32),(py+(yy-py)/sy).astype(np.float32),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
        lp,rp=ed(im,PY);wy=ss(.54*H,PY*H,yy)
        sx=lp+(xx-lc)*(rp-lp)/(rc-lc)
        im=cv2.remap(im,(xx+(sx-xx)*wy).astype(np.float32),yy,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
        a=ss(.682*H,.652*H,yy)[...,None]
        im=np.clip(im*a+base*(1-a),0,255).astype(np.uint8)
        bg=np.median(base[:40,:40].reshape(-1,3),0);f=ss(.01*H,.075*H,yy)[...,None];im=np.clip(bg+(im-bg)*f,0,255).astype(np.uint8)
        print(k,'escala x %.3f y %.3f'%s,'pescoço',lp/W,rp/W,'->',lc/W,rc/W)
    Image.fromarray(cv2.cvtColor(im,cv2.COLOR_BGR2RGB)).resize((900,1117),Image.LANCZOS).save('/home/user/iPhone/painel-bitcoin/agente/img/'+k+'.webp',quality=90,method=6)
    S.append(cv2.resize(im,(450,558)))
cv2.imwrite('fin.png',np.vstack([np.hstack(S[i:i+3]) for i in (0,3,6)]))
