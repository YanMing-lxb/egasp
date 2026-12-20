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
    "CONVERSION",
    "DATASET_ID",
    "DERIVED_NAMES",
    "MODEL_VERSION",
    "PROPERTIES",
    "PROPERTY_INDEX",
    "PROPERTY_NAMES",
    "UNITS",
    "evaluate",
    "evaluate_all",
    "evaluate_all_many",
    "evaluate_checked",
    "evaluate_many",
    "evaluate_props",
    "evaluate_props_many",
    "evaluate_props_scalar",
    "evaluate_prop_many",
    "evaluate_prop_scalar",
    "evaluate_rows_many",
    "evaluate_rows_scalar",
    "metadata",
    "phase_limits",
    "valid_range",
]

_EMBED_DATASET = "egw.sr1"
_EMBED_VERSION = "0.1.6"
_KEY_PREFIX = "egw.sr1|0.1.6|embed-v1"
_DIGEST = "23729260f0044851e62b232d0ba522ad5c440e338f61a387b3e67fed8da40929"
DATASET_ID = "egw.sr1"
MODEL_VERSION = "0.1.6"
CONVERSION = {
    "rho_w20_c": 998.4004207139702,
    "rho_eg20_c": 1113.5904476903281,
}
_PARTS = (
    b"xb6guc9s|g=m`gC5R7CMX{+Ca1MQJ_*!&)8Kz7<<wf(p7S*!OJfTqW>>^qlwGs>RNy%d60G#xJS)686o@M}!6xDeOY)iYFW(!w)$IGl4qb5Rx&$UvY{i#MQ0B0;w?V&N}ft0QU6MFMvg_x(X>k^}#(N-+c|zJhi$U&8YApcS2drdfMTszdxEbBnGa2D;rk&zH~d3NV8e&LV^b(M>3ol>|?*Dn+(O;CmMrx0I!N+2jk+lUQ|vL?}MvBloQeEGxjvclY3*tNxC<YWeMXl%h8PkHLjjLIUkhboToSjeG{ht){4BJJzu-B0U_qQ!Rwex)>jUEyOgnA!16PRIlhLAcDYF6jun<xd#uZL4K(_i<SxZ=suVchVgnDoGzP6D}4yF=e>3<!_H1`cdJ>fhltndr4S<2#&!I3apzp%>;)~z$2e1P#p5&IF)-+#AhLz|BxjsA1iObuj<EDYUKX!y6ky01vaF?rZ^t=3d;P$r_G*EqaL>*$%X%U+$kMmfKER`J0o3z8w0&)p`Vsdcev_2(O@oEI*Eq1d$p8Sxw)Bb#XJ4ytLT5<Rp1O^xBvWbr>$Kz4$};yCxQe@+K(i1_%u~=vD3Nap{@@?}^Rd$TUBwUoKbr{&2Fr{7<X9tBDg(x74)jr+QQw4?r<f>QBoXK+&YRo3t*N=O^PsChvsfB|_P{y9=CJNs*aLq+6z10$Sin(JMA$Wxj+yUe$iXxLxxN?*X}A`|!iDaBSkj~?+^mK)Col*f1z9*z=cL(1)g>HN4GJb4+C8O_g7e;nnL8}$0~?8F@@Fu1zGLZ>@VtCv$ejhhomla=Kx?u|oI87q-8p=~;aD20h6<UHwN&t|1IcwKCYFD`nXnVR`;o{<b4ye!owBuX44IJ1lD@(#ADHL?w+S0=No5vspknx!LTsk@vXOxv7xjwq`n!DBEHj*Nzy$738J#Ms$&xa9D5|>ZG1j(o9H^E$Fl{&UuTh5N^(fiQSl-dTQZBQjF+o7;FVILl|Ms@2+n5u^^_1B(s^<-~J9PZsX`R^JismvTws5zKkj;i3l5t*e=qz2Bqd5aruUg273<JtyKw9`FZ=i_>N-E*3&95yT60WpJZ$4Aqe4)b*t$+JHvDMNbJ<*NB9pC=gmLLKl&PFKWmRYW1E45mpRyV09Oi{jKMkI`3V&PtQwl1E4_sUZPu3!hyuF1f-8tlUgCLnvK`lIWS8L0%8F=qFKiUj{m`ih1-&G?uy^;iGO4N`P%Qnk9PGVHA!8xO+|2GHlL$a$$%lX|Bw(4_Gtq!V~=a%EWEVmoICo{-#yDV=xYZ&AuOGzA1-mkV%Y{=z3;S#6;@cWPlc$wK+rE5!!KR`+{RugR?H_ILwfYn7xz6QCkssF0{*imPHt3OWw{;msGk+QX^G>^``?VRloa4zpAAOk8(ey}H$!ZuYjLq4TIFlEM2oh(7WQyCO!W80_Nf2E@&_6S6!)_`pNerwq*mY_@M|mR50eqTu#FSeV5-CojnQ<w?}^>^L$WKuqt2jo$L7=1$&VW@V$8v4q!idh#(fW^PI<`r;fl54{%wch0W{Pxr0!i$2)nUtE!>a?Inl>@h70HCsmrfj=jFJ^QV5Th?GcftTuGLXvk-RL6agc3c%7o-r;6<d+wqPgQ;il27tS@k}gvkzt^V4SDgSkGlz$wv&js_>Tkrl-;274&J9MD8ydaxa0nnS28TRL1*2)_ST#t^qvh7iPkV>I9;#SsZcONqQ1G^Pe=We>EJ9Y9>vsWh$?I&<H@YZ!?}5LD%Zz%oFIccy+GXD^2j)IQMM|R@~f06L^2x5O@Bmf7Y=rj!w7SqVd3pzmi~6>xWu9mt?K5aN)!>eMM6L)2Fw",
    b"A;jtC8PuqoLPip@iqsbCX70<uL<fg407ux66JB#FY2-Dd#OAZO8ZVlGq;1Hd2xk*;Z0#vp<FqA&S^!{1N&US)#MU^qj`)@!L6rmcguMT3p{eX?&13Bs*%AKj&ExrcXo;WqJ{ls$uOE@b?f*X%_wWjV24(Pxs>=GpeZ!Ji1uPy=``PN)J>xY|fx-@h&eqiZ@4kgiWA%jTL#k)ur>L`rXBncB!d8ljIUZGg{qhLjFsH-+??ArOADcuv7wtly_OBw9o->breSn1-#Wno<kjk5vlBY^Zmuq7)uapzTfs2;i?=+tFnwzK&Ac|pl#m+p~o1tI}B5vhBa*hWUk!T4ROqPaa!kZ<}DD(QWLwLvXc2=^W4t9*V7s%mY-8sLLEG2&6OTiVzC(wo>)m=f#F*TzVY!!G#r+2e&1#(Fymil>6>qov+o24m56GQPH14cwOyfl+f@WqjQ*YEujJB7!qCK9t9CLc&nlj#@%*_{rn5u_%WiMA8NLoQaFbx*370(4M@$^K$ep(8R&-5W8;I>PcrGb$a@V`zS*JG$^CE9)Mgm&pj&v5pBL?l-&qjuJEzM|p+sZw!;U-`3hCN3aFBquw7pFX%zOk1r?U>AQ#>xZ+^1=S{MbUcwGj$*zR+cJ_LrdOIUrUMvfXP0D2@51wY1OeZL?1D?aig#<7j(IaUQwy*$0e}MS<%N@Eh2@5wQt*h%I(ljSmCx=J&-a_{O8-~rPp|}qr873=G+w?y{oixb!*%{q&GN6P60r@ApyV!qu%L++&ArFcmUX4*npv|NdL!yT&mZ7F@rC{2xHy|wspnxAbfstYO4r&KS9JqR2*BG&LfaGU+CLQ(#rw(B)>0bmit*yv2$1_s91L?gKZ|lW@CHY6>Li4th9{F!XJ*SRub*Bl&6H?b-o!VYt(MO9}Q<d2fe-Jo8+bIB>?5OER<uMdLG0uS^WuhQ#+#u!(d{0~atdi59dn*2suXMbF@RktoaQ!CHL<hOvem{dh)H1N<s9)LYcL)Xx{Yw8GU}$NUs7IGtW<aFe++eat3IP=(qfVuG*r>4{bDqX@PDYa~RZ+XYQaht^BObih0+WaC9XZg&;&-&697Y<fKvu&1;F}e4Uk`nvl<!p67jT7@X3P=W2N7NOAtDG;4s3!z7Ebu4dvg?s_-F<a(TZ+J-*$*y9e}0b9^p?ZbA3M2v3F5I2dO~*V(j4@Tyt0B2MX-(!XxXnE7SvI|0n8MAi^~5_T-+L$?Fd*sOxJ?RP|F2MS5GNkehIu`=emnd4wJ6VmMBdfo_vtv~^asrCNL(tVej*Q5yoHO{hK=K!<QPQ;b1kK|mXU;MbOdqik%NX<}m~S^rVb?1u=9it5H<W>qEDZ#7bpD0vbyD3nA3YC=b4(U3!1E%jadHtFec*7bzelOQ&%>w6+txEgbxv?g840%KCvLfS{&0F%!2tcHA3co?u)C7{MtBj;%kyolsH&46zq1;(f4`g+8ikK;_G`LAV10Sp%M?EVA!+f+&u(oT@N8pKp005jzDS?YAz3f9endcgwHcHBqnHRnJcre5zk|E)73S#=!I;*>)3uMlX^jielmwoLrmG%~8XIVQUPPh{ua8zP&F?j;w=e0t#%Y@ifncW{3#HTtX~g|=6|Vob;ob{s(4l5V>60?BWyN=HPs<^a~PEso0hEE4Tu$+Y-UU3CN15@5GYqI40>g^uhhm?JQxh6oc7W{*a;^k0`2?c#+^=KUhKvS3{M!<&ab%LM%hf`>ifZ^|1HTMz#VZxIZN@`IvLSvah0g4_l}6Rfut+J4y`6ox;q(`x$aB4&Aa%G6!{mfVcqtjQh_6wdjrC2rb??~PI>aDk}B+?y7<I2$Y$CHw",
    b"pyUllK~QWD6Jzj<1BqyoS!?0$OYLDNt4m%FVj+!$e3MFHCMV+zD_y3i!db{DNaU19p&_<lAuhVGlHPDFCG5{JNVhmHRcT?a$lgrEEsfEWOLA(-1#Ri;$~hB@O!jBcf!x6M3Gy$4jZJeEU%4)Ho&GL_Q+AIwYy!Jbdbg<j?;wlejkqv<tJ41$C_jw_!sC#_ZAblq*Iwn+_aZC9XB@{I+yRH?&@+P(2#<2X$%5I<Vhmu>p~F#kVb~h|aSM7?+DZ8B>0rxJsY6;B@w?yGp10)9N1U%;$gsbkVv*}-^7oznbdutnUOvpI4+O%Z@j5_EE0I&Y6gjF*d+v%^(syr60L`X;!i1b(j^;>@WeU0IH0x`>%D?piY+(YN2&66P!Fbl93J7PUq__*&Ox4j%6*J=J^l9H!oBQXKg`F^$mRwi!yNF4wJhx^NK*A;aG4my?Jf@Yo@Y_Pl2I#|LsXnJR)R<#qhIJ`(5c}#869=J0bf2ak<V2?2ajwFqz*Kr?Pdl&OAll#XIDNdNA*8l^D|IOw-*TD*!d@3HqMV3{J{R7-3qd%zJtAj7TTOCrd6Iv~-$$d5^u?G`nPmXmL(;$25cQPKS$CRtT-kOy<7wbX3Ei%_V~Al=%BB%!*_L$$Ha?Zwyz*~1S_r{Iz>axi)Ceohhi<pykvi{(6kceViAmZsDZ;Q-bL?WeKoYmuB}Y@Qg*);^0?(!dH4{|D@H~ow>zaQA;~Bz-$V6k1eiPB}{Swbo{zPknl$iP{&~xI$$5(_N-LW`HWP|c@xrBNHx%=<JtXYORZT%l!p^qqlbpCHI`DR!=;Mx?~VRYO??&&Xv1mjOLZ7U1+*pT?9EDkr12CTS?)-N{MYZ}k_e^X=)5yV=A3$5n*C13MT13vZ$->ftSwneHSn(%YH<MVwZiRcZjhPLoCE{;}cpi+lf#dmufVjCm`3c3}zlSzCgo_&!*CYS+q7(jRhLz(9(W;j9&r@IVY#TEX34G6*frIA->CU`ZNC~hv@*8P{*Rp9BK$%_KXC9n<JKy6|?Olb@g&uvj0`&4gua!bDB@)GcrG7V&x-IL@_jnDv|D-OADw_05+9NLXv2*RSrS8Pgl<%0$GC}Wf@luuwQcK;rlXXrGH=uS@03z~rbd~Q;zS#!YccgN`x_;TgsZWaXi%of%b`>jIiK0R|>tR-tyKr$yzAa=riGIjOAZa}pc7~TqcVjSm2kde8X>uc|f8W2PCiDA({bbu0mQ^$EcagSz$DfTt)5{PA!A*GwDDz$NtN$&Z9TEY$JglJ1|5J)C;D@DoNv&#VC0@`i#&nf=b-U9oG2Zeu<K*K}!jc;atsR55!EWc(@QgZbIOO`2|<H2TfGC(sh!=KC`!a*=L<?nbXtGSwlR&laI;Be-=7Vc18*TOYwApi%p&4fg-9uiu$E|;ijW5Rjz?un;p8;?V-wUZCf!+MFtO$>4qnrv`hxrN&+aUPVcvarwgN)eHST86zcogXzELs=%6nRvB7Xlu?;*yN(*@5M|Hew6q33Zps8b4<5)ePpx|ao<WIL!5O2#Gn?r;<gPccr_F0UImGUg$ugen8XS^hzs(d;GFj5s{EN4W?#d=6p3B83^{un%&F6n&X^hQ_k4UNmEcmcq#8<754Rz{yFL;!$Y21Bk!1NaIcgBy7_GOBQ(*f$t6`l2PF-a0HL6*JhQ@+)9IjMt+^JskwU2CbJd2@g48o0^6lop)F7<k4x=<TW&{`Zd;~2{!k(2NJ^s`)W>x1J=7NaF4?nr<>nZKJ74IcvS_HvwqfZ@uI>bzD`_3x0KV}ylr-lV+9)aw{C>212oPe;*O^o9BAb7QAD8a%BX1+Ai5q?n`u5zMY8Y=-",
    b"R0D$&MJ!+GHe7s=^tEv6Za+W|p__<vRh-c{UWqjTlUN_L1F*VknpR}}RGr=09#M2qEe?@hF1hSu(9U8+_3|W2!9qL#anhW@*(GQ7(Mtzl=0o{Fk7^oI_C^m+`_)+Z!n1^WF=n{Ew80KgerzFC8o6@cA}1Se_e}100HMSnl3c|~D`@=wVU)7LS#Ban#Z6Bt+IK!Fen*f$wG!(+hrE&>)r1uT8ykU*b0X4W2O?<-T*JPGMh-jb1PUC!^2otq;Pz&+M@Wg}SO|uiDd%f3f$BYFVfB(i(WY0(&-lIh5wvq_rr>cE?Y!pS!4&gom8Lf!WR~LyT%PS=6DF|Dvs5Z6W_<W$>8Fn{v%s*#>f5EKT>Ib+9MukoQSD)2-`T{_JkWd{DEphG;+mRjz`!tu8u|Sj52M6Q=uqc9KcJ=MEwLWXHF^yO(QI9^vLzEHo1{&@HY>j;YrX)2A5_l0s!tCobK9NfQs-jb3C=6_W24a0rH8umw$sF54#@Hvw+erMtFqAB`>EV1&E%nbQ?oIi(JoPnJZ+BmYz6FGvV3bfWP<vIWg4u01d<w;Ms0OpIynR$+=wCF-PYrZVtbNPk@dR3O}F+a!GMw=Vi}1$2aIJWD&$z9>|9T&PkVz12yFGwxA)U5T#DJA>kq<PeiQYz)&)SMTX|AE#lgB?*R2pP)Tee)My^F?r>IUYDd+-2aUx(493%>sZgp0ZeCYEUrYr*WZ9Y(Um&%v24@R@}fZ{)1Ji9VJhV7!*x;m*KGd-=(&p(+Y2awxx1bN*1`vDuPk-VWw*Q-hH;-EC!06r7FiwYW>lN|nMWxC}0GD?zn5K64^kG#U*2p<?6rXop~$WBD29Av(A4&?-$c-n4_A$&IxEX;Ss(_X!O{Sc*f=}yjBTK~|pE#>vBg~_LO%$_KtDX3dLRM=8#c-Um2<8f^1=!S+{=sWq0Yw2a4F|(muu_Cs<G8*-S4b|K6jY~Q@%#E_R@FT~DlZg#d{0+7gR2KM4K`FDYrC$!ABL&vT5>~r6gH|FE-XL<rk<qW^Wgsw&W=2pTmfOVXCEBX-A@0r5DGFy#+A={b(j`4Y5!@exgjxcCuBYgE_MSk<v6dcoj5_2$gnaU!&fLHd-G-IA;G&3$30$m{f$k5xS;YjNhr^DVf3grPU1h!dz{8!_{ZF(9ns<&Y^KH7hV*lFkPy;?-Ct#Ny>_3f|s3I;AL85ue9OGqcJ8)mDz5H-0QmB<^btaus_pK9rn--*87pxcau*isg(go~$-T0;*&Z-T~jqROXmz=9WmOAt^y`Y21?@D?Ds$?Wp*dBq4CQIzNv(Ymc0G-z)vQRwba#+avrJpHL6!vfsFAgRD;%KDKy=G|z8GImbHj{g@PXBc8kgod_8GP(^IzXk6ZGjXL6C9XoV(?5wrmHh?Zo+_{ZcebCO;ai{@VKx47XJ9<6+vC(YCu_CBkBSM$gh*|#FvvjX;f7C{!?fSMIKRwR|Uuq(;0}~!j)Hsb_2nCJnB4PURmAX9+#tr0=GMjxHXiFyHc)$A#2`dKzCmHvbZcAb4uH=Z&LNO^-MdQjJvmYNu+7w9Pv3^z8vWw2%A(vIRXB*0RG#d5+QOUW|pP>E!h#PjL06G$_NA$#VEd#-!u^m5_VY1PQsz)qWRYUCqzr+xVM~gFQWlY4$yz|suhnp`&J^MPs;|J>g7G-S8^t+3#M%u7!Zpmq=XfGL>ux&N)H^EL|7xg4nb>IG}K=DQK=VP^a_-YtPk|_5D*EPludXP@ynt&oFs4079!-O8h~Ht5ft1rTL=N7vqrR}h%7;^S}w3N0gb$z5(8nQ6l--|VeYB_QC?B)zUc6Y)BCQ;G7BO7b9*&KQ2_P",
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


def metadata() -> dict:
    """返回只读内嵌模型元数据（含版本、覆盖、相界锚点、参考态与属性系数）。"""
    return _load_embedded()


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
        if tx.shape[1] == 1:
            weights = tx[: dw + 1, 0] @ coef
            z = weights @ ty[: dt + 1]
        else:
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


PROPERTY_NAMES = ("rho", "cp", "h", "k", "mu", "s")
CORE_NAMES = ("rho", "mu", "cp", "k")
DERIVED_NAMES = ("nu", "alpha", "pr", "dh", "ds")
_DERIVED_BASE = ("nu", "alpha", "pr")
PROPERTIES = PROPERTY_NAMES + DERIVED_NAMES
PROPERTY_INDEX = {name: i for i, name in enumerate(PROPERTY_NAMES)}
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
    dh, ds = _trapezoid_cp_sr1(model, float(w), float(t_c))
    out = {prop: values[prop] for prop in PROPERTY_NAMES}
    out["nu"] = values["nu"]
    out["alpha"] = values["alpha"]
    out["pr"] = values["pr"]
    out["dh"] = dh
    out["ds"] = ds
    out["phase_status"] = _sr1_phase_status(model, w, t_c)
    return out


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


def valid_range(w):
    """单一浓度下的有效温度区间 (lo_c, hi_c)：六物性覆盖交集 ∩ 相界；域外返回 (nan, nan)。"""
    model = _load_embedded()
    w_f = float(w)
    nan = float("nan")
    if not (math.isfinite(w_f) and 0.0 <= w_f <= 1.0):
        return nan, nan
    vol = _vol_from_mass(w_f, model)
    if not (math.isfinite(vol) and 0.0 <= vol <= 100.0):
        return nan, nan
    freezing, boiling = phase_limits(w_f, model)
    if not (math.isfinite(freezing) and math.isfinite(boiling)):
        return nan, nan
    lo = freezing
    hi = boiling
    for prop in PROPERTY_NAMES:
        c_lo, c_hi = _coverage_limits(prop, vol, model)
        if not (math.isfinite(c_lo) and math.isfinite(c_hi)):
            return nan, nan
        lo = max(lo, c_lo)
        hi = min(hi, c_hi)
    if lo > hi:
        return nan, nan
    return float(lo), float(hi)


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
        if tx.shape[1] == 1:
            # 固定浓度批量：先对浓度方向收缩成 dt+1 权重，再做一次矩阵向量乘，
            # 把 O(dw*dt*N) 降为 O(dt*N)。
            weights = tx[: dw + 1, 0] @ coef
            z = weights @ ty[: dt + 1]
        else:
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



def evaluate_props_scalar(props, w, t_c):
    """按指定物性子集原始标量求值：返回 tuple 顺序与 props 一致，不做域/相检查。"""
    return tuple(
        _evaluate_props_values(tuple(props), float(w), float(t_c), _load_embedded())
    )


def evaluate_prop_many(prop, w_values, t_values):
    """单物性原始批量快速路径：返回与广播输入同形状的 ndarray，不做域/相检查。"""
    if prop not in PROPERTY_INDEX:
        raise KeyError(f"unknown property {prop!r}; expected {list(PROPERTY_NAMES)}")
    if _is_scalar_pair(w_values, t_values):
        return evaluate_prop_scalar(prop, float(w_values), float(t_values))
    if _ensure_np() is None:
        ws, ts = _batch_lists(w_values, t_values)
        return [
            evaluate_prop_scalar(prop, float(w), float(t))
            for w, t in zip(ws, ts, strict=False)
        ]
    w_arr = _np.asarray(w_values, dtype=float)
    t_arr = _np.asarray(t_values, dtype=float)
    if w_arr.ndim == 0:
        model = _load_embedded()
        shape = t_arr.shape
        tf = t_arr.reshape(-1).astype(float, copy=False)
        vals = _eval_many_prop_np(model, prop, float(w_arr), tf)
        return _np.asarray(vals, dtype=float).reshape(shape)
    w_b, t_b = _np.broadcast_arrays(w_arr, t_arr)
    shape = w_b.shape
    model = _load_embedded()
    vals = _eval_many_prop_np(model, prop, w_b.reshape(-1), t_b.reshape(-1))
    return vals.reshape(shape)


def evaluate_props_many(props, w_values, t_values):
    """按指定物性子集原始批量求值：返回 (len(props), *shape) ndarray，不做域/相检查。"""
    props = tuple(props)
    for prop in props:
        if prop not in PROPERTY_INDEX:
            raise KeyError(f"unknown property {prop!r}; expected {list(PROPERTY_NAMES)}")
    if _is_scalar_pair(w_values, t_values):
        return evaluate_props_scalar(props, float(w_values), float(t_values))
    if _ensure_np() is None:
        ws, ts = _batch_lists(w_values, t_values)
        rows = [
            evaluate_props_scalar(props, float(w), float(t))
            for w, t in zip(ws, ts, strict=False)
        ]
        return tuple(tuple(row[i] for row in rows) for i in range(len(props)))
    w_arr = _np.asarray(w_values, dtype=float)
    t_arr = _np.asarray(t_values, dtype=float)
    model = _load_embedded()
    if w_arr.ndim == 0:
        shape = t_arr.shape
        tf = t_arr.reshape(-1).astype(float, copy=False)
        raw = _eval_all_props_np(model, props, float(w_arr), tf)
        out = _np.empty((len(props), tf.size), dtype=float)
        for idx, prop in enumerate(props):
            out[idx] = raw[prop]
        return out.reshape((len(props), *shape))
    w_b, t_b = _np.broadcast_arrays(w_arr, t_arr)
    shape = w_b.shape
    raw = _eval_all_props_np(model, props, w_b.reshape(-1), t_b.reshape(-1))
    out = _np.empty((len(props), w_b.size), dtype=float)
    for idx, prop in enumerate(props):
        out[idx] = raw[prop]
    return out.reshape((len(props), *shape))


_SCALAR_PROP_PLANS = {}


def evaluate_prop_scalar(prop, w, t_c):
    """单物性原始标量快速路径：按预编译标量计划求值，不做域/相检查。"""
    model = _load_embedded()
    cache = _SCALAR_PROP_PLANS.get(id(model))
    if cache is None or cache[0] is not model:
        cache = (
            model,
            {name: _scalar_plan(spec) for name, spec in model["properties"].items()},
        )
        _SCALAR_PROP_PLANS[id(model)] = cache
    try:
        plan = cache[1][prop]
    except (KeyError, TypeError):
        raise KeyError(f"unknown property {prop!r}; expected {list(PROPERTY_NAMES)}") from None
    w_f = w if type(w) is float else float(w)
    t_f = t_c if type(t_c) is float else float(t_c)
    if plan[0] == 2:
        tx = _pow_basis_scalar(w_f, plan[1])
        ty = _pow_basis_scalar((t_f + 50.0) / 175.0, plan[2])
        return _plan_value(plan, tx, ty)
    return _eval_plan(plan, w_f, t_f)


def evaluate_rows_scalar(w, t_c):
    """六物性原始标量快速路径：按 PROPERTY_NAMES 顺序返回 tuple，不做域/相检查。"""
    return tuple(
        _evaluate_props_values(
            PROPERTY_NAMES, float(w), float(t_c), _load_embedded()
        )
    )


def evaluate_rows_many(w_values, t_values):
    """六物性原始批量快速路径：返回 (6, ...) ndarray，不做域/相检查。"""
    if _is_scalar_pair(w_values, t_values):
        return evaluate_rows_scalar(float(w_values), float(t_values))
    if _ensure_np() is None:
        ws, ts = _batch_lists(w_values, t_values)
        return tuple(evaluate_rows_scalar(w, t) for w, t in zip(ws, ts, strict=False))
    w_arr = _np.asarray(w_values, dtype=float)
    t_arr = _np.asarray(t_values, dtype=float)
    model = _load_embedded()
    if w_arr.ndim == 0:
        shape = t_arr.shape
        tf = t_arr.reshape(-1).astype(float, copy=False)
        raw = _eval_all_props_np(model, PROPERTY_NAMES, float(w_arr), tf)
        out = _np.empty((len(PROPERTY_NAMES), tf.size), dtype=float)
        for idx, prop in enumerate(PROPERTY_NAMES):
            out[idx] = raw[prop]
        return out.reshape((len(PROPERTY_NAMES), *shape))
    w_b, t_b = _np.broadcast_arrays(w_arr, t_arr)
    shape = w_b.shape
    wf = w_b.reshape(-1)
    tf = t_b.reshape(-1)
    raw = _eval_all_props_np(model, PROPERTY_NAMES, wf, tf)
    out = _np.empty((len(PROPERTY_NAMES), wf.size), dtype=float)
    for idx, prop in enumerate(PROPERTY_NAMES):
        out[idx] = raw[prop]
    return out.reshape((len(PROPERTY_NAMES), *shape))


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
    props = PROPERTY_NAMES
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
        keys = [*PROPERTY_NAMES, "nu", "alpha", "pr"]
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
    props = PROPERTY_NAMES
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
