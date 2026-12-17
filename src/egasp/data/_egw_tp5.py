"""内嵌混淆系数模块：EGW-TP5 乙二醇-水物性求值器。

本文件由离线构建脚本生成，仅包含内嵌系数数据与求值接口。
支持核心 4 物性 rho/mu/cp/k、总焓 h/总熵 s 与派生量 nu/alpha/pr/dh/ds。
系数以二进制混淆块内嵌，首次调用时解码一次并缓存；仅依赖 Python 标准库（若环境已安装 numpy，批量接口自动启用向量化加速）。
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
import struct
import threading
import zlib

__all__ = [
    "DERIVED_NAMES",
    "PROPERTIES",
    "PROPERTY_NAMES",
    "UNITS",
    "evaluate",
    "evaluate_all",
    "evaluate_all_many",
    "evaluate_checked",
    "evaluate_many",
]

_EMBED_DATASET = "egw.tp5"
_EMBED_VERSION = "0.1.15"
_KEY_PREFIX = "egw.tp5|0.1.15|embed-v1"
_DIGEST = "31e4d48556eec818d3bdd32c03e4f27c6edff969a472e46d7dcddd140e3e8f1c"
_PARTS = (
    b"%<pmOk%u~1rFc$)Mmg4D^|3aLBUPjue*$SDkB8;?vRdxxwbfh)Z2BF~gSDi~J)LgdfyIf%RyX;M%t;yD9d6$l`9x>Ch(|jqY>Wi(;t~*={#^hchQqXVbpxSo!%q^CB~c>wsAM}_d$wewG0(f9M;m`!s3V)#0WOg0F|4>Vaq<*1yHc~wp>ynjF=}Xqm13WxFwG0E1%Ch3EDkoslEuSN7!-7K;n&n%5mz`bXPSpx;<yruicOndhC><aDr@eNFx(o=(2c|6xz?ACA0<<xXDVxin*9_%s2}f<P}`qFI)SSFSgXuD^is)+d?Rc!!O-<cy-S&H<McPh#XWBFcvC^yis8M3^6z;lZa5h?hOaTK0BGYC6LeHBvGl#+T3E~CstQv;jbk$pk8BHBg8-<S+t_XAG{b^(q`mh&>o9hTXkQ6$OZ9Vxys}~?s1+d;^sg%~7uy=Pl2yejr>F8&nbF@KQ)+KvgUk{$&^gE+9tI|SqTtX-&kU!w^D7ODKfWpkR8}$>e~M_7o(zGDLyWguq5kiD5j{d)5c+Ti3EYFrp@&lG>p{fgK%QkJ#+Dc8B@t_;ONy}(Zr(f+8kKA|e%swEAfuSSXJ$UOZOA@W=f*|0uiE$zhafAmkYt<wRl4)<S>GCMbd@0&NRsa)c2-2pM9O~VM@Ltv2}XKvt2UjtP4<gf8(6?>f9d(2#V6O{#UyYQBJxkCp#8=E#cX5knWVoM&)`5V%)zomcNFGeCwG)5>K~Q)&qL-ipY)zL-f^jw@Dt*`5$Iu3z#>3y{jsernCL3eUZF&#^Rrk4HOWm>?oEdCDwaX+&{lN=QZ>_cc2-R4VtTU6VTI>DP2?q7&wnaz=h-4gviX=hbb9^ui=lS4@&O6krUSo19p1nl{%*XgY#ds7Z+Ba(oD*oT*WyloV85|bzJLqW5QZsYRG6ek;0gz%l}G4&6`^+i*8(isB4#MLo1509Rq@N3>2cPs<%Zt$e#QMzQ{$ez{$2|Ll?IapSf~Uhc*+kQ%lr9jOoOdIXNEd_CP&njyz}{&(P)JP-uC5)QLNOND^>kspZmA6Y-a?&C^a`9vA|r}<x8Ia2TspFd6&B*TZNaVRQEzpo1^!YsyBWgT4cSdV7p9p4b~4fx@qPzbS^M(h8j0F?aRb9Aj!@t6l6wxwa7sZ4oFm_bJYIXc3srUI&e@5aAiz2|HFNNTOmIu0KN^z72FmGyqeE%$RH(XeQQ2yXqUs4S?$W7O1j@(!|-STCsdE0!383$V(EnlGPK`W!|K0av^MZvPDV`b$HXY$tqSJ|w4D!~F!8K#PtVet@=8RN=;)tAB}m*cCW7Qg;S)RW(mAc)pa8oAU_rtvQb}TLcPe_!`|0Mh8db@<=2^$DaDbC}7lM*DWQ4+cv26|qvYGp;J_6T!U|bXifhi3lL)|+`s(4~PviD|6e$-^m$narxYXLxB*E}S49hCf4sAWKmG4QeEEPq=8R~I5bxHnyR#gn&_Dx!fs>^)mM^8ARc-_+tBamnfxY<m0u4gz{sJfkLlPnntNK_P4nq`)QTNu$e#gdXg%Ynizc5Zs?_HW&NJZVX;TWyQ2<6wZPg9(<#YFo1!)Vmu`V&wbaX#|%-kr&&5WEgudtjM`P!qVcGXknV%mro<fG4LXKU2L`3$(w`@pmCCAIFl4fye85v@&FvD<qiNO1LSy7Yqx*a~F5SlR28knbZMd>=NE1SaJnqm1IR-jdk=NoHF3m<|kM7R7LKWtY&5z?lhiZ==eUH5m=VLx8Gdx3QkY=>d{uSDHmHO1-n#L;0P~fy58qTdTp8`2R>2@1fheiA$BYhXe@$6`tN*m`GyJF)V^4&)aynuoP%mkJR8b7)Rk<AE@f|vs)A8x`-*G|?N9G~BS4NonWYJ?#z#Haxhf-9oAk*>)B",
    b"yDxmn-1c8Li7Wb(MHzZV6|D%q(%3WQBuLZrLm}L|EINIvcPl_j9Jd_X;=63ewVP747~vSE$0hM@+g|eq^b?^>)_2Zsc#xqf&|NimlkpMBB~4ZnQIIs**yStOAqVq7(7ItShW+K6W}rjdpQz^tVm&ZwfK0ny%y2SzL*d8PsMhujyw(Cz%etefWKLwNuFgIkogF2qLGuQ6`&mu<bF|x7o4b?Dp?Y047Bi94*I=eMgRx~YXr#x&tyO|$n>0WR+R>QiU={Rq%_S#y&`x>d^D%j?-^O|CNgT8@K3k=KQ}>5-yr&vJ;_;{WsLo;C%`&|6{2VF0EB@}J|G#L{bVkKkU+cHhZ6e9`&9xCI;`CY^z*8^#VsJBMdD8yl6&W|h<;;~^o9%ADcFS6<{0CrA-fuk~^r#L~HeZ54S_O>!2;_J9v}4#&!FYZCCXS3qt;q`3tcmAsI4|mvurlO+Mw*La1D*f^$jV<W6|#mZ%uNI%Sq#P2Z@H-+!GVFuHJPo&067UV6|_RxAKR=65qAyV0qtZt9_gv4aA;D%d*Y<UG$c#_t*H##0aW21v*XpS>nh5CxY|QxeWojOb+)LV7rq)3nYLTL76?-C4ZLQ~)gF7hKD~%F(!tw#c=NPOCHO%8!bWF?D>(%>tFlRX#m)%Rpx}S2CJ#3nouElIZU`6gMe9o`%0L`6m+Uxni-q!la_6%?g0AN`m?UG&S(tAW+9Z>P_w`k?B`cQw+VIcHy|g(J9vXHtOK;MO2gz9W?KB-(gJ$Ol`%!LYLBd`RE7t}Seq98mCCv!x*YR7IS@_wJtoUrdtU}8F;86@BkUDhLYdHt0gL(kynH24l36exxV<CJnx-@}doZVv|>fcU3l5JM0*jn&_bjeu<I8D(5*{T}VK%qd3IQLz#MdDUsv(UK087DS0dNt0*^?x0dG_28h`OZ`sYAVl~1@A5?o8UZo9=BI&m%loYH}QE}HR&VK(I>rPbecLwOmQRaX+mPaDKyeSJgn)yo;g$Qy40})wx$<fagcFVA!j}@nUE26*h|srQLfZ7x-a{T+9+yPSaS#b6aBch>(v*}@ms|waTSOL(V0!4wQA|+09h#H&FQ)%x`<cQTl{I+Z$NWoU1MUvMN-IiqI|;p!1L}&rprAUm3O)BxUF|L(t09vv19YMFL1E*(t-6QS*pU-UY>j$fYmiD%M5ux3qR<{;8B4bm7nHA-6eOkZX=U*#a%z;H2y^&E@Z`x$FDc1Bsl{&f&!G|!!<5kwUQ;w#NXm>D8>#FpGx)0z*&ja|6n-9j)Fu4$rqC>iaTG__R&Qm4$$N_v#p?Uu3BBM_p7q9&_hprh60c|ap~`437*wJvJtMINVmxoJ59&+ayk-eSif_ivFhy{nkHpe<${M_MVDGWhoiVp@JGY0`g58tocHk<8L7#MR(iLnboA@v<-30-x!fl!F^AMXZ#K74*=g3N?=f^Z9O{y7A5c(%h1z|aLAgTr%HU@Fr~R=&sMK+!H-$LLO(N%E>yd1;eglEqEy(nQ*}?HIBBS51X4;NAGJN2BfkU#hLZ8qpJI0H9IDtabNKsv+8cVogj@@LXiEv`|M~i>AXRxQuV~4u9QRR*tuF;MF)!EUf1J#}BTmmA{bM<9Z<}~QeU{h12q`H2gK+Az|sCn<hh+7OAql=}c)LL39^Jj7{4J&DUB=$6lx?Pq{I|hHGB^hQTdv`mNkFwHEVCkpG&C=#Ghe{joCD+p5&SKd0Ez{U2q-{!O1@E`q4eNSoc{<2s0DL3!7(&s=nj=7!lGtf9D_n%Y-EEx*Z<CXLKvIeu<^H6*LnbCl1pW&yuK316U~dE;Gjz9Ar3d~_87^!CeaZSRn$|f9akO^2+Nr4!I>E0LfV#Wwt!jg42s=$o4HL+~@bICqb=YUhL_6)4",
    b"DWY&F<~OrqD!*Pt_6t7qnolvZ7dwvP2pzTOXDIv9ZMc0D^}Wc67FQ?x%2L@Iz;{@1^g6G^KJ7w%mnztCTiRhYc>e9g>t;prbU<h}dmBVMCb~Kd$CLl(FtFpJN#10i=hs=~BqqO@7Cs3y3Th0?u5_ASri1LS`X@6XA+wABDb9(s^XHGB41sAZa;G8!Yf0W(BzS8r1UDSz0WHE-qIUC&@N0VC$ax*#5F~~U#Na??`K;dk43aHkmSS>?D6!{?pJyo#{YCtW4erdRy`Av#8)CzeLi;2NY8Jf773(H1hky_<=Spql8}q?Ag7kqvDJn@r!pp_meZzRlF8Oeg@qvgH`n51vRfkQrKH%`@5rb&DPzU8Ng>XZHbA`UF(`-9X!}9e)6(lUvrJ9#aV^AdG7bB%MxeGeoK8N<jx!i7d)bH3yjwfPb5v9|ZZmdF@Qj$%g$y(GKGS6tNf{gu(Kb`9{Mlx;QgH7#s!JjxaE?c^t7ZK}OFpP5!YBJ<|3`-=2#BY?+sCdenp@GB_kQ7aV!gYT-1gm>=VWjx0y9uegso&o411iYrI%J8?pNEdJTRNs|?z5umG?9o-UhY`F5#pP&+QFh8%}q+vNx^f&Bw!g;h%6I6A`1$iwj-O>zQAYw9DjL}^(h}Uo)Qe<;R>UTJc&@=EXb$GKbVmty1$Ro38mck7l83}7gP-MZg#hIL1@^;NTdzRtOl)?`QRqN=;nBg-ogrHiZEfQGh-VHp*}O=qQH4ppi2wkN)!-D1<Lngq67!ZDd^$JGM@6r>RZAN&X9VT2+@jpHHc|<xVFyX0*9~s%)tz_x<K4=@ni1M4n+d=w-sId!9Nu@D~1V%Qp7#(N%5A@4?B$Xj{Khb{zdW3fbJ$2RTO&)$hDVsxa|CMf-=^NJ{Tdr0((H*I!%)(gFEX%Zc|Ao=i~bR<--VPNdjKZ6>s(M%K>K%F^Ep4*N$N+h+F}QIc{pcFGUHb-hPK`5W~rvIrC0>=D$_kmzEzwMvjak?wTpOSr@X&O6aG{(MPjDjV-Z;$t<7+ear~?ycqJIk831dso1{v4vNJ&>gUUY7P<XCuUhG)*2h_(*BAV@KEYjIrZ;?`I#p_;%)i1*ra#OE*OW%6TWXB1#saShbWW?>o+h1P;rFn=(%u~TpFsFH(;URtenlo}S$22ca*5x++=dnUls_VwC|}0n|IKBB?AjK>0g!V8hiMNn@}{cGTAq9Y%^H8Q4yR-pjcJbtjTki*!-$)C%?_7J4z+2_K!(t4M8|d8EG$7Hm_I7Z(Wu5U+dBlGW6aQ59&JS<VYJj^-^j+OS;m?IZ?hnRD!s2>1nbJ|f!u3(cnM#>efP-Xh0@c60*y^T6FQvGVM;aiS)p<#D9-t<Re0*Bl#!^P@P1qWS?Dg;j*8Y<kOql)j2FfwfCq0OLBjRbDXdapxJRb8x~8MX7x^@G)qbqM3u`0cixu7be0b)>yV^Equ}UIso_O9|DDGE+0_*6kh9isDHy1HnBI4kr0i02ljfW^uvo}`T(teSexfB|{SYkwHL=W+l3<*e-Ii8R0EDHyV=L-u}z>gdPqpqY`v1Avg*Gf=xhIu7cyl`?WOmpj9`cnTo=o7qBf*qgiC27<qpAJD2rbzF+rucHe^~u<fG)Xs+Q*gEN9nd)wN!@D|!_Sv>r?FMvZaOsi8sy)fZQ9tVc{l!F;y{n#^+w$p-j_x!IGe>73FLs~R@raw=1+`jZwO7&+GK~V%Cp5lKQ4%IrN3z{AA*>l_Bg31G;6yzOPgrMVM@Vj4nPDX--`%&;;W4FSb?n)xl+t1UFYO@_+5Q-dxZV8Y&~&VD)*()uqSUY87nx7uADkUcKNDvOf|@}+$U^spygMV-)hH>RMC1tk5KZrw29+)#lqDS1CmAmk5z9$puIo}5#AvR",
    b"_}NtilQTR`kkMog$l~cCWfvFoE?=e?a{j_t8deB@n-vStaR`BXXNL|eHxR_4Pf|P!#PTHI28MX+@cY*H;K%+qwFejC$H6e%K~zCBu2IAsBE>2?L01~?0+`SohQI5vvJzNdE^R3ksZY&cS3m>hex788%3>^>A)B}oq@$k6NdL5&hPP}yK0?CsOuVqTh#9IYFWw-Db^kR}Ssg$I?q@aCCg8No8`5|IzSXO~e5f=^5ZDs0u>T+F0;t3p<E=C)uKMKIXPG-f#KvB4QW>VF3u@vo;8<g;(fv=7BEH4WiQsdfptsYp7*yqfwq&E5J6InjAd(=->;e1~sF{~y<E*{~APt9EQBy;>lY86}G2yfj+gI<O5)sx(2CY3v`R%y-?N^dkkEV<A3Qluzw_j@g2ifKl{9-4I)nj%*fFx-eMVKs;Hr;05$s46wk;R7A3KKD>@P}ZdZ)`mEx}KRd2w*U6neGX)f4ePsOkT~sL$>zxwGI?~TZ;7QtJ@f5h<qQEF<o=5z8<s7!dfuEd`}q^zx1_!{L$C)ApK!Z$Dy2rWPJWfdd6J<!k=Lkj`t`=-RHdsUl)Kj&Z<Z-1a%Cp&^%T#nNq+NP0DH;Q*y<qYB9O?1l}wgch(}+0jkgjemQ*j1=61PrZ2B6E=!4GR95G4)~3Qlkgs*(=b@&bk(Xu7$h?o7vA1cJO`DVS4tV;0Cl-?%P;;A=4|z=(GN<4bi9*YQsAjE-g%Y*w{f0(OF)Xb$RAJ@{%Qb#}<4dskpQ%D(KWNcDnbS29_MV$KOxS+*k%+G+HkfK~`C4ym4(Wl&Nf?Ngh=f&77^^@x?>*gLU#eABh-XmH^zp%@YG4@tIcA}*AU&L`08;$Cfzds+^<bQ|-*4X7Xs(UC%Q_OabA83%u^QtHo|#AUa%t&S<M|Pl$_^M_kjyQEh@Y@AE7m~H0nl)2AcgM!Gnyl{jfTMt6Go!NQH|tlq1(ef`C$aw-b~VZ*l|zTnAl8h-PDG-VdJrGQbKHt-cpEiAu}M-1bp0NSF9a4^F#g?6k2<dhXtbmPxeGmgN9nv+`%#}LY2~2y^GNXfs~K<cEjL0@HWIS;Ms($L_6?!th)gWbZ^5nIqLSTTm-a$u!wC9+*--S2xliMTPd_srhmxZBTD|Yqf)y31Lh%kXP00HeZm|eH<Ah9InT|S=DQh@f~mVkWJ(VX39+%AVVApQmRhV!uO*!l)`lQ(l{3g0gSa{2yPP`Pd)}88xLA59C-Ap|`K6a^S`(5P8Uu8Qo*h>&21ri<b~RB-85(7nFYaTHFlrFF0@Z$m37?X4fmhO4CF$2#-DxzVF|*A9WL94V3Hbivx%Ao)j~DeC-2H3{ryniBjFyFe7NwOtYk6o~w_;RP<nf?!^O2H*8}<6mXx7CE&pU_dj%F^i(hoaTK8wbkbga!q==Ewp+~z^T#1QShAVe)6eHrugKMDIkz3UH11I3fb3DeI?j7}!Wdyw3~&+;k{8Mp2gDzi1eljhb%_8KHU2|lA|Ud$$Y4)~MC76Xb0MyC%AlzGQ|x~r9!K$Qy<nUIB>5mH+<vQhMk+fNM|@s7qQcrkz0yrvAScD9CRMQN%N#3F%J!$nys*b83PyDQ2xGeE+)jZrML!8Lh>vs0?49o5XtY*DazOWoPr(|$_;+Ol?%RK(YqP)hHH;OU2W!MYHc#pgbc^i>4cVm<*91sA%v|IFPR$}}xD3z~Dp)ntQ{{__k`Wz$&*Dp=8rNbn!;o0_S&sb3@=6rw^kll|LLP4<moZ#d@{T`VYYLp{FQE0)<IniMsL@Aas9co%{q3ya?J>FOuxCE7_<rY7N085ryFZjXxcmZBjQ+Q)Bh;?l9F(iVq^HhIz!45Pz6Yrb+WfIi(|zGfeIK^W0eSOGdLr-voNVelJ>kIqcW&sDkN",
)


def _keystream_xor(data: bytes, idx: int) -> bytes:
    seed = hashlib.sha256(_KEY_PREFIX.encode("utf-8") + idx.to_bytes(2, "little")).digest()
    out = bytearray(len(data))
    pos = 0
    counter = 0
    while pos < len(data):
        block = hashlib.sha256(seed + counter.to_bytes(4, "little")).digest()
        for j in range(min(32, len(data) - pos)):
            out[pos + j] = data[pos + j] ^ block[j]
        pos += 32
        counter += 1
    return bytes(out)


def _permutation(n: int, seed: str) -> list[int]:
    base = hashlib.sha256(seed.encode("utf-8")).digest()
    keys = [(hashlib.sha256(base + i.to_bytes(4, "little")).digest(), i) for i in range(n)]
    keys.sort()
    return [i for _key, i in keys]


def _word_mask(seed: str, k: int) -> int:
    digest = hashlib.sha256(seed.encode("utf-8") + k.to_bytes(4, "little")).digest()
    return int.from_bytes(digest[:8], "little")


def _decode_embedded() -> dict:
    raw = b"".join(_keystream_xor(base64.b85decode(part), idx) for idx, part in enumerate(_PARTS))
    container = zlib.decompress(raw)
    if hashlib.sha256(container).hexdigest() != _DIGEST:
        raise RuntimeError("embedded model integrity check failed")
    if container[:8] != b"EGWEMB01":
        raise RuntimeError("embedded model header mismatch")
    meta_len = struct.unpack_from("<I", container, 8)[0]
    meta = json.loads(container[12 : 12 + meta_len].decode("utf-8"))
    coef_data = container[12 + meta_len :]
    pos = 0
    for prop, spec in meta["properties"].items():
        n = struct.unpack_from("<I", coef_data, pos)[0]
        pos += 4
        block = coef_data[pos : pos + n * 8]
        pos += n * 8
        order = _permutation(n, f"{_EMBED_DATASET}|{_EMBED_VERSION}|{prop}|perm")
        mask_seed = f"{_EMBED_DATASET}|{_EMBED_VERSION}|{prop}|mask"
        values = [0.0] * n
        for k in range(n):
            word = int.from_bytes(block[k * 8 : (k + 1) * 8], "little") ^ _word_mask(mask_seed, k)
            values[order[k]] = struct.unpack("<d", word.to_bytes(8, "little"))[0]
        spec["coefficients"] = values
    if pos != len(coef_data):
        raise RuntimeError("embedded model trailing bytes")
    return meta


_EMBED_LOCK = threading.Lock()
_EMBED_CACHE: dict | None = None


def _load_embedded() -> dict:
    global _EMBED_CACHE
    if _EMBED_CACHE is None:
        with _EMBED_LOCK:
            if _EMBED_CACHE is None:
                _EMBED_CACHE = _decode_embedded()
    return _EMBED_CACHE


def _require_property(prop: str) -> None:
    if prop not in PROPERTIES:
        raise KeyError(f"unknown property {prop!r}; expected {list(PROPERTIES)}")


try:
    import numpy as _np
except Exception:  # numpy 可选；缺失时批量接口退化为纯 Python 循环
    _np = None


def _cheb_basis_np(x, n):
    basis = [_np.ones_like(x)]
    if n >= 1:
        basis.append(x)
    for _ in range(2, n + 1):
        basis.append(2.0 * x * basis[-1] - basis[-2])
    return _np.stack(basis, axis=0)


def _pow_basis_np(x, n):
    basis = [_np.ones_like(x)]
    for _ in range(n):
        basis.append(basis[-1] * x)
    return _np.stack(basis, axis=0)


def _eval_spec_np(spec, w, t_c):
    kind = spec.get("kind")
    dw = int(spec["degree_w"])
    dt = int(spec["degree_t"])
    coef = _np.asarray(spec["coefficients"], dtype=float).reshape(dw + 1, dt + 1)
    with _np.errstate(all="ignore"):
        if kind in ("cheb_linear", "cheb_log", "global_cheb"):
            x = 2.0 * w - 1.0
            y = 2.0 * (t_c + 50.0) / 175.0 - 1.0
            tx = _cheb_basis_np(x, dw)
            ty = _cheb_basis_np(y, dt)
            z = _np.einsum("ij,in,jn->n", coef, tx, ty)
            if kind in ("cheb_log", "global_cheb"):
                return _np.exp(z)
            return z
        if kind == "log_cheb_reciprocal":
            x = 2.0 * w - 1.0
            tx = _cheb_basis_np(x, dw)
            t_min = float(spec.get("t_min_c", -50.0))
            t_max = float(spec.get("t_max_c", 125.0))
            cold = 1.0 / (t_min + 273.15)
            hot = 1.0 / (t_max + 273.15)
            kelvin = _np.maximum(t_c + 273.15, 1e-6)
            y = 2.0 * (1.0 / kelvin - hot) / (cold - hot) - 1.0
            ty = _cheb_basis_np(y, dt)
            z = _np.einsum("ij,in,jn->n", coef, tx, ty)
            return _np.exp(z)
        if kind == "global":
            x = w
            y = (t_c + 50.0) / 175.0
            tx = _pow_basis_np(x, dw)
            ty = _pow_basis_np(y, dt)
            z = _np.einsum("ij,in,jn->n", coef, tx, ty)
            transform = spec.get("transform")
            if transform in (None, "identity"):
                return z
            if transform == "log":
                return _np.exp(z)
            raise ValueError(f"unsupported transform {transform!r} for kind {kind!r}")
    raise ValueError(f"unsupported property kind: {kind!r}")


CORE = ("rho", "mu", "cp", "k")
TOTAL_THERMO = ("h", "s")
DERIVED = ("nu", "alpha", "pr", "dh", "ds")
PROPERTIES = CORE + TOTAL_THERMO + DERIVED
# 环境基准参考温度（与 内嵌模型元数据 h_reference_c / s_reference_c 对齐）。
T0_C = 25.0
UNITS = {
    "rho": "kg/m3",
    "mu": "Pa*s",
    "cp": "J/(kg*K)",
    "k": "W/(m*K)",
    "h": "J/kg (total enthalpy, T0=25 C reference)",
    "s": "J/(kg*K) (total entropy, T0=25 C reference)",
    "nu": "m2/s",
    "alpha": "m2/s",
    "pr": "-",
    "dh": "J/kg (sensible enthalpy increment relative to T0=25 C)",
    "ds": "J/(kg*K) (sensible entropy increment relative to T0=25 C)",
}


class DomainError(ValueError):
    """工况超出模型适用域或跨越相界。"""


PROPERTY_NAMES = CORE + TOTAL_THERMO
DERIVED_NAMES = ("nu", "alpha", "pr", "dh", "ds")


UNITS.setdefault("dh", "J/kg (sensible enthalpy increment relative to T0=25 C)")
UNITS.setdefault("ds", "J/(kg*K) (sensible entropy increment relative to T0=25 C)")


def poly(coef: list[float], dw: int, dt: int, w: float, t_c: float) -> float:
    x = w
    y = (t_c + 50.0) / 175.0
    total = 0.0
    index = 0
    for i in range(dw + 1):
        for j in range(dt + 1):
            total += coef[index] * (x**i) * (y**j)
            index += 1
    if index != len(coef):
        raise ValueError(f"coefficient count {len(coef)} != {index}")
    return total


def cheb_t(x: float, n: int) -> list[float]:
    out = [1.0]
    if n == 0:
        return out
    out.append(x)
    for _i in range(2, n + 1):
        out.append(2.0 * x * out[-1] - out[-2])
    return out


def cheb_tensor(coef: list[float], dw: int, dt: int, w: float, t_c: float) -> float:
    tx = cheb_t(2.0 * w - 1.0, dw)
    ty = cheb_t(2.0 * (t_c + 50.0) / 175.0 - 1.0, dt)
    total = 0.0
    index = 0
    for i in range(dw + 1):
        for j in range(dt + 1):
            total += coef[index] * tx[i] * ty[j]
            index += 1
    if index != len(coef):
        raise ValueError(f"coefficient count {len(coef)} != {index}")
    return total


def cheb_tensor_recip(
    coef: list[float],
    dw: int,
    dt: int,
    w: float,
    t_c: float,
    t_min_c: float = -50.0,
    t_max_c: float = 125.0,
) -> float:
    """Chebyshev tensor in w and 1/(T+273.15), matching r5_fit.cheb_design."""
    tx = cheb_t(2.0 * w - 1.0, dw)
    cold = 1.0 / (t_min_c + 273.15)
    hot = 1.0 / (t_max_c + 273.15)
    y = 2.0 * (1.0 / (t_c + 273.15) - hot) / (cold - hot) - 1.0
    ty = cheb_t(y, dt)
    total = 0.0
    index = 0
    for i in range(dw + 1):
        for j in range(dt + 1):
            total += coef[index] * tx[i] * ty[j]
            index += 1
    if index != len(coef):
        raise ValueError(f"coefficient count {len(coef)} != {index}")
    return total


def _evaluate_spec(spec: dict, w: float, t_c: float) -> float:
    """按 内嵌模型元数据 的单个物性 spec 求值；不做域/相态检查。

    保留这个低层接口，供批量适配器复用；对外请用 evaluate_checked()。
    """
    kind = spec.get("kind")
    if kind == "log_cheb_reciprocal":
        return math.exp(
            cheb_tensor_recip(
                spec["coefficients"],
                int(spec["degree_w"]),
                int(spec["degree_t"]),
                w,
                t_c,
                float(spec.get("t_min_c", -50.0)),
                float(spec.get("t_max_c", 125.0)),
            )
        )
    if kind == "global_cheb":
        return math.exp(
            cheb_tensor(
                spec["coefficients"],
                int(spec["degree_w"]),
                int(spec["degree_t"]),
                w,
                t_c,
            )
        )
    if kind == "cheb_log":
        return math.exp(
            cheb_tensor(
                spec["coefficients"],
                int(spec["degree_w"]),
                int(spec["degree_t"]),
                w,
                t_c,
            )
        )
    if kind == "cheb_linear":
        return cheb_tensor(
            spec["coefficients"],
            int(spec["degree_w"]),
            int(spec["degree_t"]),
            w,
            t_c,
        )
    if kind == "global":
        z = poly(spec["coefficients"], int(spec["degree_w"]), int(spec["degree_t"]), w, t_c)
        transform = spec.get("transform")
        if transform in (None, "identity"):
            return z
        if transform == "log":
            return math.exp(z)
        raise ValueError(f"unsupported transform {transform!r} for kind {kind!r}")
    raise ValueError(f"unsupported property kind: {kind!r}")


def _interp(x: float, xs: list[float], ys: list[float]) -> float:
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            ratio = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + ratio * (ys[i] - ys[i - 1])
    return ys[-1]


def phase_status(model: dict, w: float, t_c: float) -> str:
    """返回 outside_domain / phase_invalid / single_phase。"""
    if not (0.0 <= w <= 1.0) or not (-50.0 <= t_c <= 125.0):
        return "outside_domain"
    surface = model.get("phase_surface") or {}
    mass_pct = w * 100.0
    freezing = _interp(mass_pct, surface["mass_pct"], surface["freezing_c"])
    boiling = _interp(mass_pct, surface["mass_pct"], surface["boiling_c"])
    if t_c < freezing - 1e-9 or t_c > boiling + 1e-9:
        return "phase_invalid"
    return "single_phase"


def _check_domain(prop: str, w: float, t_c: float, model: dict, allow_extrapolation: bool) -> str:
    if prop not in PROPERTIES:
        raise DomainError(f"不支持物性 {prop!r}，可选 {', '.join(PROPERTIES)}")
    if not all(math.isfinite(v) for v in (w, t_c)):
        raise DomainError("浓度和温度必须是有限数")
    if not 0.0 <= w <= 1.0:
        raise DomainError(f"质量分数 {w} 超出 [0,1]")
    if not -50.0 <= t_c <= 125.0:
        raise DomainError(f"温度 {t_c} °C 超出模型网格 [-50,125]")
    status = phase_status(model, w, t_c)
    if status == "outside_domain":
        raise DomainError(f"工况 w={w}, T={t_c} °C 超出模型域")
    if status == "phase_invalid" and not allow_extrapolation:
        raise DomainError(f"工况 w={w}, T={t_c} °C 不是单相液态；如确需外推，请显式使用 allow_extrapolation=True")
    return status


def _trapezoid_cp(model: dict, w: float, t_c: float) -> tuple[float, float]:
    """从 T0=25 °C 到 t_c 在 1 °C 网格上梯形积分 cp；返回 (dh J/kg, ds J/(kg*K))。

    以 T0 为参考点的显热增量：dh = ∫ cp dT，ds = ∫ cp/T_K dT；
    低于 T0 段取负面积。末端非整数温度按部分区间梯形，cp 由模型在该点直接求值。
    注意：这里只返回显热增量，不含绝对基准 h0/s0 与校正项；总焓/总熵请用 h/s。
    """
    if t_c == T0_C:
        return 0.0, 0.0
    if t_c > T0_C:
        a, b = T0_C, t_c
    else:
        a, b = t_c, T0_C
    inner = [float(k) for k in range(math.floor(a) + 1, math.floor(b) + 1) if a < k < b]
    nodes = [a, *inner, b]
    cp_nodes = [_evaluate_spec(model["properties"]["cp"], w, t) for t in nodes]
    dh = 0.0
    ds = 0.0
    for i in range(1, len(nodes)):
        t_prev, t_cur = nodes[i - 1], nodes[i]
        dt = t_cur - t_prev
        dh += 0.5 * (cp_nodes[i - 1] + cp_nodes[i]) * dt
        ds += 0.5 * (cp_nodes[i - 1] / (t_prev + 273.15) + cp_nodes[i] / (t_cur + 273.15)) * dt
    if t_c > T0_C:
        return dh, ds
    return -dh, -ds


def _evaluate_checked_impl(
    prop: str,
    w: float,
    t_c: float,
    model: dict | None = None,
    allow_extrapolation: bool = False,
) -> float:
    """带域/相态检查的 11 物性入口（核心 4 + h/s + nu/alpha/pr/dh/ds）。"""
    model = model or _load_embedded()
    _check_domain(prop, w, t_c, model, allow_extrapolation)
    if prop in CORE or prop in TOTAL_THERMO:
        return float(_evaluate_spec(model["properties"][prop], w, t_c))
    core = {name: float(_evaluate_spec(model["properties"][name], w, t_c)) for name in CORE}
    if prop == "nu":
        return core["mu"] / core["rho"]
    if prop == "alpha":
        return core["k"] / (core["rho"] * core["cp"])
    if prop == "pr":
        return core["cp"] * core["mu"] / core["k"]
    if prop in {"dh", "ds"}:
        dh, ds = _trapezoid_cp(model, w, t_c)
        return dh if prop == "dh" else ds
    raise DomainError(f"物性 {prop} 未实现")


def _evaluate_all_impl(
    w: float,
    t_c: float,
    model: dict | None = None,
    allow_extrapolation: bool = False,
) -> dict[str, float | str]:
    """一次返回核心/派生量与 phase_status，便于批量/表格调用。"""
    model = model or _load_embedded()
    status = _check_domain("rho", w, t_c, model, allow_extrapolation)
    values: dict[str, float | str] = {"phase_status": status}
    for prop in CORE + TOTAL_THERMO:
        values[prop] = float(_evaluate_spec(model["properties"][prop], w, t_c))
    values["nu"] = values["mu"] / values["rho"]  # type: ignore[operator]
    values["alpha"] = values["k"] / (values["rho"] * values["cp"])  # type: ignore[operator]
    values["pr"] = values["cp"] * values["mu"] / values["k"]  # type: ignore[operator]
    dh, ds = _trapezoid_cp(model, w, t_c)
    values["dh"] = dh
    values["ds"] = ds
    return values


def evaluate(prop, w, t_c):
    """统一物性入口：域外/相态无效返回 NaN。"""
    _require_property(prop)
    try:
        return _evaluate_checked_impl(prop, w, t_c, _load_embedded(), False)
    except DomainError:
        return float("nan")


def evaluate_checked(prop, w, t_c):
    """统一严格入口：域外/相态无效抛出 ValueError。"""
    _require_property(prop)
    return _evaluate_checked_impl(prop, w, t_c, _load_embedded(), False)


def evaluate_all(w, t_c):
    """统一批量入口：返回六物性 + nu/alpha/pr/dh/ds + phase_status。"""
    return _evaluate_all_impl(w, t_c, _load_embedded(), False)


def _derive_numeric(values):
    rho, mu, cp, k = values["rho"], values["mu"], values["cp"], values["k"]
    if all(math.isfinite(x) and x > 0 for x in (rho, cp, k)) and math.isfinite(mu):
        return mu / rho, k / (rho * cp), cp * mu / k
    return float("nan"), float("nan"), float("nan")


def _valid_mask_np(model, prop, w, t):
    del prop
    w = _np.asarray(w, dtype=float)
    t = _np.asarray(t, dtype=float)
    basic = _np.isfinite(w) & _np.isfinite(t) & (w >= 0.0) & (w <= 1.0) & (t >= -50.0) & (t <= 125.0)
    surface = model.get("phase_surface") or {}
    mass_pct = _np.asarray(surface["mass_pct"], dtype=float)
    freezing = _np.asarray(surface["freezing_c"], dtype=float)
    boiling = _np.asarray(surface["boiling_c"], dtype=float)
    with _np.errstate(all="ignore"):
        fr = _np.interp(w * 100.0, mass_pct, freezing)
        bo = _np.interp(w * 100.0, mass_pct, boiling)
    return basic & _np.isfinite(fr) & _np.isfinite(bo) & (t >= fr - 1e-9) & (t <= bo + 1e-9)


def _eval_many_prop_np(model, prop, w, t):
    return _eval_spec_np(model["properties"][prop], w, t)


def _eval_all_props_np(model, props, w, t):
    return {prop: _eval_spec_np(model["properties"][prop], w, t) for prop in props}


def _valid_masks_np(model, props, w, t):
    mask = _valid_mask_np(model, None, w, t)
    return {prop: mask for prop in props}


def _is_scalar_pair(w_values, t_values):
    if _np is not None:
        return _np.ndim(w_values) == 0 and _np.ndim(t_values) == 0
    return isinstance(w_values, (int, float)) and isinstance(t_values, (int, float))


def _batch_lists(w_values, t_values):
    scalar_w = isinstance(w_values, (int, float))
    scalar_t = isinstance(t_values, (int, float))
    ws = None if scalar_w else list(w_values)
    ts = None if scalar_t else list(t_values)
    if ws is None and ts is None:
        n = 1
    elif ws is None:
        n = len(ts)
    elif ts is None:
        n = len(ws)
    else:
        if len(ws) != len(ts):
            raise ValueError(f"length mismatch: {len(ws)} != {len(ts)}")
        n = len(ws)
    if ws is None:
        ws = [float(w_values)] * n
    if ts is None:
        ts = [float(t_values)] * n
    return ws, ts


def _eval_derived_np(model, prop, w, t):
    core = ("rho", "mu", "cp", "k")
    masks = _valid_masks_np(model, core, w, t)
    raw = _eval_all_props_np(model, core, w, t)
    with _np.errstate(all="ignore"):
        rho = _np.where(masks["rho"], raw["rho"], _np.nan)
        mu = _np.where(masks["mu"], raw["mu"], _np.nan)
        cp = _np.where(masks["cp"], raw["cp"], _np.nan)
        k = _np.where(masks["k"], raw["k"], _np.nan)
        good = (
            _np.isfinite(rho)
            & (rho > 0.0)
            & _np.isfinite(mu)
            & _np.isfinite(cp)
            & (cp > 0.0)
            & _np.isfinite(k)
            & (k > 0.0)
        )
        if prop == "nu":
            vals = _np.where(good, mu / rho, _np.nan)
        elif prop == "alpha":
            vals = _np.where(good, k / (rho * cp), _np.nan)
        else:
            vals = _np.where(good, cp * mu / k, _np.nan)
        valid = good & _np.isfinite(vals)
    return vals, valid


def _evaluate_all_one(w, t_c, strict, include_integrals):
    props = ("rho", "mu", "cp", "k", "h", "s")
    if strict:
        values = {prop: evaluate_checked(prop, w, t_c) for prop in props}
    else:
        values = {prop: evaluate(prop, w, t_c) for prop in props}
    nu, alpha, pr = _derive_numeric(values)
    values["nu"] = nu
    values["alpha"] = alpha
    values["pr"] = pr
    if include_integrals:
        for prop in ("dh", "ds"):
            values[prop] = evaluate_checked(prop, w, t_c) if strict else evaluate(prop, w, t_c)
    return values


def evaluate_many(prop, w_values, t_values, strict=False):
    """批量求单个物性。

    支持标量、列表/元组、numpy 数组与广播；安装 numpy 时返回 ndarray，
    否则返回 list。strict=False 时无效工况为 NaN；strict=True 时抛 ValueError。
    """
    _require_property(prop)
    if _is_scalar_pair(w_values, t_values):
        if strict:
            return evaluate_checked(prop, float(w_values), float(t_values))
        return evaluate(prop, float(w_values), float(t_values))
    if _np is None:
        ws, ts = _batch_lists(w_values, t_values)
        if strict:
            return [evaluate_checked(prop, float(w), float(t)) for w, t in zip(ws, ts, strict=False)]
        return [evaluate(prop, float(w), float(t)) for w, t in zip(ws, ts, strict=False)]
    w_arr = _np.asarray(w_values, dtype=float)
    t_arr = _np.asarray(t_values, dtype=float)
    w_b, t_b = _np.broadcast_arrays(w_arr, t_arr)
    shape = w_b.shape
    wf = w_b.reshape(-1)
    tf = t_b.reshape(-1)
    model = _load_embedded()
    if prop in ("dh", "ds"):
        vals = _np.array(
            [evaluate(prop, float(w), float(t)) for w, t in zip(wf, tf, strict=False)],
            dtype=float,
        )
        valid = _np.isfinite(vals)
    elif prop in ("nu", "alpha", "pr"):
        vals, valid = _eval_derived_np(model, prop, wf, tf)
    else:
        valid = _valid_mask_np(model, prop, wf, tf)
        vals = _np.full(wf.shape, _np.nan, dtype=float)
        if bool(valid.any()):
            vals[valid] = _eval_many_prop_np(model, prop, wf[valid], tf[valid])
    if strict and not bool(valid.all()):
        idx = int(_np.flatnonzero(~valid)[0])
        evaluate_checked(prop, float(wf[idx]), float(tf[idx]))
        raise ValueError(f"invalid input at index {idx}")
    if shape == ():
        return float(vals[0])
    return vals.reshape(shape)


def evaluate_all_many(w_values, t_values, strict=False, include_integrals=False):
    """批量返回六物性 + nu/alpha/pr 的列式结果。

    安装 numpy 时返回 dict[str, ndarray]；否则返回 dict[str, list]。
    include_integrals=True 时额外计算 dh/ds（逐点积分，较慢）。
    """
    if _is_scalar_pair(w_values, t_values):
        return _evaluate_all_one(float(w_values), float(t_values), strict, include_integrals)
    if _np is None:
        ws, ts = _batch_lists(w_values, t_values)
        keys = ["rho", "mu", "cp", "k", "h", "s", "nu", "alpha", "pr"]
        if include_integrals:
            keys += ["dh", "ds"]
        out = {key: [] for key in keys}
        for w, t in zip(ws, ts, strict=False):
            row = _evaluate_all_one(float(w), float(t), strict, include_integrals)
            for key in keys:
                out[key].append(row[key])
        return out
    w_arr = _np.asarray(w_values, dtype=float)
    t_arr = _np.asarray(t_values, dtype=float)
    w_b, t_b = _np.broadcast_arrays(w_arr, t_arr)
    shape = w_b.shape
    wf = w_b.reshape(-1)
    tf = t_b.reshape(-1)
    model = _load_embedded()
    props = ("rho", "mu", "cp", "k", "h", "s")
    valid_by_prop = _valid_masks_np(model, props, wf, tf)
    raw = _eval_all_props_np(model, props, wf, tf)
    out = {}
    for prop in props:
        valid = valid_by_prop[prop]
        vals = _np.where(valid, raw[prop], _np.nan)
        if strict and not bool(valid.all()):
            idx = int(_np.flatnonzero(~valid)[0])
            evaluate_checked(prop, float(wf[idx]), float(tf[idx]))
            raise ValueError(f"invalid input at index {idx}")
        out[prop] = vals
    rho, mu, cp, k = out["rho"], out["mu"], out["cp"], out["k"]
    with _np.errstate(all="ignore"):
        good = (
            _np.isfinite(rho)
            & _np.isfinite(mu)
            & _np.isfinite(cp)
            & _np.isfinite(k)
            & (rho > 0.0)
            & (cp > 0.0)
            & (k > 0.0)
        )
        out["nu"] = _np.where(good, mu / rho, _np.nan)
        out["alpha"] = _np.where(good, k / (rho * cp), _np.nan)
        out["pr"] = _np.where(good, cp * mu / k, _np.nan)
    if include_integrals:
        for prop in ("dh", "ds"):
            vals = _np.array(
                [evaluate(prop, float(w), float(t)) for w, t in zip(wf, tf, strict=False)],
                dtype=float,
            )
            if strict:
                bad = ~_np.isfinite(vals)
                if bool(bad.any()):
                    idx = int(_np.flatnonzero(bad)[0])
                    evaluate_checked(prop, float(wf[idx]), float(tf[idx]))
                    raise ValueError(f"invalid input at index {idx}")
            out[prop] = vals
    if shape == ():
        return {key: float(value[0]) for key, value in out.items()}
    return {key: value.reshape(shape) for key, value in out.items()}
