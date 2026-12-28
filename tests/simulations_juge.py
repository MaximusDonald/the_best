"""V3.1-D : simulations du juge (docs/plan.md). Garde pour memoire : lit une table intermediaire de l'essai V3.1 bis
(periodes de jeu et notes de chaque moitie de saison), qui n'est pas dans le depot."""
import sys;sys.path.insert(0,'/tmp/ev')
import numpy as np,pandas as pd,time
from scipy import sparse
from scipy.sparse.linalg import splu
N=int(sys.argv[1]);V=['fin','cre','con','prog'];q=pd.read_pickle('/tmp/ev/periodes3.pkl');q=q[q.s<=2022].reset_index(drop=True)
n=len(q);w=q.duree.to_numpy()/90;pr=q.th.str[-1].astype(int).to_numpy();mc,mu=pd.factorize(q.match_id);nm=len(mu)
a,b=q.th+q.s.astype(str),q.ta+q.s.astype(str);k=pd.Index(pd.unique(pd.concat([a,b])));r=np.arange(n)
E=sparse.csr_matrix((np.r_[np.ones(n),-np.ones(n)],(np.r_[r,r],np.r_[k.get_indexer(a),k.get_indexer(b)])),shape=(n,len(k)))
e=q.ecart_avant.clip(-2,2);X=sparse.hstack([E,sparse.csr_matrix(np.column_stack([np.ones(n),e==-2,e==-1,e==1,e==2,q.avantage_num]).astype(float))]).tocsc()
W=sparse.diags(w);G=splu((X.T@W@X+1e-6*sparse.eye(X.shape[1])).tocsc());res=lambda Y:Y-X@G.solve(np.asarray(X.T@(w[:,None]*Y)))
C=sparse.csr_matrix((np.ones(n),(mc,r)),shape=(nm,n))
def t_(y,x):  # effet et incertitude du dernier regresseur, periodes d'un match regroupees
    xw=x*w[:,None];H=np.linalg.inv(x.T@xw);b=H@(xw.T@y);g=C@(xw*(y-x@b)[:,None]);se=np.sqrt(np.diag(H@(g.T@g)@H));return b,se
Z=res(q[['y']+V].to_numpy(float));y0,x0=Z[:,0],Z[:,1:];b0,s0=t_(y0,x0);print('reel :',dict(zip(V,(b0/s0).round(3))),'effet prog %.3f'%b0[3],flush=True)
# matrice joueur-saison x periode : signe
pl={};R,Co,Si=[],[],[]
for i,(s,H,A) in enumerate(zip(q.s,q.H,q.A)):
    for sg,eq in((1,H),(-1,A)):
        for p in eq:R.append(i);Co.append(pl.setdefault((s,p),len(pl)));Si.append(sg)
S=sparse.csr_matrix((Si,(R,Co)),shape=(n,len(pl)),dtype=float);A_=abs(S);NT=[]
for h in(0,1):
    d=sparse.diags((pr==1-h).astype(float));mn=np.asarray(A_.T@(d@q.duree.to_numpy(float)));NT.append((sparse.diags((pr==h).astype(float))@S@sparse.diags(90/(mn+900)),S.T@d@sparse.diags(w/11)))
note=lambda y:sum(U@(T@y) for U,T in NT)
rng=np.random.default_rng(2026);tA=[];t0=time.time()
for lot in range(0,N,50):
    Y=rng.normal(size=(n,50))*2.6/np.sqrt(w)[:,None]+rng.normal(0,.6,(nm,50))[mc];P=note(Y);ZY,ZP=res(Y),res(P)
    for j in range(50):b,s=t_(ZY[:,j],np.column_stack([x0[:,:3],ZP[:,j]]));tA.append(b[3]/s[3])
print('A',time.time()-t0,flush=True)
x3=x0[:,:3];b3,_=t_(y0,x3);fit=x3@b3;u=y0-fit;tB=[];pw={x:[] for x in(.15,.30,.45,.60)};cv={x:[] for x in pw}
for lot in range(0,N,50):
    Y=res(u[:,None]*rng.choice([-1.,1.],(nm,50))[mc])
    for j in range(50):
        b,s=t_(fit+Y[:,j],x0);tB.append(b[3]/s[3])
        for c in pw:b_,s_=t_(fit+Y[:,j]+c*x0[:,3],x0);pw[c].append(b_[3]/s_[3]);cv[c].append((b_[3]-c)/s_[3])
tA,tB=np.array(tA),np.array(tB);seuil={}
for nom,t in(('A',tA),('B',tB)):
    seuil[nom]=np.quantile(t,1-.02275);bt=[np.quantile(rng.choice(t,len(t)),1-.02275) for _ in range(500)];print(nom,'n',len(t),'moyenne %.3f ecart-type %.3f seuil %.3f [%.2f ; %.2f] | faux positifs a t>2 : %.1f %%, a t>2.72 : %.1f %%'%(t.mean(),t.std(),seuil[nom],*np.quantile(bt,[.025,.975]),100*(t>2).mean(),100*(t>2.72).mean()))
s=max(seuil.values());print('SEUIL %.3f ; progression t %.3f ->'%(s,b0[3]/s0[3]),'AU-DESSUS' if b0[3]/s0[3]>s else 'au-dessous');print('autres composantes au seuil :',dict(zip(V,(b0/s0>s))))
for c in pw:print('effet',c,'detecte %.0f %% (seuil retenu), %.0f %% (2,72) ; intervalle a 95 %% couvre %.1f %%'%(100*np.mean(np.array(pw[c])>s),100*np.mean(np.array(pw[c])>2.72),100*np.mean(np.abs(cv[c])<1.96)))
