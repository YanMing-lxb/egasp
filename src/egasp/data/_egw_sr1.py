"""内嵌混淆系数模块：EGW-SR1 乙二醇-水六物性系数模型求值器。

本文件由离线构建脚本生成，仅包含内嵌系数数据与求值接口。
支持 rho/mu/cp/k/h/s 与派生量 nu/alpha/pr，覆盖外与相态无效区返回 NaN 或抛错。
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
from bisect import bisect_left, bisect_right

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
    "evaluate_props",
    "phase_limits",
]

_EMBED_DATASET = "egw.sr1"
_EMBED_VERSION = "0.1.5"
_KEY_PREFIX = "egw.sr1|0.1.5|embed-v1"
_DIGEST = "a06660fc91b2d8aeb3558cbdd76c4f289c605fcb53c035b83ceb86b6ce9f86cc"
_PARTS = (
    b"t2lZ33Fh1;wpbn+9{^dm<f}X%NzEO^<%Vy*=%}VOx{LdaS|nYR)+q(9je$4gJm!Q%JU2GLnGH8aST@ttq-BN=g_;1ocAgMs0Xklqx_MgLQ^j?RhrM)tsfzVFE*a*b@B>Oc86C<MP^U<N`U*7XqtS`WM6L)6hiNgqXg%E9L)jXLNl@CBQYWU4J6;f!w{faQ=}#9l!N(2WJGgn<R_0?&ONg_ESLBNIkE(6Z!h~3REvLksC2(O04^CRa*9rv4YKYxOh|YKdX|ZX|`&3C|i)io`D9IS&X$?lM#abeD|DaXCtVpm4?^%oEwpj1;I<gJ}3G_M5VR#i8N+^MW`vzPYB_=xkXo85RdHWk9SY4qUvl&*VU2fm3_b_V{s=7x~SM#_MWbLk~luP1w4Jn!eUe6}cTF{u~_4d(~Bz9cSH@9L_1bD%but5JChtR$85ej7i+!Hb3V|Mj}%6~J!)Ck-WveMkHJ!vA$s;zf-|G&CgXfzb(wL8NeR7o10tSrA_QJjSK{KMnR%cZ@OI;TG`Gy!Jva7$V_6k}Bw!!1a@EJqux1<n-Cu2vl#>Pb~1q#v9tpKKr8FR9B(n7ddnV4x$2^}=|1#X!l}Za7b0=z$A0uu^VR-=%zx#>2O*4zW^P?M0Gl?EXz9htr-}=hjl~A1ZklQA?EMDrb!z4RDJCo?V;ds8|JA3`Nwlll%|r30XQFiw?B}JQBy}4keQ89cm0_8va!KxtFV$;_Zp(VA>CMaqzxHHZqD6ENeg<?{TQ?R*g8!$zgT%7$0j1OB7lMw|UtHIUmUDHk5TyxklShx($oI_}r;(kH9jDbv*DdB`A48JU3tD#voyctiB3z=M=CgsT*_+<MW?+K$HiGMbN?SC+~jSHbIMhSR)ylzNwQBQs8{ZYt!?Yb}LB#Ek4Jmf^pXmdG%mF3v@gLt$P{kis=#X->1^lRi-HZu>(R+HmL1&yvw$Q^(8om&)CcYp|rE1j?B|m0S{7TSl(e@35~R!Qj!Bj!`JvxvLXY?=xN1AJM`Gd1ijv_It~-40Vb($D;x|!Ek_)4TYtR~y3jyK3;j~@=ln(B$g;SjHU9fpGU%25n|FqUu}K)*T3BZ)f0UVwC~CcRIf2aI!G7*Cpy35&U#CfG*vDbv`x?#-#fturT6U`ofUL&H^DY9L!Z<FDztftN#7fi5!5{eF^ZoLzt~sGPR1$fFuGNTrRw~ZpMOz_*JF9>)o;PuXw&3;DxHN%@(oEvJrqaX#qZdPqv#=UTl3?Pa{>3~iWF##|ma}E}u6O~0krD@?utNzjGWv&ufa%jbGV=`yQ2U&Vq@5VF*m0Tb*`sZa;#;hy9EP~KLMSBOk)T=Q-U^0Q50<AQ*$auS^r$Oo>bm51^aj***e1V$FlH6`l;oJT34suDW)@qEaiAVO&QcFl2_b?%PZXpqDinf`et&*beui^QaqKK626XY&Zjfrf_cKZ%LYl#e!WvljndhaESe6&UIbcd7|Ah9O<eT*YA(j&R5|(+Y;+n>%I~jhXKuzv$J;20`ZswkcI*278qHf=l-G=puRn@H~_3=d|b*Aij7AMm4a&Z+Em}S0CCWg+RN>PO9GVzAm6TzQhA7$E%Hv;Doi(6KDK_>rjk|bOg9p9DriY*3ct7HsLN;o~5d^^lGQp2y`QGQ4u;@T<b>e{{O!X561jf(A>$7E2-<@Qi4%!dW-4#rX^8VnjkB_mS0S+NaqTk2eZZjjay7CdE~i|4_)oM>PXMnK1-+c+pT=p4{OwNd1crAW;ec0Y+v+2qiEU{NL%S+x*_qPsY=yeu}5hN0kw`t~5qm^8S7S4^Jk{L*;WPmUKJvV|3Psx~E9Ct%n`wM?idDK#;hz5",
    b"<cU0Akuo`}hfJNH$wrE;O-oS{H39Oeb%(l4n)8u3ubw;JnU)@gPwKw5k{`Q6h#Xa<K*WP`6Lw;3Yz-ff#@cJd4}EgxTj$lynan6(U7-JjeJ$kF!R3}SIbe#@WmhpZ6bk<P-PnW!@X||q>@S@*n!Sv>ErKhl9yW;V6)9NZQ!QL6A>)|NDqSH`hW1((V3qm!G=EK{q-eErl;AYUI5?}qA=zK;5;g&5-TFS-^&PcScjpIIhZGG5(S%!(i8s^CCc@XQMcHFH>{=Hhs>hMI4ep-+i&kb~8+&;KVeU+mykRe&sMvR~62{T<B4fzlcY{P(wLya<6_URtg4B2J<y3E=3tPPRTvS^(E2Maer4Z4sw;3*PLh)p1%>-ibZ&es>9%wV8D+Oa<<?W!F!*g{k#C2=1jZ6h_Wx3r}O$GSh-8Dm?k9*=B6<V)S;;j0WYuB9@P3-wS!%atyth-QVT&v@XHs3+X%HCkfAtMc|A|&4ICK}7kxjy54a@ZjT95K4z-NR$u;ZS=3M+~729{BJe7T1P<{zG0skwz+O2Mq>wR2BFSZ~)JM;VSJ-Do4|g@A58ZZ4;-gqZB!dK=<L?v*^Os+kZ2&u$1FOsvjNYCOHZq-_B^#U;_8>LL@g_xMn;#H<#!gNH)${O~m*LMe7Arg&>!hNQVX;6-5S|)cmd=$%zfd384U1zjP11^SNRUO%XxlGh7gHY|`KDhE{F|BoV>Tnticr12sqU^H9R`xon8s_)x6gTsS7lE-D@V!atL_(zsC*QVUj?*-^J4N;vn-&$jPBS0}jsQZP9=z0FZlI&(P&q;_P~bHf&%8BkBhXD&y_XEEs^iTVmC9%EN!T-S(F80-l>F`Ev<CXhq!^A=P8X~4AZL~hWOiGSIMf<uCgG|`UL_8TW_i+^s!gL?9}B5T7All%tf_(Gb9@Q-jLQw(QiGl2V!Tu`Xz5;ASL0C^#7ydp6_%Ip_F<A9<_GIm%&Vf7aq7}V)e==-K&Om@O;02};wQ)CcQJl`G_<s}w>Ou85viJaoXn--k)JIIBmt@(`pXtCP2CV|0IP1TLyvj!1gAu3PpHRi{)4*@8mvpqsXi?j@+cdZO}fOIQp5J_Sfi0&d+m=lb^UgZUud=xJS%YEuUx#5wsX4G$=n3#2$xMKh7mWYM~Bp&MzJ1ER#t@)uynWoM9cNVdjg!wf^k}sPS^A(`=1@0<<$(1(1<u$;M*%tpN_Iko}S)enU1i-RS+Yc}WBy1LsrWGKdB&79o%x=dCyidQo#Z?a_O>3$#$=BtizwGFII>*1VrT*uSsIQNqSoC~)6*3H6Nx`Riyd$<1e8WVP?`t!XzQ;St#k(U);_n5^NL#S=B9CK&<+nm;V{;YxxnKceiRzH(Vkm3=`P8H*Vc8s|tUn0feXjf0_#;9v>?&`Gqd#ux3z}SHgKQx)s-v(>R49a(iXd^Vfh84#v&VzrjV3mSF%^aNZ`XOne%vjhe73<s_ZBa93|0XG)){1wtYy%bVO>W69ZI5ow!NRdG8>9CL_XUpV(;=4UL=zg7WIK)hSgzUANqPbMdp-V2x_V6`<lK;I{OV-8T}5*4qFtvBu0GDs`W_py`h`+0>0A0LMz~J?z<{;(Mg^GRe(F4Wi-c3Dtcay4Hr)yI|U;7PmL258dcR|{cS+N|0{aDvoP0*>o#cq2nFiSj_EVvLC+Q<n6p^9-ksXCKDM0@`ncYWXe`^{oHI7tiMLEBm{a9X;7#M+9>+C>^NL7{xlsU=Xg1jEdsg!XN9cEPt(hdT+m8v`+=dxsv2W4_0Ywqs1GfFbnls9+s-T_bh})VDrHnjH?I}*8zc9ObVSI-^Sr}z-FoMT`Py;^uH^6h{_y",
    b"h+U<6x%Vt(npWP^*K6e-MR)I_VNj0WbT1~?#Z&mlJ<dw94su-4Z^Z_xt^1(qdPyG^n2v>m0Zi{UxXc2F@b&PNr0Yi(`j^fWp1?am1%${2T)-;9Jd`uF+F8iXfXA1G!=<0?A|wl)lGiT`SMvKw3-5Yk(d`ZW5-I|1Tt|tVsKJ`TW;54S`k%cj*cJH$vb`$}2V3$jeh~f^MZL&wUa#t3A^ULv*U^9rg!*B3WiuM!Jb$~if4^wmp0$9WD2I4<`R(J{L0rZ@wzijn3eGl1v!3MQiFLSvWi_23lRqPVEm_j4=DE)JIEOj2*B!>v?@g1v&bJpJNAr(q1D2ngJfgB^Y%lDB4c^Uo5z9D1S6R#Y3=u-lmw;Mh7#1xHb7ck@jJ{;r5JTB33`Cw9<<~G-1eEN<W^`>RPMh|3e0t>G+c?n7--|}i=t1$5|2MS4LYKRPi`U>}<|mrNk%f$!t<O22&3l(;aByNq94!U`uEr<TuCww<8mG9ISkn8+QPP0u`yO~m?sg3%9|7qhLog(EtNkxip7Wya4%5w-RaYWXX5IJ@0q*O+N$4u-@zLIlA&1qlkU)O?H;=}`m-5`MN@tHrHk{3Y+w@`Uejt$*Du#h#7MTTcadKv#@aiaKX9sEJ8h^DGGK~qDTt&UC2o7^P6`PhTckbcOrn}7Zc0O|0H@@b2J-YE$rWW{tTotmGchNKr7%b%{W87IlDLgf;uxE*WP-R$am2sYqI*Ls5rMiK8!NYRQg3r$_ZzQiR&<u(z+dO3hd7%488s%VA2GPX+MZi;>McV`s!|gHH6m*&=y>CyT-<%}mx1t6X9Om&A-yMM9eBbD{nbH=gTHEbBw=f`qQC1hJHT_pPNTi#CizHhuC9&~kUP@kyZPl-9N`}}7PMX*$-3=}XJ8m;sAd0mv=sLxL`l{VLJO_T)AV4McC1kaSum4E^xl9(5kfXXUg2k0ZA3FJdo}@j&i&2ocswxWI{Fb}6q-7rsaC))_Rib-Yy)ECq+Ul2)FYk3^M0#_3fQh+XJ(d`s9TJi6BRom~sDe80A}%1ZWH5rd`jIlqPwPR~Hie}AV_1d}OMjZBVg{7Q0paJMt~-p=LQie_DE6Q+YjbxwTIw*C^w{2^kXbTI`W#Pb)MnZ=FNqDFA{ysFF-S2$PN0zzkcPucVvO;2BJIx18^Xi}lVW+K`F4q=Lah-;eLJO!e2SD`_Xsmbx#Q-AGhW)AHHzAV>FSNQLRU-6vAE(Kfq*14DvDc;TX+#VJsqWb0({zl;p|l2y`g&7SK5RfpWFaU)piXNhj<|(g;guIfX5>fBoP{f+6LoSk-+FLdo3CfG=(7eF-=rh)V&-K8K6a)O(4eFdJ7$=U>Ve`5J4k=HZa8F?7Tf^z-@txV>sxB5STtYSr0UiX&jP%Fe2exqfsD01W(62(O(K&<Nqr?9`Ze39G!<We{~?G<-7}oO$pn=t9#Gm^j5;bI9+u(c;hR*(+YEZp?vD$su&@e)$Y|pAD^*0cP*(PekY=6*6k<xlF|*I_n773yItSKXM#;LX{hcB%+xIH9Z{=#pS|i%8WIp&aMtTzM7&?YsWX@YQ&rFn5~nq2AiDrRh_u^<;K%!J8^(NkrJ?)j06vnOp24e7BbPZa9waH1O8idr+f+4Xyg!`&#t!=7b;{<=k=9F})DUMfQc*M)-4_^H)XOS|b7gkLnxHJQs3T?+NmRE5U8#Zik-90koV6<B15?eNms&2uDuAey@dv_LJ`SRgx?0j9ymtbF6+YTK2Fd&L+iQ<F!3?O7B;xPXj^8)%no<QPEgI?_*OV3Dg=u37i;&1H-8Bhf<+2__$Bc$psd)N@)CKJK;CezDC9A>yZh5==uK",
    b"<BtZesCEhQOhF}You3#qf2l2@uZ>UuGpxMC(SfTjeZ+og_8yUi%NWJ{$y1SUe~6jvABYP`iq8=igQ*rg$FU*RduqpV{cXW9x`%rF3rq|@wHjqrKZu|~%<X@$YZ4mS3v62u=a4R33+=KK#9t**z&~e!<yevOZ|Q3GMz>VNE3*@7FF3sdt{$@U!_?Mj0$?`^Zq^Y~F{3llO07~~?AlOf&SqXo)Z#-vfTHzDaFY(VZS1?4<>;V8N>x2IFqaT<qxF;EZ|(@ws8^r`JvHf}BF@ykhvXv<Ky|b7AYZtsWkbI%4Vqt64fp8YOPmWEb=eN+Dtr`U*kK}8O>D!V|M7mX3PPa}FMvbDTZUl?L$wSQ0Y*YTw@=y*`7y&9KD(}%hotVu=x1nwljwbVg;x=%(0L;$UA=X9cU;3;cdjvS#B^+uR3T4r6bpH8`0L&PDZ{<2bA{AK>Om!z0X3*}^NDo;CYlZ!<%_p`uVZ!n;#ct{g|M9i_%Rd{i(S@6pE<x;<n<8XXAe`k*584-GNelDV}iz7TuQ0QqlwN-fK*y<#^F%cMGsSS@ABZ-u<Y>lPMvbkUf!NSL*!)S;A?ufwiv$IWUq6`SUl9S|8vsDauy}@ElX>z<T8Oq`0vEyJ~FCP#9fuEE@~T1k+-acQ5t;)4|vt!Z3chStL8qJm3#2S#x<<)sH^Q57rfB;c(&%f{=|_=wNPzT6l<2*(Z+;1;vA+^2(WzN^P0-U`vpH?l1Su*{VX=;!<?it-ZbwGB;IP68;_5;Ht)6kuQC5i104lp4gGh%;m}x-oV1CM(otq?6I#Y(1HaTs3X^;fxWA=#M+lA&i4gS<k1Y|L+L3?pl9;;7EkEJJWOd<J%h^DvVN{z^1>x_~eJ6Pk%y1ol!5*>+iRf?sdDd~?t>CooP%Sctf9{;wk?nOq81+OUo>c?O(_?tH#L#;S*pxlzaRljTtAjpLW%W9BwJS;GXTQF0FJ(UZ#vT`S<0Dh=EYl^p!)*ro<|(BM3cmQye;kJcZ9QR!D>s}}yO)oH+gonMJ64fN%7F*yK?aF+D51byp_l>*J%#99-{p4PhaOh_`J8VaK1V}nXqII3P-9$r<w#4SIR(ma96)z2%SWe~j&oQ_q}KNNZzPS&Iup#PPRai*wZNEY^EBg{U}RE7zCPX6%Lc&fOGd}94E;572}%ENTK65E*$$cuc6_iA;#C`FH~thkV)d2{oS%$JNHxI)c(}PfBt*8Y#ar@VKzF%1O)?v%QPP}ixJ1@vdMl56#5~{?tgWPaIp#AH3h-kqKbB^zpHk~NVUV7W$W0)-5FLK_7>YU%XO^-KqhLengM0K}092^~EVfy5fbV(-+|z$8^*+^C{j!D13q?Tuz_G60LAR_ka#$hy3qyKK$Z+D|uc(ime1S{0C>o@7Em)i`yi9OGlF&3}cIa@n-<1)I->DtfH^V2+Y@mDm_T;SqaT$GXBK@e`iCfsD%Vcggi;+$h|6l1C0`g^PcNSXJzXHk*YmKMuC%6hk49q0u-?!(4yR<8>US?F&&cc{>)<_!hJ4zrT!LxdwJLclT<ioHsw5gww?@J8LWJ9%qcdZW32zN9VtxtQPO$Z!^j~<%=g%($EV}(uj?mvx^{U8Z_!2+ew+@X6Hsy-L*$GI#33iz7zRsd5HSP<RX%vNN?wR;o~kbGERZ9{p^pln-dhNxuDBvu*NT}xDiA-?E&a*$v_OH<D{J5ZXjKq$NAU;E6$ZUBZu@L3jt?V&~Nb2&AtBO41ETp<|Q<nP)UB5pu3rSwpQ@m9X0K5%j#%senVeqTJndS8-8105t|IWV1XZUP#nzjKTgFk|kri7a>Im0zd`&p$SjQ446wSDB5z",
)


def _keystream_xor(data: bytes, idx: int) -> bytes:
    seed = hashlib.sha256(
        _KEY_PREFIX.encode("utf-8") + idx.to_bytes(2, "little")
    ).digest()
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
    keys = [
        (hashlib.sha256(base + i.to_bytes(4, "little")).digest(), i)
        for i in range(n)
    ]
    keys.sort()
    return [i for _key, i in keys]


def _word_mask(seed: str, k: int) -> int:
    digest = hashlib.sha256(
        seed.encode("utf-8") + k.to_bytes(4, "little")
    ).digest()
    return int.from_bytes(digest[:8], "little")


def _decode_embedded() -> dict:
    raw = b"".join(
        _keystream_xor(base64.b85decode(part), idx)
        for idx, part in enumerate(_PARTS)
    )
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
        order = _permutation(
            n, f"{_EMBED_DATASET}|{_EMBED_VERSION}|{prop}|perm"
        )
        mask_seed = f"{_EMBED_DATASET}|{_EMBED_VERSION}|{prop}|mask"
        values = [0.0] * n
        for k in range(n):
            word = (
                int.from_bytes(block[k * 8 : (k + 1) * 8], "little")
                ^ _word_mask(mask_seed, k)
            )
            values[order[k]] = struct.unpack(
                "<d", word.to_bytes(8, "little")
            )[0]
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




_np = None
_np_checked = False


def _ensure_np():
    """首次进入数组/批量路径时才导入 numpy；缺失时返回 None 并退化纯 Python。"""
    global _np, _np_checked
    if not _np_checked:
        _np_checked = True
        try:
            import numpy as _np_mod
        except Exception:
            _np = None
        else:
            _np = _np_mod
    return _np


_BASIS_TLS = threading.local()


def _basis_buffer(slot, rows, size):
    bufs = getattr(_BASIS_TLS, "bufs", None)
    if bufs is None:
        bufs = {}
        _BASIS_TLS.bufs = bufs
    buf = bufs.get(slot)
    if buf is None or buf.shape[1] != size or buf.shape[0] < rows:
        buf = _np.empty((rows, size), dtype=float)
        bufs[slot] = buf
    return buf[:rows]


def _fill_cheb_basis(buf, x, n):
    xf = _np.asarray(x, dtype=float).reshape(-1)
    out = buf[: n + 1, : xf.size]
    out[0].fill(1.0)
    if n >= 1:
        out[1] = xf
    if n >= 2:
        two_x = xf + xf
        for k in range(2, n + 1):
            _np.multiply(two_x, out[k - 1], out=out[k])
            _np.subtract(out[k], out[k - 2], out=out[k])
    return out


def _fill_pow_basis(buf, x, n):
    xf = _np.asarray(x, dtype=float).reshape(-1)
    out = buf[: n + 1, : xf.size]
    out[0].fill(1.0)
    for k in range(1, n + 1):
        _np.multiply(out[k - 1], xf, out=out[k])
    return out


def _cheb_basis_np(x, n, _slot=None):
    xf = _np.asarray(x, dtype=float).reshape(-1)
    if _slot is None:
        buf = _np.empty((n + 1, xf.size), dtype=float)
    else:
        buf = _basis_buffer(_slot, n + 1, xf.size)
    return _fill_cheb_basis(buf, xf, n)


def _pow_basis_np(x, n, _slot=None):
    xf = _np.asarray(x, dtype=float).reshape(-1)
    if _slot is None:
        buf = _np.empty((n + 1, xf.size), dtype=float)
    else:
        buf = _basis_buffer(_slot, n + 1, xf.size)
    return _fill_pow_basis(buf, xf, n)


_SPEC_META_CACHE = {}


def _spec_meta_np(spec):
    key = id(spec)
    item = _SPEC_META_CACHE.get(key)
    if item is not None and item[0] is spec:
        return item[1:]
    kind = spec.get("kind")
    dw = int(spec["degree_w"])
    dt = int(spec["degree_t"])
    coef = _np.array(spec["coefficients"], dtype=float, order="C").reshape(dw + 1, dt + 1)
    item = (spec, kind, dw, dt, coef)
    _SPEC_META_CACHE[key] = item
    return item[1:]


def _spec_basis_key(kind, dw, dt, spec):
    if kind in ("cheb_linear", "cheb_log", "global_cheb"):
        return ("cheb", dw, dt)
    if kind == "log_cheb_reciprocal":
        return (
            "recip",
            dw,
            dt,
            float(spec.get("t_min_c", -50.0)),
            float(spec.get("t_max_c", 125.0)),
        )
    if kind == "global":
        return ("pow", dw, dt)
    raise ValueError(f"unsupported property kind: {kind!r}")


def _spec_basis_np(kind, dw, dt, spec, w, t_c):
    """返回 (basis_key, tx, ty)；相同变换与阶数的物性可复用同一组基。"""
    key = _spec_basis_key(kind, dw, dt, spec)
    if key[0] == "cheb":
        x = 2.0 * w - 1.0
        y = 2.0 * (t_c + 50.0) / 175.0 - 1.0
        return key, _cheb_basis_np(x, dw, "x"), _cheb_basis_np(y, dt, "y")
    if key[0] == "recip":
        t_min, t_max = key[3], key[4]
        x = 2.0 * w - 1.0
        cold = 1.0 / (t_min + 273.15)
        hot = 1.0 / (t_max + 273.15)
        kelvin = _np.maximum(t_c + 273.15, 1e-6)
        y = 2.0 * (1.0 / kelvin - hot) / (cold - hot) - 1.0
        return key, _cheb_basis_np(x, dw, "x"), _cheb_basis_np(y, dt, "y")
    x = w
    y = (t_c + 50.0) / 175.0
    return key, _pow_basis_np(x, dw, "x"), _pow_basis_np(y, dt, "y")


def _eval_spec_with_basis(kind, dw, dt, coef, spec, tx, ty):
    transform = spec.get("transform")
    with _np.errstate(all="ignore"):
        z = _np.sum(tx[: dw + 1] * (coef @ ty[: dt + 1]), axis=0)
        if kind in ("cheb_log", "global_cheb"):
            return _np.exp(z)
        if kind == "log_cheb_reciprocal":
            return _np.exp(z)
        if kind == "global":
            if transform in (None, "identity"):
                return z
            if transform == "log":
                return _np.exp(z)
            raise ValueError(
                f"unsupported transform {transform!r} for kind {kind!r}"
            )
    return z


def _eval_spec_np(spec, w, t_c):
    kind, dw, dt, coef = _spec_meta_np(spec)
    w_arr = _np.asarray(w, dtype=float).reshape(-1)
    t_arr = _np.asarray(t_c, dtype=float).reshape(-1)
    _, tx, ty = _spec_basis_np(kind, dw, dt, spec, w_arr, t_arr)
    return _eval_spec_with_basis(kind, dw, dt, coef, spec, tx, ty)


PROPERTY_NAMES = ("rho", "mu", "cp", "k", "h", "s")
CORE_NAMES = ("rho", "mu", "cp", "k")
DERIVED_NAMES = ("nu", "alpha", "pr", "dh", "ds")
_DERIVED_BASE = ("nu", "alpha", "pr")
PROPERTIES = PROPERTY_NAMES + DERIVED_NAMES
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
}
_VOL_EPS = 1e-9
_VOL_SNAP = 1e-3


UNITS.setdefault(
    "dh", "J/kg (sensible enthalpy increment relative to T0=25 C)"
)
UNITS.setdefault(
    "ds", "J/(kg*K) (sensible entropy increment relative to T0=25 C)"
)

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


def _eval_spec(spec: dict, w: float, t_c: float) -> float:
    kind = spec.get("kind")
    raw = cheb_tensor(
        spec["coefficients"],
        int(spec["degree_w"]),
        int(spec["degree_t"]),
        w,
        t_c,
    )
    if kind == "cheb_linear":
        return raw
    if kind == "cheb_log":
        return math.exp(raw)
    raise ValueError(f"unsupported property kind: {kind!r}")


def _vol_from_mass(w: float, model: dict) -> float:
    w = float(w)
    if not math.isfinite(w) or not (0.0 <= w <= 1.0):
        return float("nan")
    comp = model["composition"]
    rho_w = float(comp["rho_w20_c"])
    rho_eg = float(comp["rho_eg20_c"])
    return 100.0 * w * rho_w / (rho_eg * (1.0 - w) + w * rho_w)


def _interp_nan(x: float, xs: list[float], ys: list[float]) -> float:
    """线性插值；越界端点无外推，锚点为 None/NaN 时返回 NaN。"""
    if not math.isfinite(x) or x < xs[0] - _VOL_EPS or x > xs[-1] + _VOL_EPS:
        return float("nan")
    x = min(max(x, xs[0]), xs[-1])
    for i in range(len(xs)):
        if abs(x - xs[i]) <= 1e-12:
            return float(ys[i]) if ys[i] is not None else float("nan")
    for i in range(1, len(xs)):
        if x < xs[i]:
            y0, y1 = ys[i - 1], ys[i]
            if y0 is None or y1 is None:
                return float("nan")
            f = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return float(y0) + f * (float(y1) - float(y0))
    return float("nan")


def _snap_index(vol: float, xs: list[float]) -> tuple[int | None, int | None, float]:
    """返回 (左节点, 右节点, 分数)；落在节点 1e-3 内返回 (i, None, 0)。"""
    if vol < xs[0] - _VOL_EPS or vol > xs[-1] + _VOL_EPS:
        return None, None, float("nan")
    vol = min(max(vol, xs[0]), xs[-1])
    i1 = max(1, min(len(xs) - 1, _left_index(xs, vol)))
    i0 = i1 - 1
    if abs(vol - xs[i0]) <= _VOL_SNAP:
        return i0, None, 0.0
    if abs(vol - xs[i1]) <= _VOL_SNAP:
        return i1, None, 0.0
    return i0, i1, (vol - xs[i0]) / (xs[i1] - xs[i0])


def _left_index(xs: list[float], vol: float) -> int:
    lo, hi = 0, len(xs)
    while lo < hi:
        mid = (lo + hi) // 2
        if xs[mid] < vol:
            lo = mid + 1
        else:
            hi = mid
    return lo


def _phase_limits(vol: float, model: dict) -> tuple[float, float]:
    surface = model["phase_surface"]
    v = [float(x) for x in surface["vol_pct"]]
    f = surface["freezing_c"]
    b = surface["boiling_c"]
    return _interp_nan(vol, v, f), _interp_nan(vol, v, b)


def phase_limits(w: float, model: dict | None = None) -> tuple[float, float]:
    """按质量分数 w∈[0,1] 返回 (freezing_c, boiling_c)；域外/缺测返回 (NaN, NaN)。

    这是相界判定的唯一公开入口：先按 20 °C 端点密度换算为 vol%，再按
    ``phase_surface.vol_pct`` 锚点线性插值。
    """
    model = model or _load_embedded()
    w_f = float(w)
    if not math.isfinite(w_f) or not (0.0 <= w_f <= 1.0):
        return float("nan"), float("nan")
    vol = _vol_from_mass(w_f, model)
    if not (math.isfinite(vol) and 0.0 <= vol <= 100.0):
        return float("nan"), float("nan")
    return _phase_limits(vol, model)


def _coverage_limits(prop: str, vol: float, model: dict) -> tuple[float, float]:
    coverage = model["coverage"]
    v = [float(x) for x in coverage["vol_pct"]]
    item = coverage["properties"][prop]
    lo = item["lower_c"]
    hi = item["upper_c"]
    i0, i1, _f = _snap_index(vol, v)
    if i0 is None:
        return float("nan"), float("nan")
    if i1 is None:
        return (
            float(lo[i0]) if lo[i0] is not None else float("nan"),
            float(hi[i0]) if hi[i0] is not None else float("nan"),
        )
    vals = [lo[i0], lo[i1], hi[i0], hi[i1]]
    if any(x is None for x in vals):
        return float("nan"), float("nan")
    # 中间体积分数要求两个相邻节点在同一温度都有数据（与双线性/保守掩码口径一致）。
    return max(float(lo[i0]), float(lo[i1])), min(float(hi[i0]), float(hi[i1]))


def _require_property(prop: str) -> None:
    if prop not in PROPERTIES:
        raise KeyError(f"unknown property {prop!r}; expected {list(PROPERTIES)}")


def _derive_numeric(values: dict[str, float]) -> tuple[float, float, float]:
    rho, mu, cp, k = values["rho"], values["mu"], values["cp"], values["k"]
    if (
        all(math.isfinite(x) and x > 0 for x in (rho, cp, k))
        and math.isfinite(mu)
    ):
        return mu / rho, k / (rho * cp), cp * mu / k
    return float("nan"), float("nan"), float("nan")


def _evaluate_basic(prop: str, w_f: float, t_f: float, model: dict) -> float:
    if not (math.isfinite(w_f) and math.isfinite(t_f)):
        return float("nan")
    vol = _vol_from_mass(w_f, model)
    if not (math.isfinite(vol) and 0.0 <= vol <= 100.0):
        return float("nan")
    if not (-50.0 <= t_f <= 125.0):
        return float("nan")
    freezing, boiling = phase_limits(w_f, model)
    if not (math.isfinite(freezing) and math.isfinite(boiling)):
        return float("nan")
    if t_f < freezing - 1e-9 or t_f > boiling + 1e-9:
        return float("nan")
    lo, hi = _coverage_limits(prop, vol, model)
    if not (math.isfinite(lo) and math.isfinite(hi)):
        return float("nan")
    if t_f < lo - 1e-9 or t_f > hi + 1e-9:
        return float("nan")
    return float(_eval_spec(model["properties"][prop], w_f, t_f))


def _evaluate_property(prop: str, w: float, T_C: float, model: dict | None = None) -> float:
    """按质量分数 ``w`` 与摄氏度 ``T_C`` 求值；覆盖外/相态无效返回 NaN，不外推。"""
    model = model or _load_embedded()
    _require_property(prop)
    w_f = float(w)
    t_f = float(T_C)
    if prop in _DERIVED_BASE:
        values = {
            name: _evaluate_basic(name, w_f, t_f, model) for name in CORE_NAMES
        }
        derived = _derive_numeric(values)
        return float(derived[_DERIVED_BASE.index(prop)])
    return _evaluate_basic(prop, w_f, t_f, model)


def _evaluate_all_base(
    w: float, T_C: float, model: dict | None = None
) -> dict[str, float]:
    """一次返回 rho/mu/cp/k/h/s 与派生量；无效工况对应项为 NaN。"""
    model = model or _load_embedded()
    w_f = float(w)
    t_f = float(T_C)
    values = {
        name: _evaluate_basic(name, w_f, t_f, model) for name in PROPERTY_NAMES
    }
    nu, alpha, pr = _derive_numeric(values)
    values["nu"] = nu
    values["alpha"] = alpha
    values["pr"] = pr
    return values


def _evaluate_checked_base(
    prop: str, w: float, T_C: float, model: dict | None = None
) -> float:
    """相态与覆盖有效时返回物性；否则抛出 ValueError。"""
    model = model or _load_embedded()
    _require_property(prop)
    w_f, t_f = float(w), float(T_C)
    if not math.isfinite(w_f) or not (0.0 <= w_f <= 1.0):
        raise ValueError(f"mass fraction out of [0,1]: {w!r}")
    if not math.isfinite(t_f):
        raise ValueError(f"temperature must be finite: {T_C!r}")
    vol = _vol_from_mass(w_f, model)
    freezing, boiling = phase_limits(w_f, model)
    if not (
        math.isfinite(freezing)
        and math.isfinite(boiling)
        and freezing - 1e-9 <= t_f <= boiling + 1e-9
    ):
        raise ValueError(
            f"phase_invalid at {T_C} C, vol={vol:.3f}% "
            f"(freezing={freezing}, boiling={boiling})"
        )
    value = _evaluate_internal(prop, w_f, t_f, model)
    if not math.isfinite(value):
        raise ValueError(f"{prop} has no data at {T_C} C, vol={vol:.3f}%")
    return value



_SCALAR_PLAN_CACHE = {}
_SCALAR_PROPS_CACHE = {}
_SCALAR_SURFACE_CACHE = {}
_SCALAR_COVERAGE_CACHE = {}
_SUMPROD = math.sumprod


def _cheb_basis_scalar(x, n):
    if n <= 0:
        return [1.0]
    out = [1.0, x]
    two_x = 2.0 * x
    for k in range(2, n + 1):
        out.append(two_x * out[k - 1] - out[k - 2])
    return out


def _pow_basis_scalar(x, n):
    out = [1.0]
    for _ in range(n):
        out.append(out[-1] * x)
    return out


def _scalar_plan(spec):
    """预编译单个物性的系数行与变换参数；按 spec 身份缓存。"""
    cached = _SCALAR_PLAN_CACHE.get(id(spec))
    if cached is not None and cached[0] is spec:
        return cached[1]
    kind = spec.get("kind")
    dw = int(spec["degree_w"])
    dt = int(spec["degree_t"])
    coef = spec["coefficients"]
    n = (dw + 1) * (dt + 1)
    if len(coef) != n:
        raise ValueError(f"coefficient count {len(coef)} != {n}")
    width = dt + 1
    rows = tuple(
        tuple(float(coef[i * width + j]) for j in range(width))
        for i in range(dw + 1)
    )
    if kind in ("cheb_linear", "cheb_log", "global_cheb"):
        plan = (0, dw, dt, rows, kind != "cheb_linear", 0.0, 0.0)
    elif kind == "log_cheb_reciprocal":
        plan = (
            1,
            dw,
            dt,
            rows,
            True,
            float(spec.get("t_min_c", -50.0)),
            float(spec.get("t_max_c", 125.0)),
        )
    elif kind == "global":
        transform = spec.get("transform")
        if transform in (None, "identity"):
            exp_flag = False
        elif transform == "log":
            exp_flag = True
        else:
            raise ValueError(
                f"unsupported transform {transform!r} for kind {kind!r}"
            )
        plan = (2, dw, dt, rows, exp_flag, 0.0, 0.0)
    else:
        raise ValueError(f"unsupported property kind: {kind!r}")
    _SCALAR_PLAN_CACHE[id(spec)] = (spec, plan)
    return plan


def _plan_value(plan, tx, ty):
    dw = plan[1]
    dt = plan[2]
    rows = plan[3]
    ty_p = ty if len(ty) == dt + 1 else ty[: dt + 1]
    total = 0.0
    for x, row in zip(tx, rows):
        total += x * _SUMPROD(row, ty_p)
    return math.exp(total) if plan[4] else total


def _eval_plan(plan, w, t_c):
    mode = plan[0]
    if mode == 0:
        tx = _cheb_basis_scalar(2.0 * w - 1.0, plan[1])
        ty = _cheb_basis_scalar(2.0 * (t_c + 50.0) / 175.0 - 1.0, plan[2])
    elif mode == 1:
        cold = 1.0 / (plan[5] + 273.15)
        hot = 1.0 / (plan[6] + 273.15)
        y = 2.0 * (1.0 / (t_c + 273.15) - hot) / (cold - hot) - 1.0
        tx = _cheb_basis_scalar(2.0 * w - 1.0, plan[1])
        ty = _cheb_basis_scalar(y, plan[2])
    else:
        tx = _pow_basis_scalar(w, plan[1])
        ty = _pow_basis_scalar((t_c + 50.0) / 175.0, plan[2])
    return _plan_value(plan, tx, ty)


def _compile_props_eval(props, model):
    """按模型与物性集合预编译共享基函数布局；同一模型只编译一次。"""
    cache_key = (id(model), props)
    cached = _SCALAR_PROPS_CACHE.get(cache_key)
    if cached is not None and cached[0] is model and cached[1] is props:
        return cached[2]
    lin_dw = lin_dt = pow_dw = pow_dt = -1
    recip_index = {}
    recip_specs = []
    layout = []
    for prop in props:
        plan = _scalar_plan(model["properties"][prop])
        mode = plan[0]
        dw = plan[1]
        dt = plan[2]
        if mode == 0:
            if dw > lin_dw:
                lin_dw = dw
            if dt > lin_dt:
                lin_dt = dt
            layout.append((0, 0, plan))
        elif mode == 1:
            key = (plan[5], plan[6])
            idx = recip_index.get(key)
            if idx is None:
                idx = len(recip_specs)
                recip_index[key] = idx
                recip_specs.append([key[0], key[1], dw, dt])
            else:
                spec_dim = recip_specs[idx]
                if dw > spec_dim[2]:
                    spec_dim[2] = dw
                if dt > spec_dim[3]:
                    spec_dim[3] = dt
            layout.append((1, idx, plan))
        else:
            if dw > pow_dw:
                pow_dw = dw
            if dt > pow_dt:
                pow_dt = dt
            layout.append((2, 0, plan))
    compiled = (
        tuple(layout),
        (lin_dw, lin_dt),
        tuple(tuple(spec) for spec in recip_specs),
        (pow_dw, pow_dt),
    )
    _SCALAR_PROPS_CACHE[cache_key] = (model, props, compiled)
    return compiled


def _eval_compiled_props(compiled, w, t_c):
    layout, lin_dims, recip_specs, pow_dims = compiled
    lin_dw, lin_dt = lin_dims
    if lin_dw >= 0:
        lin_tx = _cheb_basis_scalar(2.0 * w - 1.0, lin_dw)
        lin_ty = _cheb_basis_scalar(2.0 * (t_c + 50.0) / 175.0 - 1.0, lin_dt)
    else:
        lin_tx = lin_ty = None
    recip_bases = []
    if recip_specs:
        x = 2.0 * w - 1.0
        for t_min, t_max, dw, dt in recip_specs:
            cold = 1.0 / (t_min + 273.15)
            hot = 1.0 / (t_max + 273.15)
            y = 2.0 * (1.0 / (t_c + 273.15) - hot) / (cold - hot) - 1.0
            recip_bases.append(
                (_cheb_basis_scalar(x, dw), _cheb_basis_scalar(y, dt))
            )
    pow_dw, pow_dt = pow_dims
    if pow_dw >= 0:
        pow_tx = _pow_basis_scalar(w, pow_dw)
        pow_ty = _pow_basis_scalar((t_c + 50.0) / 175.0, pow_dt)
    else:
        pow_tx = pow_ty = None
    values = []
    for mode, idx, plan in layout:
        if mode == 0:
            tx, ty = lin_tx, lin_ty
        elif mode == 1:
            tx, ty = recip_bases[idx]
        else:
            tx, ty = pow_tx, pow_ty
        values.append(_plan_value(plan, tx, ty))
    return values


def _evaluate_props_values(props, w, t_c, model):
    compiled = _compile_props_eval(props, model)
    return _eval_compiled_props(compiled, w, t_c)


def _evaluate_spec(spec, w, t_c):
    """按预编译标量计划求值单个物性（不做域/相态检查）。"""
    return _eval_plan(_scalar_plan(spec), w, t_c)


def _eval_spec(spec, w, t_c):
    """SR1 兼容入口：转调预编译标量计划。"""
    return _eval_plan(_scalar_plan(spec), w, t_c)


def _evaluate_props_named(props, w, t_c, model):
    values = _evaluate_props_values(props, w, t_c, model)
    return {prop: float(value) for prop, value in zip(props, values, strict=False)}


def _interp(x, xs, ys):
    """线性插值（bisect 定位区间，保持端点钳制口径）。"""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = bisect_right(xs, x)
    ratio = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
    return ys[i - 1] + ratio * (ys[i] - ys[i - 1])


def _surface_cache(model):
    cached = _SCALAR_SURFACE_CACHE.get(id(model))
    if cached is not None and cached[0] is model:
        return cached[1]
    surface = model["phase_surface"]
    data = {
        "vol": tuple(float(x) for x in surface["vol_pct"]),
        "mass": tuple(float(x) for x in surface["mass_pct"]),
        "freezing": tuple(
            float("nan") if v is None else float(v) for v in surface["freezing_c"]
        ),
        "boiling": tuple(
            float("nan") if v is None else float(v) for v in surface["boiling_c"]
        ),
    }
    _SCALAR_SURFACE_CACHE[id(model)] = (model, data)
    return data


def _phase_limits(vol, model):
    data = _surface_cache(model)
    xs = data["vol"]
    return (
        _interp_nan(vol, xs, data["freezing"]),
        _interp_nan(vol, xs, data["boiling"]),
    )


def _interp_nan(x, xs, ys):
    if not math.isfinite(x) or x < xs[0] - _VOL_EPS or x > xs[-1] + _VOL_EPS:
        return float("nan")
    if x < xs[0]:
        x = xs[0]
    elif x > xs[-1]:
        x = xs[-1]
    i = bisect_left(xs, x)
    if i > 0 and abs(x - xs[i - 1]) <= 1e-12:
        value = ys[i - 1]
        return float("nan") if value is None or value != value else float(value)
    if i < len(xs) and abs(x - xs[i]) <= 1e-12:
        value = ys[i]
        return float("nan") if value is None or value != value else float(value)
    if i <= 0 or i >= len(xs):
        return float("nan")
    y0 = ys[i - 1]
    y1 = ys[i]
    if y0 is None or y1 is None:
        return float("nan")
    f = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
    return float(y0) + f * (float(y1) - float(y0))


def _snap_index(vol, xs):
    if vol < xs[0] - _VOL_EPS or vol > xs[-1] + _VOL_EPS:
        return None, None, float("nan")
    if vol < xs[0]:
        vol = xs[0]
    elif vol > xs[-1]:
        vol = xs[-1]
    i1 = bisect_left(xs, vol)
    if i1 < 1:
        i1 = 1
    elif i1 > len(xs) - 1:
        i1 = len(xs) - 1
    i0 = i1 - 1
    if abs(vol - xs[i0]) <= _VOL_SNAP:
        return i0, None, 0.0
    if abs(vol - xs[i1]) <= _VOL_SNAP:
        return i1, None, 0.0
    return i0, i1, (vol - xs[i0]) / (xs[i1] - xs[i0])


def _coverage_cache(model):
    cached = _SCALAR_COVERAGE_CACHE.get(id(model))
    if cached is not None and cached[0] is model:
        return cached[1]
    coverage = model["coverage"]
    xs = tuple(float(x) for x in coverage["vol_pct"])
    per = {}
    for prop, item in coverage["properties"].items():
        per[prop] = (
            tuple(float("nan") if v is None else float(v) for v in item["lower_c"]),
            tuple(float("nan") if v is None else float(v) for v in item["upper_c"]),
        )
    data = (xs, per)
    _SCALAR_COVERAGE_CACHE[id(model)] = (model, data)
    return data


def _coverage_limits(prop, vol, model):
    xs, per = _coverage_cache(model)
    lo, hi = per[prop]
    i0, i1, _f = _snap_index(vol, xs)
    if i0 is None:
        return float("nan"), float("nan")
    if i1 is None:
        return lo[i0], hi[i0]
    lo0, lo1 = lo[i0], lo[i1]
    hi0, hi1 = hi[i0], hi[i1]
    if lo0 != lo0 or lo1 != lo1 or hi0 != hi0 or hi1 != hi1:
        return float("nan"), float("nan")
    return max(lo0, lo1), min(hi0, hi1)



def _trapezoid_cp_sr1(model: dict, w: float, t_c: float) -> tuple[float, float]:
    """相对 T0=25 °C 的显热/显熵增量；覆盖外或跨相界返回 (NaN, NaN)。"""
    if not (math.isfinite(w) and math.isfinite(t_c)):
        return float("nan"), float("nan")
    if not (0.0 <= w <= 1.0 and -50.0 <= t_c <= 125.0):
        return float("nan"), float("nan")
    if t_c == 25.0:
        return 0.0, 0.0
    a, b = (25.0, t_c) if t_c > 25.0 else (t_c, 25.0)
    inner = [
        float(k)
        for k in range(math.floor(a) + 1, math.floor(b) + 1)
        if a < k < b
    ]
    nodes = [a, *inner, b]
    cp_nodes = [_evaluate_property("cp", w, t, model) for t in nodes]
    if any(not math.isfinite(v) for v in cp_nodes):
        return float("nan"), float("nan")
    dh = 0.0
    ds = 0.0
    for i in range(1, len(nodes)):
        t_prev, t_cur = nodes[i - 1], nodes[i]
        dt = t_cur - t_prev
        dh += 0.5 * (cp_nodes[i - 1] + cp_nodes[i]) * dt
        ds += 0.5 * (
            cp_nodes[i - 1] / (t_prev + 273.15)
            + cp_nodes[i] / (t_cur + 273.15)
        ) * dt
    if t_c > 25.0:
        return dh, ds
    return -dh, -ds


def _sr1_phase_status(model: dict, w: float, t_c: float) -> str:
    w_f, t_f = float(w), float(t_c)
    if (
        not (math.isfinite(w_f) and math.isfinite(t_f))
        or not (0.0 <= w_f <= 1.0)
        or not (-50.0 <= t_f <= 125.0)
    ):
        return "outside_domain"
    freezing, boiling = phase_limits(w_f, model)
    if not (math.isfinite(freezing) and math.isfinite(boiling)):
        return "outside_domain"
    if t_f < freezing - 1e-9 or t_f > boiling + 1e-9:
        return "phase_invalid"
    return "single_phase"


def _evaluate_internal(prop: str, w: float, t_c: float, model: dict) -> float:
    if prop in PROPERTY_NAMES or prop in _DERIVED_BASE:
        return _evaluate_property(prop, w, t_c, model)
    if prop in ("dh", "ds"):
        dh, ds = _trapezoid_cp_sr1(model, float(w), float(t_c))
        return dh if prop == "dh" else ds
    raise KeyError(f"unknown property {prop!r}; expected {list(PROPERTIES)}")


def evaluate(prop, w, t_c):
    """统一物性入口：域外/相态无效返回 NaN。"""
    return _evaluate_internal(prop, w, t_c, _load_embedded())


def evaluate_checked(prop, w, t_c):
    """统一严格入口：域外/相态无效抛出 ValueError。"""
    _require_property(prop)
    return _evaluate_checked_base(prop, w, t_c, _load_embedded())


def evaluate_all(w, t_c):
    """统一批量入口：返回六物性 + nu/alpha/pr/dh/ds + phase_status。"""
    model = _load_embedded()
    values = _evaluate_all_base(w, t_c, model)
    values["phase_status"] = _sr1_phase_status(model, w, t_c)
    dh, ds = _trapezoid_cp_sr1(model, float(w), float(t_c))
    values["dh"] = dh
    values["ds"] = ds
    return values


def evaluate_props(w, t_c):
    """标量六物性快速入口；逐项与 evaluate(prop, w, t_c) 结果一致。"""
    model = _load_embedded()
    w_f, t_f = float(w), float(t_c)
    nan = float("nan")
    out = {prop: nan for prop in PROPERTY_NAMES}
    if not (math.isfinite(w_f) and math.isfinite(t_f)):
        return out
    if not (-50.0 <= t_f <= 125.0):
        return out
    vol = _vol_from_mass(w_f, model)
    if not (math.isfinite(vol) and 0.0 <= vol <= 100.0):
        return out
    freezing, boiling = phase_limits(w_f, model)
    if not (math.isfinite(freezing) and math.isfinite(boiling)):
        return out
    if t_f < freezing - 1e-9 or t_f > boiling + 1e-9:
        return out
    props = []
    for prop in PROPERTY_NAMES:
        lo, hi = _coverage_limits(prop, vol, model)
        if not (math.isfinite(lo) and math.isfinite(hi)):
            continue
        if t_f < lo - 1e-9 or t_f > hi + 1e-9:
            continue
        props.append(prop)
    if props:
        values = _evaluate_props_values(tuple(props), w_f, t_f, model)
        for prop, value in zip(props, values, strict=False):
            out[prop] = float(value)
    return out


def _nan_array(values):
    return _np.array(
        [_np.nan if v is None else float(v) for v in values], dtype=float
    )


def _interp_nan_np(x, xs, ys):
    xs_arr = _np.asarray(xs, dtype=float)
    ys_arr = _nan_array(ys)
    x_arr = _np.asarray(x, dtype=float)
    out = _np.full(x_arr.shape, _np.nan, dtype=float)
    inside = (
        _np.isfinite(x_arr)
        & (x_arr >= xs_arr[0] - _VOL_EPS)
        & (x_arr <= xs_arr[-1] + _VOL_EPS)
    )
    if bool(inside.any()):
        xc = _np.clip(x_arr[inside], xs_arr[0], xs_arr[-1])
        vals = _np.interp(xc, xs_arr, ys_arr)
        # 与标量 _interp_nan 的 1e-12 锚点吸附一致，避免往返换算 ulp 噪声。
        nearest = _np.argmin(_np.abs(xc[:, None] - xs_arr[None, :]), axis=1)
        near_anchor = _np.abs(xc - xs_arr[nearest]) <= 1e-12
        out[inside] = _np.where(near_anchor, ys_arr[nearest], vals)
    return out


def _phase_limits_np(w, model):
    """按质量分数向量返回 (freezing, boiling) 数组；域外/缺测为 NaN，与 phase_limits 同口径。"""
    w = _np.asarray(w, dtype=float)
    vol = _vol_from_mass_np(w, model)
    surface = model["phase_surface"]
    inside = (
        _np.isfinite(w)
        & (w >= 0.0)
        & (w <= 1.0)
        & _np.isfinite(vol)
        & (vol >= 0.0)
        & (vol <= 100.0)
    )
    with _np.errstate(all="ignore"):
        fr = _interp_nan_np(vol, surface["vol_pct"], surface["freezing_c"])
        bo = _interp_nan_np(vol, surface["vol_pct"], surface["boiling_c"])
    return _np.where(inside, fr, _np.nan), _np.where(inside, bo, _np.nan)


def _coverage_limits_np(prop, vol, model):
    coverage = model["coverage"]
    xs = _np.asarray(coverage["vol_pct"], dtype=float)
    item = coverage["properties"][prop]
    lo = _nan_array(item["lower_c"])
    hi = _nan_array(item["upper_c"])
    vol = _np.asarray(vol, dtype=float)
    n = xs.size
    out_lo = _np.full(vol.shape, _np.nan, dtype=float)
    out_hi = _np.full(vol.shape, _np.nan, dtype=float)
    mask = (
        _np.isfinite(vol)
        & (vol >= xs[0] - _VOL_EPS)
        & (vol <= xs[-1] + _VOL_EPS)
    )
    if bool(mask.any()):
        vc = _np.clip(vol[mask], xs[0], xs[-1])
        i1 = _np.clip(_np.searchsorted(xs, vc, side="left"), 1, n - 1)
        i0 = i1 - 1
        snap0 = _np.abs(vc - xs[i0]) <= _VOL_SNAP
        snap1 = _np.abs(vc - xs[i1]) <= _VOL_SNAP
        snapped = snap0 | snap1
        node = _np.where(snap0, i0, i1)
        out_lo[mask] = _np.where(
            snapped, lo[node], _np.maximum(lo[i0], lo[i1])
        )
        out_hi[mask] = _np.where(
            snapped, hi[node], _np.minimum(hi[i0], hi[i1])
        )
    return out_lo, out_hi


def _vol_from_mass_np(w, model):
    comp = model["composition"]
    rho_w = float(comp["rho_w20_c"])
    rho_eg = float(comp["rho_eg20_c"])
    with _np.errstate(all="ignore"):
        return 100.0 * w * rho_w / (rho_eg * (1.0 - w) + w * rho_w)


_SR1_NP_CACHE = {}


def _sr1_np_cache(model):
    cache = _SR1_NP_CACHE.get("entry")
    if cache is None:
        coefs = {}
        logs = {}
        dims = {}
        max_w = 0
        max_t = 0
        for prop in PROPERTY_NAMES:
            spec = model["properties"][prop]
            dw = int(spec["degree_w"])
            dt = int(spec["degree_t"])
            max_w = max(max_w, dw)
            max_t = max(max_t, dt)
            dims[prop] = (dw, dt)
            coefs[prop] = _np.asarray(
                spec["coefficients"], dtype=float
            ).reshape(dw + 1, dt + 1)
            logs[prop] = spec.get("kind") == "cheb_log"
        cache = {
            "max_w": max_w,
            "max_t": max_t,
            "coefs": coefs,
            "logs": logs,
            "dims": dims,
        }
        _SR1_NP_CACHE["entry"] = cache
    return cache


def _sr1_basis_np(cache, w, t):
    x = 2.0 * w - 1.0
    y = 2.0 * (t + 50.0) / 175.0 - 1.0
    return (
        _cheb_basis_np(x, cache["max_w"], "x"),
        _cheb_basis_np(y, cache["max_t"], "y"),
    )


def _sr1_prop_np(cache, prop, tx, ty):
    coef = cache["coefs"][prop]
    dw = coef.shape[0] - 1
    dt = coef.shape[1] - 1
    with _np.errstate(all="ignore"):
        z = _np.sum(tx[: dw + 1] * (coef @ ty[: dt + 1]), axis=0)
        if cache["logs"][prop]:
            return _np.exp(z)
    return z


def _eval_many_prop_np(model, prop, w, t):
    cache = _sr1_np_cache(model)
    dw, dt = cache["dims"][prop]
    tx = _cheb_basis_np(2.0 * w - 1.0, dw, "x")
    ty = _cheb_basis_np(2.0 * (t + 50.0) / 175.0 - 1.0, dt, "y")
    return _sr1_prop_np(cache, prop, tx, ty)


def _eval_all_props_np(model, props, w, t):
    cache = _sr1_np_cache(model)
    tx, ty = _sr1_basis_np(cache, w, t)
    return {prop: _sr1_prop_np(cache, prop, tx, ty) for prop in props}


def _sr1_base_mask_np(model, w, t):
    w = _np.asarray(w, dtype=float)
    t = _np.asarray(t, dtype=float)
    basic = (
        _np.isfinite(w)
        & _np.isfinite(t)
        & (w >= 0.0)
        & (w <= 1.0)
        & (t >= -50.0)
        & (t <= 125.0)
    )
    vol = _vol_from_mass_np(w, model)
    basic &= _np.isfinite(vol) & (vol >= 0.0) & (vol <= 100.0)
    freezing, boiling = _phase_limits_np(w, model)
    basic &= (
        _np.isfinite(freezing)
        & _np.isfinite(boiling)
        & (t >= freezing - 1e-9)
        & (t <= boiling + 1e-9)
    )
    return basic, vol, t


def _sr1_coverage_mask_np(model, prop, base, vol, t):
    lo, hi = _coverage_limits_np(prop, vol, model)
    return (
        base
        & _np.isfinite(lo)
        & _np.isfinite(hi)
        & (t >= lo - 1e-9)
        & (t <= hi + 1e-9)
    )


def _valid_mask_np(model, prop, w, t):
    base, vol, t_arr = _sr1_base_mask_np(model, w, t)
    return _sr1_coverage_mask_np(model, prop, base, vol, t_arr)


def _valid_masks_np(model, props, w, t):
    base, vol, t_arr = _sr1_base_mask_np(model, w, t)
    return {
        prop: _sr1_coverage_mask_np(model, prop, base, vol, t_arr)
        for prop in props
    }



def _is_scalar_pair(w_values, t_values):
    if isinstance(w_values, (int, float)) and isinstance(
        t_values, (int, float)
    ):
        return True
    np = _ensure_np()
    if np is None:
        return False
    return np.ndim(w_values) == 0 and np.ndim(t_values) == 0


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
            values[prop] = (
                evaluate_checked(prop, w, t_c)
                if strict
                else evaluate(prop, w, t_c)
            )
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
    if _ensure_np() is None:
        ws, ts = _batch_lists(w_values, t_values)
        if strict:
            return [
                evaluate_checked(prop, float(w), float(t))
                for w, t in zip(ws, ts, strict=False)
            ]
        return [
            evaluate(prop, float(w), float(t)) for w, t in zip(ws, ts, strict=False)
        ]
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
        if bool(valid.all()):
            vals = _eval_many_prop_np(model, prop, wf, tf)
        else:
            vals = _np.full(wf.shape, _np.nan, dtype=float)
            if bool(valid.any()):
                vals[valid] = _eval_many_prop_np(
                    model, prop, wf[valid], tf[valid]
                )
    if strict and not bool(valid.all()):
        idx = int(_np.flatnonzero(~valid)[0])
        evaluate_checked(prop, float(wf[idx]), float(tf[idx]))
        raise ValueError(f"invalid input at index {idx}")
    if shape == ():
        return float(vals[0])
    return vals.reshape(shape)


def evaluate_all_many(
    w_values, t_values, strict=False, include_integrals=False
):
    """批量返回六物性 + nu/alpha/pr 的列式结果。

    安装 numpy 时返回 dict[str, ndarray]；否则返回 dict[str, list]。
    include_integrals=True 时额外计算 dh/ds（逐点积分，较慢）。
    """
    if _is_scalar_pair(w_values, t_values):
        return _evaluate_all_one(
            float(w_values), float(t_values), strict, include_integrals
        )
    if _ensure_np() is None:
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
        if strict and not bool(valid.all()):
            idx = int(_np.flatnonzero(~valid)[0])
            evaluate_checked(prop, float(wf[idx]), float(tf[idx]))
            raise ValueError(f"invalid input at index {idx}")
        if bool(valid.all()):
            out[prop] = raw[prop]
        else:
            out[prop] = _np.where(valid, raw[prop], _np.nan)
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
