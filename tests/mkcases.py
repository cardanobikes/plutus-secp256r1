import json
import sys; sys.path.insert(0,"model")
from model import verify, n
V=json.load(open("tests/vectors.json")); cases=[]; exp={}
def add(cid,qx,qy,h,r,s):
    pk=qx.to_bytes(32,"big")+qy.to_bytes(32,"big"); sig=r.to_bytes(32,"big")+s.to_bytes(32,"big")
    cases.append({"id":cid,"args":[{"bytes":pk.hex()},{"bytes":h.hex()},{"bytes":sig.hex()}]}); exp[cid]=verify(qx,qy,h,r,s)
for k,v in enumerate(V):
    h=bytes.fromhex(v["h"]); qx,qy,r,s=v["qx"],v["qy"],v["r"],v["s"]
    add(f"v{k}-ok",qx,qy,h,r,s); add(f"v{k}-highs",qx,qy,h,r,v["hs"])
    add(f"v{k}-bads",qx,qy,h,r,s^(1<<(k*7%250))); add(f"v{k}-badr",qx,qy,h,r^2,s)
    add(f"v{k}-badh",qx,qy,bytes([h[5]^8 if i==5 else c for i,c in enumerate(h)]),r,s)
    add(f"v{k}-badkey",qx,qy^1,h,r,s); add(f"v{k}-s0",qx,qy,h,r,0); add(f"v{k}-sN",qx,qy,h,r,n)
json.dump({"cases":cases},open("tests/cases.json","w")); json.dump(exp,open("tests/expect.json","w")); print(len(cases),"cases;",sum(exp.values()),"expected True")
