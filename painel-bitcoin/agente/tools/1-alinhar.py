import cv2,numpy as np,sys
O=['cima-esquerda','cima','cima-direita','esquerda','centro','direita','baixo-esquerda','baixo','baixo-direita']
SRC='/home/user/iPhone/painel-bitcoin/holograma/';OUT=sys.argv[1]
W,H=1126,1397
def load(k):
    im=cv2.imread(SRC+k+'.webp');return cv2.resize(im,(W,H),interpolation=cv2.INTER_AREA) if im.shape[:2]!=(H,W) else im
def chest(im):
    g=cv2.GaussianBlur(im.min(2).astype(np.float32),(0,0),12);g[:int(.6*H)]=0
    y,x=np.unravel_index(g.argmax(),g.shape);return x,y
def lum(im):return cv2.GaussianBlur(im.astype(np.float32).sum(2),(0,0),5)
base=load('centro');bx,by=chest(base);bl=lum(base)
Y0=int(.74*H)  # corpo: abaixo do pescoço
def edges(l,y):
    r=l[y-6:y+7].mean(0);t=r.max()*.45;xs=np.where(r>t)[0]
    # contorno do pescoço: picos mais externos dentro da faixa central
    xs=xs[(xs>.2*W)&(xs<.8*W)];return xs[0],xs[-1]
res={}
for k in O:
    im=load(k)
    if k=='centro':cv2.imwrite(OUT+k+'.png',im);continue
    cx,cy=chest(im);best=None
    for s in np.arange(.9,1.3,.01):
        for dx in range(-12,13,6):
            for dy in range(-12,13,6):
                M=np.float32([[s,0,bx+dx-s*cx],[0,s,by+dy-s*cy]])
                w=cv2.warpAffine(lum(im),M,(W,H),borderMode=cv2.BORDER_REPLICATE)
                a=w[Y0:,:];b=bl[Y0:,:]
                c=((a-a.mean())*(b-b.mean())).mean()/(a.std()*b.std())
                if best is None or c>best[0]:best=(c,s,dx,dy)
    c,s,dx,dy=best
    M=np.float32([[s,0,bx+dx-s*cx],[0,s,by+dy-s*cy]])
    w=cv2.warpAffine(im,M,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
    res[k]=(round(c,3),round(s,2),dx,dy,cx,cy);print(k,res[k],flush=True)
    cv2.imwrite(OUT+k+'_reg.png',w)
