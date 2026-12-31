"""Lecture des images EXR (un ou plusieurs calques)."""
import OpenEXR, numpy as np
def lire(p):
    """dictionnaire {nom de calque: tableau HxWxC (float32)} pour un EXR simple ou multicalque"""
    f=OpenEXR.File(p,separate_channels=True); D={}
    for part in f.parts:
        for n,c in part.channels.items():
            b,_,k=n.rpartition('.'); D.setdefault(b or 'image',{})[k]=np.asarray(c.pixels,np.float32)
    R={}
    for b,ch in D.items():
        o=[k for k in ('R','G','B','A','X','Y','Z','V') if k in ch] or sorted(ch); R[b]=np.stack([ch[k] for k in o],-1)
    return R
if __name__=='__main__':
    import sys
    for k,v in lire(sys.argv[1]).items(): print(k,v.shape,v.min(),v.max())
