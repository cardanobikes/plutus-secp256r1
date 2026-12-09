p=2**256-2**224+2**192+2**96-1; n=0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
b=0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
Gx=0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296; Gy=0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5
def dbl(X,Y,Z):
    d=Z*Z%p; g=Y*Y%p; be=X*g%p; a=3*(X-d)*(X+d)%p
    X3=(a*a-8*be)%p; Z3=((Y+Z)*(Y+Z)-g-d)%p; Y3=(a*(4*be-X3)-8*g*g)%p
    return X3,Y3,Z3
def madd(X1,Y1,Z1,x2,y2):
    if Z1==0: return x2,y2,1
    z=Z1*Z1%p; U2=x2*z%p; S2=y2*Z1*z%p; H=(U2-X1)%p; HH=H*H%p; I=4*HH%p; J=H*I%p; r=2*(S2-Y1)%p; V=X1*I%p
    X3=(r*r-J-2*V)%p; Y3=(r*(V-X3)-2*Y1*J)%p; Z3=((Z1+H)*(Z1+H)-z-HH)%p
    return X3,Y3,Z3
def verify(qx,qy,h,r,s):
    if not(0<r<n and 0<s<n and qx<p and qy<p): return False
    if (qy*qy-(qx**3-3*qx+b))%p: return False
    e=int.from_bytes(h,"big"); w=pow(s,n-2,n); u1=e*w%n; u2=r*w%n
    # G+Q affine (in-script: one Jacobian madd + one inversion); degenerate if Q==G or -G
    X,Y,Z=madd(Gx,Gy,1,qx,qy); zi=pow(Z,p-2,p); gq=(X*zi*zi%p, Y*zi*zi*zi%p)
    X,Y,Z=0,1,0
    for i in range(255,-1,-1):
        X,Y,Z=dbl(X,Y,Z); b1=u1>>i&1; b2=u2>>i&1
        if b1 and b2: X,Y,Z=madd(X,Y,Z,*gq)
        elif b1: X,Y,Z=madd(X,Y,Z,Gx,Gy)
        elif b2: X,Y,Z=madd(X,Y,Z,qx,qy)
    if Z==0: return False
    zz=Z*Z%p
    return (X-r*zz)%p==0 or (r+n<p and (X-(r+n)*zz)%p==0)
if __name__=="__main__":
    import json
    for v in json.load(open("vectors.json")):
        h=bytes.fromhex(v["h"])
        assert verify(v["qx"],v["qy"],h,v["r"],v["s"]) and verify(v["qx"],v["qy"],h,v["r"],v["hs"])
        assert not verify(v["qx"],v["qy"],h,v["r"],v["s"]^4) and not verify(v["qx"],v["qy"],bytes([h[0]^1])+h[1:],v["r"],v["s"])
    print("model ok: valid and high-s accepted, tampered rejected")
