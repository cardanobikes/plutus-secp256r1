import sys; sys.path.insert(0,"model")
from model import p,n,b,Gx,Gy
import sys
def B(x): return f"(builtin {x})"
def ap(f,*a):
    for x in a: f=f"[{f} {x}]"
    return f
def I(v): return f"(con integer {v})"
def lam(vs,body):
    for v in reversed(vs): body=f"(lam {v} {body})"
    return body
def let(v,e,body): return f"[(lam {v} {body}) {e}]"
def lets(pairs,body):
    for v,e in reversed(pairs): body=let(v,e,body)
    return body
def iff(c,t,f): return f"(case {c} {f} {t})"
FALSE="(con bool False)"
add=lambda a,c:ap(B("addInteger"),a,c); sub=lambda a,c:ap(B("subtractInteger"),a,c)
mul=lambda a,c:ap(B("multiplyInteger"),a,c)
md=lambda x:ap("modP",x)              # modP = \x -> modInteger x P  (hoisted lambda)
mn=lambda x:ap(B("modInteger"),x,"N")
lt=lambda a,c:ap(B("lessThanInteger"),a,c); eq=lambda a,c:ap(B("equalsInteger"),a,c)
sl=lambda s,l,x:ap(B("sliceByteString"),s,l,x)
bBE=lambda x:ap(B("byteStringToInteger"),"(con bool True)",x)
_c=[0]
def fresh(s): _c[0]+=1; return f"{s}{_c[0]}"
def dbl(X,Y,Z,k):
    d,g,be,a,X3,Z3,Y3=[fresh(t) for t in "d g be a X Z Y".split()]
    return lets([(d,md(mul(Z,Z))),(g,md(mul(Y,Y))),(be,md(mul(X,g))),
                 (a,md(mul(mul(I(3),sub(X,d)),add(X,d)))),
                 (X3,md(sub(mul(a,a),mul(I(8),be)))),
                 (Z3,md(sub(sub(mul(add(Y,Z),add(Y,Z)),g),d))),
                 (Y3,md(sub(mul(a,sub(mul(I(4),be),X3)),mul(I(8),mul(g,g)))))],k(X3,Y3,Z3))
def madd(X1,Y1,Z1,x2,y2,k):
    z,U2,S2,H,HH,I4,J,r,V,X3,Y3,Z3=[fresh(t) for t in "z U S H HH I J r V X Y Z".split()]
    return iff(eq(Z1,I(0)), k(x2,y2,I(1)),
       lets([(z,md(mul(Z1,Z1))),(U2,md(mul(x2,z))),(S2,md(mul(mul(y2,Z1),z))),(H,sub(U2,X1)),
             (HH,md(mul(H,H))),(I4,mul(I(4),HH)),(J,md(mul(H,I4))),(r,mul(I(2),sub(S2,Y1))),(V,md(mul(X1,I4))),
             (X3,md(sub(sub(mul(r,r),J),mul(I(2),V)))),
             (Y3,md(sub(mul(r,sub(V,X3)),mul(I(2),mul(Y1,J))))),
             (Z3,md(sub(sub(mul(add(Z1,H),add(Z1,H)),z),HH)))],k(X3,Y3,Z3)))
rec=lambda X,Y,Z: ap("self","self",sub("i",I(1)),X,Y,Z)
rb=lambda bs: ap(B("readBit"),bs,"i")
body_loop=iff(lt("i",I(0)), ap("fin","X","Y","Z"),
  dbl("X","Y","Z", lambda X1,Y1,Z1:
    iff(rb("U1"),
       iff(rb("U2"), madd(X1,Y1,Z1,"gqx","gqy",rec), madd(X1,Y1,Z1,I(Gx),I(Gy),rec)),
       iff(rb("U2"), madd(X1,Y1,Z1,"qx","qy",rec), rec(X1,Y1,Z1)))))
loop=lam(["self","i","X","Y","Z"],body_loop)
fin=lam(["X","Y","Z"], iff(eq("Z",I(0)),FALSE,
   let("zz",md(mul("Z","Z")),
     iff(eq(md(sub("X",mul("r","zz"))),I(0)),"(con bool True)",
        iff(lt(add("r","N"),"P"), eq(md(sub("X",mul(add("r","N"),"zz"))),I(0)), FALSE)))))
i2b32=lambda x: ap(B("integerToByteString"),"(con bool True)",I(32),x)
inv=lambda x,m: ap(B("expModInteger"),x,sub(m,I(2)),m)
main=lets([("P",I(p)),("N",I(n)),("modP",f"(lam x {ap(B('modInteger'),'x','P')})"),
  ("qx",bBE(sl(I(0),I(32),"pk"))),("qy",bBE(sl(I(32),I(32),"pk"))),
  ("r",bBE(sl(I(0),I(32),"sig"))),("s",bBE(sl(I(32),I(32),"sig"))),("e",bBE("h"))],
  iff(lt(I(0),"r"), iff(lt("r","N"), iff(lt(I(0),"s"), iff(lt("s","N"), iff(lt("qx","P"), iff(lt("qy","P"),
   iff(eq(md(sub(mul("qy","qy"),add(sub(mul(mul("qx","qx"),"qx"),mul(I(3),"qx")),I(b)))),I(0)),
    lets([("w",inv("s","N")),("U1",i2b32(mn(mul("e","w")))),("U2",i2b32(mn(mul("r","w"))))],
      madd(I(Gx),I(Gy),I(1),"qx","qy", lambda X,Y,Z:
        lets([("zi",inv(Z,"P")),("zi2",md(mul("zi","zi"))),("gqx",md(mul(X,"zi2"))),("gqy",md(mul(Y,md(mul("zi2","zi")))))],
          lets([("fin",fin),("L",loop)], ap("L","L",I(255),I(0),I(1),I(0)))))),
   FALSE),FALSE),FALSE),FALSE),FALSE),FALSE),FALSE))
body=lets([("pk",ap(B("unBData"),"pkd")),("h",ap(B("unBData"),"hd")),("sig",ap(B("unBData"),"sigd"))],
  iff(eq(ap(B("lengthOfByteString"),"pk"),I(64)), iff(eq(ap(B("lengthOfByteString"),"sig"),I(64)),
    iff(eq(ap(B("lengthOfByteString"),"h"),I(32)), main, FALSE), FALSE), FALSE))
open(sys.argv[1] if len(sys.argv)>1 else "onchain/p256_ecdsa_verify.uplc","w").write(f"(program 1.1.0 {lam(['pkd','hd','sigd'],body)})")
