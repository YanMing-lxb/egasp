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

_EMBED_DATASET = "egw.tp5"
_EMBED_VERSION = "0.1.17"
_KEY_PREFIX = "egw.tp5|0.1.17|embed-v1"
_DIGEST = "904b5894f404b8b5a1487cbeb71dd602784a96eaf167983d7b4e49f44e28338b"
DATASET_ID = "egw.tp5"
MODEL_VERSION = "0.1.17"
CONVERSION = {
    "rho_w20_c": 998.4004207139702,
    "rho_eg20_c": 1113.5904476903281,
}
_PARTS = (
    b"5;AiI`=TO@SVCaGZpL(v0TLG}18Q}TVMHihe{|DfEeHb{7W}dE+{dh=H={pvoH0=zfKjGR`FXCVOC6G^@e3d{5^l=Gs(L{QN<EJ|W!BdlA;-#0ZFU<@0SI#@Yv~`CHGUMo#$kTuzv#uDSf^sOzc~ThP4@T^y=3({$)SU-NnoHS78`RDrJ>`!40704E~zQ7kd-yW{zcrEb19bMM=hR9mO?xb_%LW&J}8G1Y#aEu;)f<}J4Jn3>OSOnDz}wX<)7eaSBNySLoV@jh2@u-am$T4t1pxF9us6<fU~$4hZ8b1uvVqvyit&zxxG{r4Lo~a7j?+NvrCF1s(tO#)jCgXN6?jUNd&r;`4<?DC7c|~wVF6lOr0ic%bO{;_D_WwN7h1_fY`JvH@tY@Sj=t2DxaDI97LfB0y%gZ?oBeaaN|1iNd!+6@xN?#hY0aIYYNco{F>7gxf866L(pdEjPiBQvBvi~{EVnUEV|i?zRqrucitR&Q;62LBsN~n_rtf<CSyt!P~vb~t;zg9TP71cdJf23ySS4c`Mh~?k{$YFfIIU?aztFkVpf_s5Nu<V75;p(2%#B~KIJjJk8pD_B_`rrN%<+Du%!k{yX5bi2wFE&H!=4(Xf^lIJrQ{Coom=U^>3fg0B7&;OeCr%c(7sQ6NW-^1l0ah>EeUnlV^;YXldA)w2#&0KbK*q?>|PMdjLF}Am{S`ml+TUradLRGzc-y&}{ITN_>-+kX;RD`t1$G+&~txFWB@VU{wMOh2&5jgX_0T2Q)&5$rdgne{?#430S3=!>ASxV(WuFnIw3q&m84u#30W>q=}`lVVaE>9_ugS@I=De_3DEy2eur;Xn6Nt9z7Dly(?!1@!?ht1*Io^4t%H&66U%zXAp!oo}|u#j55qH_p)ETqHp=4@~$3;zcOmy4ilKhy@WPMJP$zo_o%A90k+#1&t>jONgis_?a};l_f16v2Ek{-ucm{*OK1hjR=HQy`2W4j8=CK(hA^};0#{P*=Wt^v`Z*u3F|nj&78Ve|oex6@=A6Nqhni-YlNZ3qPx4w;?P~|%3h`_pi$=nFZ(jP=6KZX38#b=SxnU!iKp07DKv0Ae^4fVioSVvvF>B-Fh_p>RQ!80)MlmEn^ah)9<zz?&BfKSHV1dOy|2ikLH-pS)X1+F?-M#*Rd$`q~MQQ8o{$}7^_lx77FBA!rTmaBHvxxlQ_|z}+JmPTdkU&7C?f@tRg^s?B^tnG$D$M6dcIrur(=j5O?0W_y`{*8KD-$q;0sbEX#ywGerr{*<^W#|Mcn#{Lu^bz7-|{Z{C<tP=u25q9SYCb4%V1lSK1F2qSm@Y3E4oteVR!sj6FrI&`Jb`TbOh`QbQM+rW$kw@cE*s{(m=_|s2X-^dG}a9f7ILiX65kJI~t*z@}-R<<eKg>LoI<t4;vHK?)?TGKjsg?vHS69CHvtS&OF5$2+E5M$T&v?q^|O|+B5Fo`5rP50ae-=K;8RiG+uLW*lT$LOcg%Kt{e9%iA?7O3DQ%oS?-F*6#FT$>%{X!X70$H8Z+tit;Yfj!cAhc8&_la+T&RWMx#BWm4qD|i2x2q>~E+-9ke-0RbCp%G|C>+K(T^CA~$WS(J=R9{g>LBV}sYn=}rV`U}LEm#|y2Evh8tj>z8+9*UvG+6Jh^z!7uLMHyzyQP^jN6js@DZSW6H3ANE{jPd0z-#)1)V#aDII495D;@#P-v|F1RwJbyEh(&Y}^d1rWBuFcvcXvSo4fx+jCzqU+Q_QV!i=B%YXQm<3o_EnokvHxtmFg-JVH~RSE;=#2Mpy6?Z3vq&EVYSR_F&<|ra{Yt*Mm$@h>t3bW@IUfpeujVQ*FjYP2(6DsBdkfW98%s$)$LhktL&$yK9HPq_B1-gx3F-M?hvt(H^K+mwZyjQb@op&W7;EuA&9*8<I^Lu3hso(77*p-@@Nw@D-anmxe1qSkPk7e=HOAi)f|EJ$ry-|NPWNQ38#|B<g<;x34Qr408z&ndOBbjSungY0ayClj#RDU1~Pq$Ps$o>BXY};telEXZ6c^65l<Sz!@!`-y{sv8nHmJy(7FJ<*A{~R`oqlRWQQQ3q%k0_HwbT^gCiwlek9LY<YCcb;<O_Xuw8{zS^e!j5Zw+oL@{e$Fro7quTcu`t3rib6HseYhl}=Cgki78d)AZgc(?b?Nm%D7S6EHU5+P?C{JvQ}R(_nE-K^z0)SdVWR{b(6z|5}UNxZl0!9H=mC^!!P9Vj7a=cOwuiVjHeTn;X<ZSaNRkT13^;1%T|0R`~t9i8(JLD^6$A9RFwH#n!ri+@7K0~v4kpmavTEn|?{xjvj@g9S)<k^?-1f9Ez(rB0Dez)I7mhQM39VSzGMZFhOqtaUoI^);w2&gQ#{kN7eEc^7)!17N%qpgBk6I<dj6GV`&iWEIE~o}*$Sv+K(F^2}&qYq(0poDje(og@E(nS4_B7NTXpkvSZB4n$u3H(p^b&{}HZSw}t*ap?xA+T<)!HR52#KkGHMe*a465Swymt}PdAkQ|I)U58m_H!W)hz2DC~&`-(tCNm$_49AA6vgOeQts}=(B=-2XKr1RMIdga3bbRbp1;F`vDW7}`#73bizpwiVm>(lqHIYoje1|#e1N-E37V-X+j>k^5$G=_e+_QCXtNSvyXG)i@(8Vy5v`WIq6<~x*JjeF2NJLUL3z$!Z2U$3~DJ)LBB1BagnV&3^6%V(y&(PxzwCEzC)zZ2AdMx6PDuXr)o6I|q@NbMxsDX-6#qV_XIBGR;<*;$NXF6j7@J3f-f*BJ4)c5)FTd0UFai6jQc5)iGufA7@o=@o4aLM5m5#yE1X-GF2Q7Lqh=kyz;x-nIy-$Re^c?<==k0!iIj(fjKe4;KqY7xsYcemC(FrddyKehQ0GBGDIjX=Ky!dn&Y0mbWwX?wxa0mcjhFFfocWa6IojBKj<Zakt+oPcd+G}~53fwGxWFgLA|tw{GtJOp`SO`=>d>;",
    b"Rw!<IA6OVd?D-&s-60OY1o8K=F2V#RYk|!K)VuG{fjw8=q`1uYmnO(^?PL(UpDzqeIN@^{c8qxj2>}w4!Ng#C;fQQ<OR>UK5WcME?zg-cFE~q>=+Br~xR~Zhg!>&{vnHD)kaAXJDaNv{5zo}h)CXm+;u?Xy1iO0c+K+gj8kNv-@0y`trJEtuR={v0_q?_&2ZThD(fYRvjAse!PFDtZLUIVE*3NDfF)czBl{HV5Ft3YD6<Aq6V%RKB5!j7t{~<-{g}7rl!LhSX`f;p1*%wOy<EDtvsvF*BuX(a@kkFho<%52exnY)~kL%X77kyVl47#HZL*mxp3%Xubi~^uN$z=!-Z?mDJnP7U(o%v;k1J8EseQCRSN^dP+=;-Z`xnjbsmI2)G&VL_Qq5s({so>&ikUb;9u`>AsH;2V$DVXf_l|E+W<ou0b+#Vqds(v>q#d}r!1ww><ar|7*-}>qB_j{0h<a=gwC*l%F7n9SSU6WA3iYe;w6NAo#!=+Tz6~>KvEIR~i>XH$@@WiFI$*y@^FP{uwJWJU}Hp}wH)MPV`F&rI5R<m1DC(}BcclIRb7tGhIRl{YBLRI^eYJouxY2(k1DvGIl20IG8?{ax--})Ei5uU;i0p(Ka?rz2m(97ggqsiIy0#Y){M<FR^Qo!^+P9hU#^P#D@4*2Ol|9kB-&x$k=T|!;mb`umghLXH>0Iifk>9~+wl_Ov%w_LGi1&$c1WYL4m`l-+Eh7XpcfsE!Koe8#Qg!(N#I60wCmc${)^e`u7=KKx@)k5;8Pt7p-$+HNygTG5lQLhxdAC|gd8C8#$f4G)+o@MEo^j;^RXnohZ`Up@t<k$P@+2c=cYr~1$a0y5E*{ug!bpuLc)527%I%jA0$3`F%?)RI;7xQ8mL|J%*)^k0NoiDc7D4ZOb>m(5>xpl~=8@!pe6~Hb>dc;`1Rj4XB;*e>DKFhsB{al=D_c%wAE~ZbbQ8>B<uaEe2K)~4iDqO1#ql!}|Tc`HcUQDk$e9!Q-&TvOaLdo5z221xk`0>$Z(rk0H%yh1GuPv1n*Hto*Vy-Lb@>8%eHj3>tqVO<`WDZ%7+Eg&mshFEpVJ3=doq{4Nog{7v1KthVIsW4hLN%NnxKI>!Eta8AtkZTqWW6>^u9up(b>HXyI)3H78Ff#`9OJD>w#Xqd%V*_>`pic^tNPwcX#L{kt#J>wO7gn|DE}R7e_RRI6}-C8cgNtRd(K8q?vY>f)i}I1^n7*br#gr$Ibbk=sJKeNhKOn3hh@4Z`+m|<A|AuCh}HE1$APxFC$&%xY$JVWeoxOWW|RSr6&4*zVDQf`*DEcWl{7tv0zK6ADY_R&Iy-kfP%aB!WV<(hRe|7)8UnA%KAB+#3RO4y8-OpmZu%bxgzguW_h_b#OTFEHCdSa8=GeW}(GCiKaOyGg2`%NYIjAfYVKToC+~$@0gYttw(wQMufsCJubC%#$#}8`6fLFt1>cN-T|7hXmHkw+2@Hu+uXTivT@k?ZOGM8VLpLCc9E1~4H=r5Y+w6@vGB`>B-FCKtLyUooaZ9`ajlKLfJ-*e|SnTC6uB}WkxeO%t4R$O{dandyrq2iYpr4DQ7u{Z>tmZP@{nkz9({uGpyG9zGyOdkRIJWK!P_cC}v_Vgt?Vu9rNfYi?->@M}QD81ACiY0q<vQ(-J5XVxv``+y%sLT&n7W5az+I803r1_<KB@+Q0UnS#dw3A=o=MU_4iQ-YC;d!4Ud9`GZcJ-Vl4G-KoOPqLmFXJJzZEBYYOT>kqw)G|}xeEIyMnnURY%b8lNW;A1-weL-HC;THnqfA{$ISl1ac00y{v(lo@daJ)BkG98Zi1L-QBrYSiL632`e}}28Fe30qK8TJ_;Uu2_%bCsdTd=f>uBO6B<*8{_yO(StBJt}Ba*e=Q6pF<wl~Sjqblaeh3|JhqaRv5NmYt+SSz@CD(I)nirUOcRKWiDa-T+YL?!rAa<+ft%ykyPhExNcyW=~3_Bby!{O3z-Y#%`I$JQPyC#T}+_7<a`?v${hOD<TJO*q>vzg1vq5>xR&7UN5iJO&b%xa^KAOl|agQSP>3UMvMMUcaE9M4}t+XboZ%y_cs*J|q=6&7z&LC3fCF2$rH+W8)0ciZL(zoTaM2sdN#2X7FiJti`vVe^2x-l1cZc4)n@g90b?E$41M$7B3*uDcW#N{E?4-4ctX;Ho)8R<?f%-mZ~i1ItA^m2l-Eg83)&i$!`Cdr4~qXys1r=;qdPmZ6o<N0bW>}<wf6UV~n59<3R;!5TBB7$3M)#@<ipWfbRGDe!{ImT%OuBiePEIb$)tlib18LL@VxIJac#y*po`nabU*4C`=D`85hBbSBqt5`=uC*_j~7G5*w+ggP)y-1wxw1I+vEL?%&Alq$o`Mt)ovopocmN%>1UhYF7;UMr*|C{BSih=L&_6lZg3iZ<;JzV&lpmgOKlI=PM7s{gdK2CUf!$hw!qgd5T)0p!jDW)>R`S5}UNX+V^Y=x_HbTkr)Z=p?I64l24pAJyk;3xmg6o4KPfn=7r69tb5GU1-N!u;`k;{jFjB1%|6YFA&d2XOG)HYnl}iZw*5v3Wqs!G-sic!3wj#I_GR>>LwiK3b~z>in?;|_ukDCGx=cz3xi>MT<z914$;hN!%}%Ww?2Xqlu!+%KXaO$+oj`a7PLM#oQ_ExKi<p5pw6e><_JtJpCL%rFrf-o6S%=ks1b)kXy)2iTc+hXl$RnZ8*6X(`TI1l@6e<YhNnYF8<Miwjo6rf6&f-xZ7|u_EXcscc*w2KD6Ibl(6LiQN>u{TbF6_<z#<<ejhL;z|y7)+ry08`noEyeqFOSgU+no8Yee1&j8$dREbxu%neL;v{I}jyMa%^$UpFI(H!dPRoUCCfvOoPHL({uvh12SDK6wZD*-@Unk^AjJ}vuYQ3urs`E1RI^+$u2{7x7t4?#iQCKDwRu!iRZPqcAc5Bnd%8uQ~fgIKG4!f-2",
    b"u=8!_xs5sDlx{fxy|V;VoRWInG4u_1v&#)PKQ8dKP?7Ey)WtPqOpa~(T5xC7i996}8&!qHij9vK^P69G*{pQ8{I5Sd<mK926Z*DISF~>)Wfb@1C<~Z+>8b{~o>>#|<!f<Xxv$PjW8Jp&rbdTD77*GnTd%nSXD2f;9>FKCR{vg(7|S0Gg@Pp;$p<*u>8&WQ87lb9vj*=lsDdI^jI^i$mV3Y1n=k#OpV*u(P(g5G<Sy3cE(`&^BJk0?7|+))^jA55;DV`!u~D=LdTNZ&;Fc)Y2ua0w7-unsEV$1o)se}ubMAS9Df@BJ<+?ruxFRIy2zt@2sh(7Ri`R)=KZ8OiJSU8=&5ZA`D;jrC_Huinln~Gs^g65`i!{ccYP>`r`*Bbbe5+Q_viVQr2)XRj<nt+>N2FH<2=h7*o7w@UHGCtj;g^15J!G8kCR;sV5@?<w6YT$X#&!~yufVAvj&^<FmwDdM+U(|q2FB)oA}T712sSUoX6wfkjl@}_7q3w#X6SODr2Y)0(@gmnE5t#k01<rxP3v{-0cy+`>lpcBTwsgq=j;PhP$|G?Tg7KB=1(~JR=L>=Y6+pUtaIFhBIU$YIAr_-v$vg54Q7-=)Zd&~VCr(js31pPE`Tpb5OYKzwo=QJ&Shp6iY(TsAO>n=QI`y_o!PS4{L>*wqv2b*AgZrgK=A@R4A6JMq1t8ffxcGMYl)kv?I*-zv4*0iE#phW5JH^f4|LzkVbrU|ytcr*UJk<R=FEHJn625-dz51I`vtxLv{5#ogIz06QO;#s<yo21#wS~ygu`*NLrLGVVa&H?VLxS*Qy3agLTtHt8sX-DbY+*0k@0t*%)&X@YaY-UDgtQsNHYzHhKh14pL|zU4A?rQQqw-B5|S?3p7^`g-sfvqf{F)f$4-KK8FoiUjS^TjL*y<4j4`5V3vCnz;W4GG_sXdiQTHqILMZM>MS)*@>%r>}4Bm8SN~RuVt9J;7N^?H(J26IX_V!1pf;FlY>e%F7NX$2TO%!#5EAp1;h8=-S2RL5>_zlYI&ataLA&J5SqhrQ#MMA(B-POv7O$3`_h?heAtD{~kyP|(QW^p2n_U_Hn!`&zeV-#7d=%ls*HVr_fr9u30trofj*h54BMSQQ*AlVQMuR|X-LQO+ic&dXZUk{b7E#j8__(;TW-bdU>EtVWH`Uud&Qc#vYmJ@5xg~Ikp;xqsS5WPCaCXRC%AC7Jd`VxP;SX`qh_@?t>?!!uVNpmT6;I|ium1{zrgJ1G`_njdzm>^3$9(y=99@gP*Ztz|hBmc<>^%^Og)P(s?cvhI;Vq&=@>b*nh#zAv;0#+aERFu6mFfd*JCM*mR%vhKa?o(-ZcPlIrbP<x;yoe(YGy(^zg_rF7WjCGpluuI-o(9GU+g@!g^8m<oz|ZT1yUO9N<l3?o`lf!t+4eNlY_y>H=1jCz)8GPPb7GX>A0c}?Bvzd3N5OBD)@@@4T{@%O8tw0pJVk;1XNn&HF+*~v%)M3oeP^#!Q0&jbfR_}}T>*rj<^phlw@NWVx!H#9?0Ym8e%f05%=JY2$<$;|Wjdx3>yHk6XQ3^3T604XB+A6cdzR>($CGHcswib+d~LAIj9IH*6QQ*J4lB|hhYcWN;lejYe$@sTc6cYtwV{?_9c)4bPB3(23;;y27&OLgD|MdV9Qs%wP$|0Q;gEkMNYCPMly*sQ@2d17RWgND)TJ271SXxykGS!dv=~yHh<^Eb?<F*@H%8H%nC7t6+!rWw>dp2wdx3l|-M>drjRUt9b#%h%k9?$0ss~_6g{X3-3zf22nlwOBH1Xn}BMYQl^JkY=51SaU_Z?p0sRcWl+qdfLnQ>3V*mQzpVb#{tq-~@CrW4?lt=CgBYWqI@e1yL%jB)RMyvSs)*>M?&qw)g$2{uEhOw}r5gT<RHw$Vyv#hnPKWgori$uxw#a#5I$t6m==1r8eE>ZR^@$v|S5vN-~|#9M~gCdr<0K9uoeya_1;vf`?fI5?XBOa!VM#38~NDUYJ_IaeMO+KWc9Oc_%$vNhlN)epSz!x$SJgjbTfi5xk#xh>bd*%c4nFgvd-&$~PX-%FI3Mxy)FYu}X37nivV$H6rwO5cGzP>W)wp>E2jUav_Qp;rao)>q(5fkZGc2xrf@vp+!xJl+>fPpa167#L-w(N5uGhh9l+rId)Tp44(GCutI+j4?~{w*%1_w;2eXS9UZj3(?sB#M3A$`6OGP01Eu0>zg!{ORYi$H`W>=s|QIv&L$*1tcyRFPf3*a=}*s&9}`5a;?+mX3vj~++ipH}TWEFOgG%g<bQa&5^&sEacVQas44~IKdast<hJ-+KHoLAh-K=T}7>pY@bnUJYi`9_T+)yjY43uD1&nE$fZ^RhMQIl(SMS36h6p@s>&Rr~>@=Xbp;5)R@{itl!7MBqL6y}}^ktnFLk8E&VU^`g%27t3MDrnT$Dc^QtG$>SGrYsg5-@>s&!PX2N%l7@<GYCOvNlkZ9wuAG2VMmI8Y0VMB7@5Of6#YD!FfuoFb_mp<MMN4Tp}4LF#_mby$P?{60KsSb2!K_XcW?6)cPY*93PN14)Rk4-JP2TFQupopKuM2}?mo?o>Zgb)lzii&qezXmnEg84$HL%p#)m|mcHDTkR2m*3c;k{}XPQN=$&vy7S+43d_@n@uHS$<Y_S6#&Zk&g&SAZea;YjGVA?%kYj-A&05};-sy*3lo#~vvzgb~Klfm=yCYplQI=L{=Xmv7kW+(?6Mmk>?;gyKo3OjiA^KYJntj6@Z(?!14Z+kn5C0Rl9`uGXkFo)#+>I#nooOB>}e^|@J1Q62j%M=-mvo7h|CEPChtA&-&C87{QkAbR;TV*Mo&a9k#MbC-QSbgFHtxY3DYLIAj;v%4C-HR}%`qR?<*-o>yWp+KeWLX=jFUMfU__i)7GDP08mwgxYFC<az~n62dkcNXL#CQ%a&0eN+j5DgH*4l_lqTV3K`6@aVaXbH{RkN",
    b"&-Flcta<A*XY1kY$PKsH=eR*O$3rEJlpWD}?w~H*5R=I#U!i^(8_$-N+So*Q#G#efz;s>ECu-;*_C$PB@`wsIb4%t6^g@q>QvY@f1+_tf<KPHgx@?V2OH{%=;G1zuD9$vY+y+>z?7zrgAIJlHw&<thOn^QMBaP9zg&I2CmqQ3m=iSB%w{raNqw6e9WeC1d_QWadQE+$jWQb#tF3wuCXg#_laC;Gqjsr&8PzaB}U6i446^UR}<VSq-nqxMPpShAbDqFO_a;Shnq$AC4mYP}_8by}cS+?%vK(2AuA<LYzukfYs45@+WZsev!&v#h-<K0+3UOv}HSJ%9WI2-0%Ok#X+h;v-y1>+OFIURzwF;UQFY?&^NB`^Cyl^cj6eDJl!!%yd`XcvDJN`w>0o~shGPaXKn^t?%wZ7aUhQi*S?q<dHo3WJ;X7r;|?h@;>F=wE9$q`P)U$={kCQrI)`<(Bqp!aIrGK7NW<DXeT34(lVG<@cOF6~)68q6>Vjcoj0pl<>D}9Kc568U$j>rmqq*4y-Xnwdo2wcGgOO;s^S01*`efX~blL7#SkpdU&-G<t}rA-1J`2?6n|5-{U)A1FVxBYRK5$7Fm7avCX9}A&ule=Ss<5z?k&0Wx=p%dS*)swi*81-1%ROv3aZTc+c#Jcin~TZrE+h*HNX;&Y4R6wnSRHW#6Q8u%upo$+JC|NepHq^7-K?Gjv7ghf`cqAI%eQ!m&)Pu+SiTx4+oVUNfRNcdgav`zHTK?{>`YePf~Ni2(<z$-N?Mc6X{}G{w|Fu0_^4xR~Vo=x$EjekTdeaCAbtF1&6HA0)GP+o=IjVRoF@b!$QSZ>%BQ^w{1nqN~JqLUPuCGTmW~5yrVwO6dx@#5jahL>|jA7|FSCL+|<MJHH)M!#%dytB$dkuQiU36moK;i5QZbZIrDMihiKF9Huz?Zg_jd7ul!%HP~!5Aef|aTv-d<SMoCFnh4@3O_y9x*RT(=kaeZ}=k_gjtCa1E*J73@7Ei!;TmrZ%g@^g+%<4%ui7-!Vh=Zt4gMR-8r!i2Ovi)6CNy{(}tw)J8Mr=KlvlTqaWr>*eg_F_Ue`*E)gi8uUz~@A#*l*&1>!5L$uNNOilo+TYl#Odq3&5Xk3A+bA3N9_v><NcBCUSppj`FvCO@i#584|3}CsYk~u86~p|HO#?`xJKXd!zsDx`G2#Q31N5bHeP=BeISMysxBkWMa8n$xFM@WR1#huT~Pv3k=koF`S&zmt@BFltTxbQFwhwM$u#gU`Cl=^ZMR4-Y-0Dc_%C}i$Uw*A=BPoiX<fO=TjH;<=j#Ra;=)(zEFhH%wth~(7OYH6GK<XX6*TQYJvu++8f1b78)-(RZ%YbS%rqoBc>vsYoE*(W8xa4A{X}Bk`Rk{k-p&!+zmsAdOyFiTHP@A*UmtMr)XA;dzp|wG`2C;HTp)owQpxH`cC`=(|N8Z%7GRTD&6M5<?qCwMOkMJw4kEi;?DAJx8=O(+q-`>0bJaYA-MK4-#(ke&0>r&NtpW-7z^lV{7J8y#ua``TLXYg1!0K69J&pL2O{cEhzS<}t)|E2U?X1-sk1u?@HW1c%K{FNHO@mzUu~4<z`q+Ju3uJ}BDW>4A2hDM>5;0s#;tUR{_J&$7)yH;=V)JIi$Ig~aq>o_X*jUOT*@2etKSMh7?omOfF{>gG@;Ls#v#VSIybZKZ3f-ETw|$8Yu9rLVw%6BzKA4g_Y8gB`t~n19J5GWZ9oD%``8D0JT>Np9Yty_Ctvz08CA^6(+lv<S;r&)5c0sVJBUo#0<QPhju+mp%qM$uMKG??$ov?uG@}T1Sm<e;KPLZF!ket4!L|(rhNisn`dfZNsnfQ%T-FmokkCBESC8JnTGlEin<5>EvYO$cUXWcKLugbK-4^lY<`PIpZheCP_{Gqpd2&vEyDq2czO9~cl(Hw8jUk%k9A+C6%(b-h8FzBvcvz_1_@K-2e6waSvN@PP)e^Mkh3cINCdx0LKn0%nEsu0lhw~wnk@&gmB^0Z^a*8V=4_`o&?=%nmtr3B(6HbR@bPVP^$6F}IeJZuV=LScZLy@<hS=H>;VBF59#*f$Yq8Db>!@#HVIE-h~-eXH_TlwzH#Y`cIA9P`<TWv~K8E9_ZAmDs<8qDZOoswpPVY)ydEu9lZ_Gtxd$c2F%ITmJ%fSCR3YC1P`j1qY^&c1F4-|1q3X_nhcXfPGQ*PtYumdAtWlv|!%kN&a9B;=?&y=iapbZrl51OpaYutFmv!rEW}#sP8|(zc)H3p0XI^;hpA(L(+F1rVL8*yQ+4NNL_689wkDfJuyX_MDV%avhJ55aE=~h0?9PN596eWqi(g!xoG3{Xoc|9uiN{NvG*oZ7dsh;q!&cUk&??b-LFNjvaJQjfz%J>+dnqQb&2p-}TtUI}wpQ>#QPSXm0=BtNi8Dy2Y1I9ULuu>%`Ulv&6{LWBa$1D-Qnq5+@@U5>)QsFT`bmI?Oi;c694v5UZd1@bL7<XO?fy1u9#rOma!EjQ0onqw<P5jqEIA<S6<&PuvmuqXdD9Qqwu3NSJn)S3`<2$XF3&lS`Q0`_J`&K=-RyfCvt?+#gz1Y(l<3hEAn7y-mB9u9U#UwTO}=!hjpTdk33jDHt9ldo>Nh%&8;k(HmX5Bx#fYEZ59h`+42uOVIC+C#unVw*Z|=Qz2OpzOV}%<;#}_(oBeD`-L2}4L)20;9kAcp!jjH0^irhT#P=JH-%>%0ob_SYe?|y82Jmt(?n+CYs@>&t&mkikxJ}y_PlCyb<gOsMc!L2yr6PB`Q4oZD~skZ4JV2`mN|bxFhhtUZdakGhMRimp~!;UuqXA$S&_jGWNsVDXFm??Ax!@vT0m?TPu>RmrMrHHEK(9g4K4^g1TDu4*da$?&G>vs9MH|tIYfi*w4mZw;{V^YH;bjh5)p*{B?KK}i(aH3)tr8Mi>NJ3Y%exCH%ZeCuM;D+QOUCWHbY(F%5*JI",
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
PROPERTY_NAMES = ("rho", "cp", "h", "k", "mu", "s")
DERIVED_NAMES = ("nu", "alpha", "pr", "dh", "ds")
PROPERTIES = PROPERTY_NAMES + DERIVED_NAMES
PROPERTY_INDEX = {name: i for i, name in enumerate(PROPERTY_NAMES)}


UNITS.setdefault(
    "dh", "J/kg (sensible enthalpy increment relative to T0=25 C)"
)
UNITS.setdefault(
    "ds", "J/(kg*K) (sensible entropy increment relative to T0=25 C)"
)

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


def phase_limits(w: float, model: dict | None = None) -> tuple[float, float]:
    """按质量分数 w∈[0,1] 返回 (freezing_c, boiling_c)；域外或非有限输入返回 (NaN, NaN)。

    这是相界判定的唯一实现：``phase_status`` 与内嵌模块的批量掩码都按同一
    ``mass_pct`` 锚点线性插值口径调用它或其向量版本。
    """
    model = model or _load_embedded()
    w_f = float(w)
    if not math.isfinite(w_f) or not (0.0 <= w_f <= 1.0):
        return float("nan"), float("nan")
    surface = model.get("phase_surface") or {}
    mass_pct = w_f * 100.0
    return (
        _interp(mass_pct, surface["mass_pct"], surface["freezing_c"]),
        _interp(mass_pct, surface["mass_pct"], surface["boiling_c"]),
    )


def phase_status(model: dict, w: float, t_c: float) -> str:
    """返回 outside_domain / phase_invalid / single_phase。"""
    if not (math.isfinite(w) and math.isfinite(t_c)):
        return "outside_domain"
    if not (0.0 <= w <= 1.0) or not (-50.0 <= t_c <= 125.0):
        return "outside_domain"
    freezing, boiling = phase_limits(w, model)
    if not (math.isfinite(freezing) and math.isfinite(boiling)):
        return "outside_domain"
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
    inner = [
        float(k)
        for k in range(math.floor(a) + 1, math.floor(b) + 1)
        if a < k < b
    ]
    nodes = [a, *inner, b]
    cp_nodes = [_evaluate_spec(model["properties"]["cp"], w, t) for t in nodes]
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
    """统一批量入口：返回六物性（规范顺序）+ nu/alpha/pr/dh/ds + phase_status。"""
    raw = _evaluate_all_impl(w, t_c, _load_embedded(), False)
    out = {prop: raw[prop] for prop in PROPERTY_NAMES}
    for key in ("nu", "alpha", "pr", "dh", "ds", "phase_status"):
        if key in raw:
            out[key] = raw[key]
    return out


def valid_range(w):
    """单一浓度下的有效温度区间 (lo_c, hi_c)：模型域 ∩ 相界；域外返回 (nan, nan)。"""
    model = _load_embedded()
    w_f = float(w)
    nan = float("nan")
    domain = model.get("validity", {}).get("domain", {})
    m_lo, m_hi = domain.get("mass_fraction", [0.0, 1.0])
    t_dom = domain.get("temperature_c", [-50.0, 125.0])
    t_lo, t_hi = float(t_dom[0]), float(t_dom[1])
    if not (math.isfinite(w_f) and m_lo <= w_f <= m_hi):
        return nan, nan
    freezing, boiling = phase_limits(w_f, model)
    if not (math.isfinite(freezing) and math.isfinite(boiling)):
        return nan, nan
    lo = max(t_lo, freezing)
    hi = min(t_hi, boiling)
    if lo > hi:
        return nan, nan
    return float(lo), float(hi)


def evaluate_props(w, t_c):
    """标量六物性快速入口：域/相态只检查一次；域外或相态无效时全部为 NaN。"""
    model = _load_embedded()
    w_f, t_f = float(w), float(t_c)
    nan = float("nan")
    if not (math.isfinite(w_f) and math.isfinite(t_f)):
        return {prop: nan for prop in PROPERTY_NAMES}
    if not (0.0 <= w_f <= 1.0 and -50.0 <= t_f <= 125.0):
        return {prop: nan for prop in PROPERTY_NAMES}
    freezing, boiling = phase_limits(w_f, model)
    if not (math.isfinite(freezing) and math.isfinite(boiling)):
        return {prop: nan for prop in PROPERTY_NAMES}
    if t_f < freezing - 1e-9 or t_f > boiling + 1e-9:
        return {prop: nan for prop in PROPERTY_NAMES}
    return _evaluate_props_named(PROPERTY_NAMES, w_f, t_f, model)


def _derive_numeric(values):
    rho, mu, cp, k = values["rho"], values["mu"], values["cp"], values["k"]
    if (
        all(math.isfinite(x) and x > 0 for x in (rho, cp, k))
        and math.isfinite(mu)
    ):
        return mu / rho, k / (rho * cp), cp * mu / k
    return float("nan"), float("nan"), float("nan")


def _phase_limits_np(w, model):
    """按质量分数向量返回 (freezing, boiling) 数组；域外为 NaN，与 phase_limits 同口径。"""
    w = _np.asarray(w, dtype=float)
    surface = model.get("phase_surface") or {}
    mass_pct = _np.asarray(surface["mass_pct"], dtype=float)
    freezing = _np.asarray(surface["freezing_c"], dtype=float)
    boiling = _np.asarray(surface["boiling_c"], dtype=float)
    x = w * 100.0
    inside = _np.isfinite(w) & (w >= 0.0) & (w <= 1.0)
    with _np.errstate(all="ignore"):
        fr = _np.interp(x, mass_pct, freezing)
        bo = _np.interp(x, mass_pct, boiling)
    return _np.where(inside, fr, _np.nan), _np.where(inside, bo, _np.nan)


def _valid_mask_np(model, prop, w, t):
    del prop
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
    freezing, boiling = _phase_limits_np(w, model)
    return (
        basic
        & _np.isfinite(freezing)
        & _np.isfinite(boiling)
        & (t >= freezing - 1e-9)
        & (t <= boiling + 1e-9)
    )


def _eval_many_prop_np(model, prop, w, t):
    return _eval_spec_np(model["properties"][prop], w, t)


def _eval_all_props_np(model, props, w, t):
    w_arr = _np.asarray(w, dtype=float).reshape(-1)
    t_arr = _np.asarray(t, dtype=float).reshape(-1)
    groups = {}
    order = []
    for prop in props:
        spec = model["properties"][prop]
        kind, dw, dt, coef = _spec_meta_np(spec)
        key = _spec_basis_key(kind, dw, dt, spec)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append((prop, kind, dw, dt, coef, spec))
    out = {}
    for key in order:
        items = groups[key]
        first = items[0]
        _, tx, ty = _spec_basis_np(first[1], first[2], first[3], first[5], w_arr, t_arr)
        for prop, kind, dw, dt, coef, spec in items:
            out[prop] = _eval_spec_with_basis(kind, dw, dt, coef, spec, tx, ty)
    return out


def _valid_masks_np(model, props, w, t):
    mask = _valid_mask_np(model, None, w, t)
    return {prop: mask for prop in props}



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
