# P-256 ECDSA vectors from pycryptodome; includes high-s variants (WebAuthn/EIP-7951 accept any s in [1,n-1]).
import json, os
from Crypto.PublicKey import ECC
from Crypto.Signature import DSS
from Crypto.Hash import SHA256
n=0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
V=[]
for k in range(6):
    key=ECC.generate(curve="P-256"); pub=key.public_key()
    m=os.urandom(37*k); h=SHA256.new(m)
    sig=DSS.new(key,"fips-186-3").sign(h); r=int.from_bytes(sig[:32],"big"); s=int.from_bytes(sig[32:],"big")
    DSS.new(pub,"fips-186-3").verify(h,sig)
    q=pub.pointQ
    V.append({"qx":int(q.x),"qy":int(q.y),"h":h.digest().hex(),"r":r,"s":s,"hs":n-s})
json.dump(V,open("tests/vectors.json","w")); print(len(V),"vectors")
