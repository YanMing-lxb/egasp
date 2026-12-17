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

_EMBED_DATASET = "egw.sr1"
_EMBED_VERSION = "0.1.4"
_KEY_PREFIX = "egw.sr1|0.1.4|embed-v1"
_DIGEST = "41e92dbcc9a17876a70b93c7a2b261d5fd1d5bd621eb491988544a943780ed8c"
_PARTS = (
    b"UEon7y)N>}vT5PO^?W@jIGEG5Dmmi7f0hFV4qABpb;Z-$$3UjF-*;9j<I)QQR$?CI=Qr;v_&oy0v!2FO5>gm`(r7_qN`wW*;#-h=mcJS5sa9TjdF(4_FWn+1s6L%M3x-@9*ifaAl_1U+nsPuEHOFK~ACf9m`V25oRVb1>U*N&A@`6t|h^GUOQlLzLi)$ngxBLJtRipmg%NXpAxIeFSxxxgm@6R9L!~crf@CKDccZTR}qg>FY&q-<*4lZ!K6JDL9-J=f?{O^^l>*qhTt1f`cgrPc>=cBnr9iYNruFou>AGJ>&?RqBQSA=0XfZgbUp(|y!Yq5jQUK+soD9SI<{rL);bB`m73SDa}8tQf}IR+}~z6~-B0rCpn!F%wYI$~^38I(QouJue!0+_|#k_tvvD~Au>$N<h5y-0-m55Z9w*;90w8&7ScDfnpdMLK+xR84jwQI>aRD%u|usZx5DUF8>uT365#dFU`pGWk`7Q4t(rO;FE8IX4L}EX%s>??G9pYZQ3yxQ4>8jqRE%Jod|3i~liIX`q2C)mv^FXY!QAsA$S+LjH0Cl@+;#C-wR)(8y~HXRsb0<To4kJ?!M1O=t<kA3JKbaZ&>W6lH^)hSFw)NME8SD=6(8ju?jg<nG97uFn9&N9Fi;AVzh~8;WohW#*gaFD5`Z>2Z)Y9okV|jq?gE;h4SFcqTw4X}6jKw!9B?Mp4|nd;NlRPbN`V|C_>_HzYP1Gxrz0FCO<3r!22fHL0f4<g_(+4-y*5=vFDU*l3hmusWYRI|`5O<n(lR^h|_LK;U$?Ye%xLv>_UBl9OHuD{}MSSnrpwih8GANG$by9=9Q-mI$JTRS{;@PN3C5yH2_{yK&OAuPS5uAac)YWNNTS)_2Eh_0Do{u&}C+O50&T2k)~XsAj(u{gnQz-(soLx5V;(z@5irTb~mFJhP#9u7^v&=^hh>nH$WKqXH?!fi7`dzYxwd*hSaps;I*2kGy3tr}+0Etsvd{8hUX010HV7l(5pUqGdbr>6*NF0MU^C8n9Zai8#$MTjJNEiCCuVc5P->Zp`VolOAbcRz)B}Un_gU?<rD<Er_7oksGNdN$%p$SwkDeVl_*0{X5DIjB~h?ceSxq0vqc@Cpsw@z}(=G&y+nN;0S7C|L#Mz_qtqQN3qKU*kq)ZQe+bP9P@6eU3miqJP5S<i^Zp;GIjtRy-jEK8z~j6HNeNaBy0Rsce9DmL=702wxfBHWGDzkb-R=_$;2h$@9sv8=R0c5+LrjL^nLoaE%c}+vn!@T%;@--J!XiHju0|(%8|g5Xe3o#lRb#~FSBByJh|{Ck@5tMFjlkXVs}!9WkuIX=2gdg&_CY&jm;*z9xF~!8jhfr-!9`=LS@1Nq<PsbAf0u!f?SF;+lvuU4pEQ>gy4bYs?(MPR?WM3Fd3k+`V5Ol{B|y7#PkqOT*V_S8hBCu3)oOg>;I<_G$DA<X-z{v6&g~MW_8h|@b=O!fQ?~Qa0Zvphh;ATn%5Ll(hlc=a2EOWU+&DQwvJ=*A@@HA0>0i~k>Ma!xf7JBD?U{)YaJ?F@?rb0Al0Smq5fSNsT>*K_Bs`G^yfiMFeQ|bImcU5-pdU;tD6(R06Eba75RcmurUbnj8|F&Hu(cn(=DJC0MKfTXaJhyA4`I<<G_DC8O~%~*4_ups2!m@U9loPgahGObY`B0FRpzik_-V$s~MGOKjl}h_cfN<{Lk&NxJ6c{4d-sHH4@t=<^~KHaKe!g#_Y@6lb1XsbZtx=8h4!f7B=PUc%orga-nHC^3bjVQH{MCVW~<5;WTHsQpb-HNnEa8ek;$gam74$1h@SsHl(VCE7R|+B=dB@PGxn(UwPoG)sBPuHNgCh^v3`-ji+*vbqG*qCa~yA3c$eCU?%^TN%IJh#!;Kl^u7OHAkmvq4g!DvemT4$R7;p5jPYSMVBCM(&jZFOyvmKDf;j?U$^_fYqAh5^V2PA4n)wE+G3g8NthA=jvP6yFP|&S0dol+efKp_p{L@a?#@{T(e;GI4$j!$~wz+3f#oqBd?TtqvqqGTZ0Yu&JIH>glQN^^Xp9UAUKLQuD5%jWs`<sa-a(do*j{TF@Wh94_7Ymm49OT>k%a@EwP-oaG3sRDjYQS}mXR~~+p-*LTAeB<kx$)C{E7JyZ#u$UV<-7NP?i^Wx@efLya8ai*Kc8LMsq4YvF!j)hPhCriIhurUDjfIRc40l<Ac4*HqtT6ea{;5;45uA*Z)4|v_k>N5c$)Lk*#u4fG9HlT!?9PNC@VJM9N@>LW?8Dxe}=gB7DDWDH_B|MD1I|pkD+#xgDEb<st?;IrDa0eN!gWXO7kO~H6jBq*+N|9(oWc+u+At~D)KPZ5+)buj=bk9hMcp!FGMOG(^k8mF1=eW9$dmw4L>^-u35DQg$$W59mEz6c^%Sc<o1m%F6gE(G1R#%T&u6x<GaT0QSHvfE^H<7(AwZLDhq-F`K+Ce{Wk~rrAYF{bo{PixnU>FH}7wO0^l<*b341bnzcHF8A~h)w&^xSiv^7Xfj2Po6qWP@+QSSsnDa8n_w&AlBEQwhjZ1^gRHXp`FzG=074>F3Dod!I19s>3;>>hyk@#OIAL}3#LDn-xn?BKF!(#7O-XUg~nbu|t`pTAh3L(yKg|+&JEF)qOMNO8C&m#_$S3;!t!Rz9Or2M7AL|676$K;Op91<=iE!60q<eSmo5LY|aem4c{94=N7=&IGZfpPkAp#jaC$S}OYbyjQIhlZQ*UXbJi(B!PUC4d=R<%p&hQI5bf^z;?Wd$YWa=v3*Wnf!Aj{k{<vrk9*S-W4((YqM3cq>l!Fv=QQqwSZI4Vw&ntIcu)0N4M|VA{Awr0oGKK&A;Ktj4Emu4^RXOHz@wEDs_|An}tdLM8fYnBeB6JfX+TMVGNr$iwS9O?~^(mv16{41&3={my2^YuW<d(yA$_owLPSbsBHlj*w~L_Ki#3;>b>6Y`8bXN-Fg8XlU~dI25QMeC3JLJkXAciG%Df&28w?optbMyh~_KZShHxXM+*^v)t0TZu=k5t{gG9YMLe2cpm6vatRCOWi~Lo1<xv3f6U&WB9BCznLSa6ol4<6*?DTz~)#}8H)c2M(VnKLu)#*|S8^@P;1Yr92Pza5_o}FQrVfNXV&TDQc>3xO-n5xqP^j_HH6_NsCDeo0`Z>0AHXqKh?cCwGI-rBOHmjpg)rFN+NWsZ*o8!9QgD9syj@k5U1_V7ejiQ3ZR>kzz=;w)loL#iuA8nKg$`bEkdzBk*RZ=_0-wNwA9F(>I~5qgFInkn=3E4ks*M2rM;cjYQMGi})pAj~45_-!qVydD%|0kM*-cx?cV%1u{^ji`kRFSMo>DT}3ucODyUZ)gn5gg;b`c1Xd8I95|OS|KD2=R;OF7N+Pkxd%ykUZ0T81mWj{2#pDZV+sB20ixtuvs<U#a)b<jfu5uKDv+mfa?r^S>o`vTOwZQ9l*5krpHPX+*}5c2@q@+W`Atc1SmLiM@*db-w*8EAqe2grw-aG3DlftYLjHa>1HmFw@1YVbWiHIJMUI8t_b@+1rDimgmTltkVV8x4y06|jPlJ!-)k@*%Vh*yWzE0AT$jvLuoom8cN{o@D!0Y@O|H(}4`m!|Jl&hPpb~@eH)sG(olPCZTkM>~Z51e_wvtRcqUNaiHa)x=8LY9uD)-NVLnyx8^%z=yPEN}!iwI}56lOBxP`h$6~PuE*JU=MkvS{tK%P@zT9OEdcA-C(k|IVy29K{+cnOPq{{+H&K~tUZUN;uvj3icd`d2{XQ-%qc&iGH5i?+aRoQ%(+6vFyy-#4`?SlL@W=aPFHCPK>hPd$?@3Rlax(b=P5eWSe%SEOA;(fKdI&_B|$|7-L^^((mbvNe|rwY0SgC!-iC#*Kqotn?P66WPB&ae1XsZ}2<WczGtuD0r0DOStdRuSaftbP(R{*H>y@KqtH+&CoO?7D(;a4<9Mfqp%AO{e&nV2A);cNXYz|Gph=RG177I47HH=}ovp?>LZoXM}^86-SSP^g|nhU_icGj4fHzQ5ibl3)Gw!_p7rK0v1j>3{%6k@hOVnJ(hqnsjPVz_3WR&}*Z3?&^*%JIPF+GEiNLm`9t-9P!}S1HNT!9lT3=y5T_Eu35RB8@TDm_%CioYsjedF_gAeM5kf<5jv?M=BIA;>tcHQMj2Okv_Aj#q*|?@K#+ia0fB0;}#G&RWab8szq{Yy<3qTEblg^T6wfsJt3w$yr?%sLza3U|4F{{g1w{Lc`(K(ONCr+AcZ;h9pdQJfsu(yLIEJaS|DqoIT%Chk08itb!bREe?>e>&bj=bFde$)l(Yh)WoI%b&w?4?Lf!Z@N;IDcC;Yw%4;|tC9S}RQme1+Bja9eI@A6dwtt`mvgtYq$1RpQ__EM9BLQFsuq76uXRB&%WIrOv)5>A9`Pu&WsJ@jM76ZQqyb5~9k`pzBAWjQ}>2?GixjqTOAi)-y(V*P7qY*dk5H&;DPRqnb%l~|cIpYG`WpLSJ3Fef@z_Zpc@L!%m|3kr}-)k^Ldwbr>i7Y*e?3iWf8x)Se=IU{csR;yhchG*ehO>%F5nE)+TnL45O4ee#lFLaL9Fe<RJ7V0RTm6IhOe4sTb9j8YfN)ZHg#^RqH#YbUNVX7>ykX>c=F_Xv%m!z>P7mAHV!S{=I<rPt1!!S1$lL;&89n~+y{_4SI_<Fz^#L*^gZH&w{2b%`8@qd!-dzFjE!JnI`UkKe>q?8AuV$`V?-wzg6yM|)7$`EM@nkF+>xmTS|W6{4V#)_I8CEj7#$R~dh{U)=nzeK2A80vK}KBU#_vkRXTMz|C{kRGL3Mm_%g1uji}jWC4Uo&!-qc~*pyePQPpwl^LKOr2`0Gjq{632rH78l93)DOY1rSg>@L8Hn3Ehc)z)_tu%>KZEBnbqwR-G*D&dC>V_wj&8Emk=+MBnSZ{``u`$_Upp5>m`)YEZz%PnPMuEEATXja5Jk1-FzmeYFc_5W2tyAr^s5Yc3@akqlSsj}OWFm(1B;p>I9pBWiR#zYxd(@+pL`I;b^q`8o!9zj3ij^fU)6c73Tv=nD{aiyPjjM%?Q#KIoLf;#Jcx4}l+NNWZzS+8B1uhNp(?5%Df8j<&Ao<8kKWbL-HF#U=txpelq>&!WIabP9E4t=IvSuKqAzx53V!028t(Eq8LSg>-L5Uc6$&)&uH(`t!7`UBzeD_VMy8f~eqiW@ADv2gOy9JNx<|LQYEFhr1C8`OIzpC9f6Vw_JXVYso86RqO)LiUSJ2v8fZD(nc(Zq8+UHRbp}@4h2tVWcz%PguaXG<3PDDbr4yx~iV3UZPkFSx*g?EP`kbclf2D!zDhi_2Y;vj*la7bQRCs&Q{z~uyRbHGs@5L<vMyH-P(o1)w7;lDmU;%uAOULZRPhWG<p71ABP<yJ!u>&~Gnft#mU@AO?+5km5+IcYiZNN+a10seWWG!1Q#8Otdp=GAEAWjpP(Be66IoKyk`)TzPf5~4q9fsH0vr&gE_7L&rauwkUTkFyHUhyWbg*@`TjlXf3M@Xt4!zQs$h{arAD2YG9$h?;c)W@pU$D>cmh;&-Qe*L6I38kjG)XM69@;$>g@@)3wdWQq?WH&d<<aWqwdQPP@O%iP|0@aP|ivwU@FCW_d|2aoR8)4kEScMH2Cu|qY?NG(%mEw^rQL8;NC(=d3maPFEOz5fR^^ErsLTzL2GKCL)+M-*iG(Ror|>G-4*`h$gWMLa6AQ{edYIjo*KhKjCp?Uq-rIp2kw^4#HB8VkZfj$pPTXNd3&aCW)<nol>rzdtjBSN0n<0c430GQiriUl%Enncd3`SRvf!hwhoZ1aDorFM2Fd+f{}D;Lg#wVPQ9Ac?hjbo-aACx``3zMVu*co>Y}Ij7|~#gPjlzYyN%))AWb{+JM!cf-kZHipC&Ae~;@p#)GI-#tinqJ9<=DKxWEU06KDgK-$;xiz5?(L1JGZEqp}P1~F)|z|lB(Nh={%=dhL?7l*W)w+dPhLhzU@ym5D9clFo_4LF;{{f*OnLhK2w<z@BtSKa1=hP18;DBjEe)WdUNYx}cP&2j|cb*5W`>@AX4rjPP6d?O<Vul#{q^?4>ymR}vIvK-5Phm>$lqyj*G5+Hj>|DfU@(RjiKF*Tgft%5>%p(lEj-BYpQ=@hr8M3R+~x@JV9sTOvC6%gqPtu*?Vd?IMXf;p|Ke7@6Q6W<<c{oj>XSY2O*rXF1Uh3VnzNaZJX1KVKv323%?>I~R-X`m%vQ!RluJ66|=Ucmfj8$zyL;n(4nH3wnk8I6+(ns_lb=v(Qzv_TydEK8k+K`38F6|s3wb%NbYEezXeEBG6v4Xwl*Avru(twygw;c?SUKvGBPv<cDamfRUlneDPXly@Mu;G&wg(R7Wb8Alj0gx%|5eRRuSL+A<@&{O;>k0km$8VVyHU0R8-zpx+mF8uXS%4ZKq=9kNJZ!*Qt{#T;Wx+2c?K|lKZi&Vld^x2f_P2m2UIr)4x;;3Mf>Lbdq8-;C9aKAtlFpoX`w;D`~0^1h`u|-zZz{<-T(%URGE;}ppz}r?+K@IXRZpQ!33uG~nH#qfeKt~rQ=1QPzAx@$Ej?n4qLw<0t^s*!eo%Cyf49OCp?xf^J^%>+h_q?|BVXnhP&NH6#a90onl7WNG0zM0cyNJdZaNU7ls_vBSlIiKH3n(Au6PSPE*iZ~0>c`)b%&RH}*7b=yaND8Y#A(BWai0GYqVwl+`xNA^@VVT$p&y3C)cwz)gv-Q;-!9N?p%fSulE>zd5*>C9SpNEzn?@U&C*J%x(~OXwJTCE)P;nY+wF|Q_bNxuNa?vdY;_APWm;tfz!V8T<KeIL%2Y0Sh=?<c~U|_AaRJ6kt8YfT#kPpCCt^?Y80&rmOXJsy9pDF54_SAE<<HmAp1L8(NpJYCeASZ7`2Da)BH1GAlKPQH`yG+SnbbJ<XsWN;1SsFmCrt=j~ETo=T0TCM68s5eD2C)IEHlQ;)K%wqn@jswXL=qgn-lI6|ESveFPM&ucT-f$jh4t6-8gfa5sk4w1U@qNX{!$-GbDTuJErANP>ik&q*><$pL3Rbdf*`DaF*iN6jacS%%OxmW`_4@D(Sy|7XXMRN(zo5Z6Vk9hEa^?3Da#gInCskYgeF*H3Q*_97wjxS);eqTApMLJ&)ReHEir_m7tPg7WiAZ<oz)9c0CwFcOpB0q%qy#a(~V{`B2$H;a>aYas0vJTXeggoV+h2jb;!hiVi0o=G%Z2LGey^SZ&MlBEad!92p5UcwE;Cb{8Fmo8E${-EI||i>XEIt%YVB5n*sKgCxciZW~lW;jLUw*njR{0N3)A;#*qXB{!<M16`}k^gPIPx4KxSZKHX}uzf=uSD9f|^MvV4-7ed{{w26J&qwZgZ?@M|^55~=xqj?d1k6ZD_PC~DOsCPLSuoLv!%DAdJrMY?%!lJ5ol0$Kg_kFWoQWXan5*EInHJG{iCL`hbib6^!gtO2L-8t9EW_fpoJ!P>lSe(Sd6DxG{#0T+UYPB<4!xA}ir894!|BgK}`H1Gm9sn*I?(yMk=9(K)K`pxB&E)(}xpxQ%^TCTwgd+uaVp?&ZzzxU1G;f4%zUHZ?i=*!(5tnd@KYf}gQppg>GsO0Ew`GdPoAHcztV~Qe)V#oEdn7Tmnn+}2Z$q{6S!HXD5s`E^p8SWPlHlIJFf?`0<Tf#$zJH)*3pRBNgElI)DrJLEKJ#KbhDE3W&GO*J>YpPmPEspjdt+Qwj1Pu>f+Ct1nm%$E!yf}0Q%&Xsze1M41Ul|RhP_0R6R3KZL|%y;!{Egp@UWktjfV~MJL#l@^a&1=Y}&yL-nwl=vo5UwXY145K9q!ujr<1B#Rk9h?Ju*_j$jx`96x`X%w|^4I1}-m_S%Lh^Nt_iVstQzz^o@_Z$$L`nHV}<hy{~u4*JpUf=)xjREukpms(^TZ;QJHs?J2I&Az+{lY{sUDLV7!zIqz@!KnGyCug`O0OAP34)(-7s|H(`bc3(hba1<xB(IMFme^+3ZA&~>;ovdX#(0e&!oI1O8lHD$UrLy+GZX`f^<2y6TZPmVNY0NR8%~1fP1A(?vZ~CoHRV7g`8f_3z^cNdFX_pt{^IkADGCV9dz@bkiWPZ6dc-T!)lix?U#fkTAz2kiIY_4v3rU)Xw3-XW>)rxEBlY_NjN%su_>q>NGSnF6K+N`i2jKaXno;5920Lu?Gl9XK2;-p~CI<}ODdo&MeX0ftw)Eh<b~(b&G~(b;D*F8NXR6M?O8>W>#hGD?YsP{Fy{u$4OMQb=mo$>Y?5N>yW@V-#8Fv`Q1j)wG<IDl$qx+Rx92aRR%=1QYyYIgdqi$VN)%-!^&(snm+1#P=+r_EN@)p-}9okrR!T|k@H03F?L)dCWxpJ|T7_53d$wQ6Kk8icP0xEEn?XFf>7?5w1HNxw0{ouZ9lu1v~hG2N&!(;m8vPS^EXgn+tAHzk*w0U0LLFvp(Y;R@J{sgcr>J|*y_2BF8I+hMx@>nlSMzV#LU>LX}Y!GfW{<rXegH~ANz8WicZ8D;HFi{QloS`^UZ}~M<Bk=s+t7nXoQ_v8j<qUP2=H>PU<D1HMe&c12q*BA7FI(;qXg1xHO#PcF%6QXYn6e()9mT-Zx2^8RCWD-XCZ5$=Tu=J9h?WnJd!YYN-7D)Ji1@iW39Hh?@169xuqH4@!^B2-tjfZX`^KX{@>kAA&<0tiPc@|I1n*XYdYV}OpL2b^@1yxC_?6&z;C-V3M`Th29!|(Q*O>UAmda$>w(!}Q{mFiVeKR6elQ)^BUERUhKw-QXSW!`HfmM6D{zl@ZOx&#2oF3~?R7ew2@-~A&cdv0o;)hQ-bS~2N7ZmI(C=jhi(jFQgv(ONVDI4t=Td+#I_1&c6?m@4i6)b>p<Jj9UCTdUU3nSD>m(DJGUV<_wINchej|&>2t>6YNqS|%LT(|6j8Iwb8z8)b5cP0|yX<AmNz^y?XDFUIHW<1<sUcG+*vORt;2*&W$BgE)nN7Jq%eI#)a*}}}?E_pjygEWc{@g}#|7_@#3$Qyu@7U{x!_C^{(3N#u%Y~0i#5zH`lu;K-mzUY%5#lmc2PN*ZOTHSgMma||m5`gsvcSpz1r>f>+`VnrLOC0#&$UC>!x6IVn?9d&Enr?s#0e#fL5vg!P1HRG9m#_&5EsmDC-C=X1-&<-%hfCeh9kuyCJQEwrX-s=<J<^>{64PoP*F;lT)o15I7|tIRa<Xdu{<M6_wW<YUya5nBT=!B-J<{I^HDBND6?`v*DbTueuFE=rPrxN&2lJ7=-XX=oZOG_XgqP>K_=Z^d6|M9o;&^h2+h%mbJRmU3=zmZLa-#5&<xTu<2U>(CfE-k7%~^!F$gsMhxNrH@cUjXO4BXcuNZ%N6toy<CZmV8gDL*kl?qe$kXT}?Qa)75OlWr(urZPpl5wWH-Obt!ixa`F>wtVpR*~|<0b_M#8iPb?kWyXy6g7Clb8dvZ8L-^82q~gL;=%@rN@)H>7%U@l%`kl?MXSgl*(@9+`oqf%tq5Xe2vyv;v-94Hrufh?;Rb<*3ir&{!p4OAtg-!<t`Ds8P2TGlyQlM<cMO{V7Si?vqu}+M!MISGmb;yw_ehUq7>OcB#;V<1_oG}DnX;)>1)i-%9gY#><rMWY?;pn3K`xfNirdx&VCO-o=N2X$2ZVkL{*=I}Zc-6dG7Sb@uR&ghck<|)zVKK+ns8Gen{nbr#S(bjI<gU4O^;Hgh*{s?v9OodHCUi>t%Kk(tIP4vFAjR8*hTAp|^qgO^B=sYzlVF3J=uRU=ilJr{ytq&M`HT0r+1bP8rhZKkBpVyvpkm(0q#?CpQ6PQk*%W_b>>}qm1ItF-G5w;iwx&Brv+MEhHse@(O0m=XryjL}RK;3|r_Qxv?MHGLih_$YoLMoH3{LV>zWK~X$zf{UbPvyDPndvD?7=KqCavkgu%e5+y?!j9LLBE|{?Pc*D=xHzCtCZAa)kFQ=VEofWe33sWSO}c(1HXe-L$LMlJ=g`xn3<i-Tpou60eG8U*fO?yz@JHVE0an`+@k$G;6F)=HRZ;?{h70u8JwIMo8MWch)+UvGZ}O;uMp-OokU1XpU|wdZg<sDKnnHUe+F1dDwtjQi5eWv?N{&Cn#qTpqaY*(Ec-AX*(r&>2^YQeTl0wnxtR?&r!c}B&#c_X!e2r(chISy<kBB>dN2vhXSD!cs;ro|G>*wPH)D*`@U4&VpT=TgDw+`7dALo^ouenWwPGYd1~B~k%U)&Qmy!s*6N?L{xO8k7-Y4y3(QY~9H4A<4i9;7wsA=^QWU~-p`J?<5%x`g5`XD%zVNfSRMZTasitlF<kdfFU{<rVK7Wy2A9yr(A!aHU*rr&H<l%~2p1)$;9gC>$K@rt6Jz+V^MM<p=q5~ZfqbiW=dyDP?M-_?VI$-Pk02d^On*PkK2RXT(TIpobJU&q%(jLUg9g;^ma*g_LuKb~Vt3FM!2Hzdy>}ikS6gAt=FVbjcC&6Q!$2=|i<LMP#@Lz}IT8<*W`6h5UQ~#G@>f(v?+2w#rx7G1Lm3P)7K_Jx)9NV~LO&}c{{cEO&f5B{ZQDv^;gVJQq4nj#zZIw`LNAVT670GB>IGoz&-CZ;Bx_03^tjn4=u5h(e)E`)8Ox3UwYS%+jd72A%;pU|6j}Oi2jsR<!kFWe+X+Yr#crU#Mp0f_L6f2&lPa^H$Isa^xG;-F_JYIFzni#pvE3u&_vP9(t&_UkCk5v!E*3;-;L0>&Wl<a=&CcQ7y%JI6nBWvqv!|{gUn8D5Bjy6hNa(n$?fxN%_aeTxOr)Mf1Rt=&3hkJcT(pms=Qv@=oEq(3(`Be9y_e^l<H8gHzF}W3T>M4Er->(yr<<`GJ#)gFC8bE(Av;d$xvkhJnx`*Qy>(b2L%clV|(>TX`xoi59ZhB8pUY`#hYF&ov_0?2q|6cf$LjElg3p{w`3GBL0$iv3u%4YVu96=)~6AJw-f~fx_QCu~0#$pQX1DnEve&(_1)^ig?s%i1@JiD^K>na<JUcJe{ymy9700JbwCVUcic)jHZeF=qad+CBOb*U*NcyJc8qrm=WSYK>OSGy%)|7CWY3NY3NtrMl&M0;~_^)*+Dh_5WWvLT47>R#Nw=_URKe~h~6!%;HmP_yXu&X?5cDbNpOnB_S(Z9#5FJ?&sNW{P`w9wIQGan`%Z1oYqRC{o06mP5c>L9q<gs?k<ZYc`$664aq6#5N~{od{%ABU32$U1r!lrkJbHy%q(Xid0m1D9?L+$Tb-)lVJxQg@*Cd&24|L_DN{P%mMMr_!tn?;=5M&7IiCq2?#LP%(!1eo3o2%yON;JW%8LGjq&Lc$|7)mx*UyBN-K)HDtze4qv*;FZLDhrByn~0E<_Mgy1LA5>~7(fn8O-v<dSa~tQV2MfTq0r#dZv#vMJ;=$}?{hx>ozFAD37X>kvLrZ#%ZrK?aZ4-s;i!{hlP1h_K_uX4dH<|C)9OqsQVIFC_I@o$X0;wvs2T(Q0P~h|RqC<Tj6;duh(b4EGN*v6Q6%3kmB<!4U_k=7jbhkE~`G@3=!2qjF^qs9HeEpk53|X{J}MOmMCL;;*NHiL}5e?M5zDNPBj1(4XlkpsR`;x7Jv~u%1Pd;M34DfdrzQD}9N6qITneH*#`06__KtqOtNVLuC(LM=O_){Yp(}FFe<8C-<tn$=Cb~l_q6R#oo0zjp6fyKEi<TqKZW6e0M*Kh5oIx6bD1blaYh`WF}zD<zKqPk*0T=nnL{Fp$;~J>j-NvI?B1VyhGR%nA@LN#Z(nXu0?y4lRJ#ts~^ac^>oO!HR>?Sq%G=WLA15ey?D#nsb@OK?fnuge>Q4V(G!*)Q<Wxwz9m#^8W!|Qma%|Fi1URAjXZS&KGgFpzuQ9K&8Om-q92^WF@%|SZ_?{F8Ej{>q3=#|usa42Bh~#exQIh^+?Jl$Q%zCko^Mfs4B_zHGx>{XuE7_7Ct1I2WO-#n#5%Xd=cu46)fNkXW=|zq-gh*J>g_dh3FyLWaYdhOy_nGsx8-l}=DJhg1?w+SP3s&h`f3KV!odrC_sID}EcFn{`Cpe=G7%tY=VY=uN?$SN29@VX(ZSF=3n5Z{{JDuCo}G8q@iXZJI#DRqVcvM$hIzZMdI4EAqznp*cRI-B7Q~LQ;B@iR7lS{%FPJ^#ecZ`e1fC6du57rdMAh4^9lc2vHlvzGg9+LN46d>fxNQ9gnRS&UKXZnt8Icmf-sZ)XpMDq%Wcxxsm#^+LmFWl<hsNkUzmS644yCCbCd7WN6_HnY1B0?y4wn$(vI{-i+ftpQfzYHFX;Ou=b<ry_+NzYz-z0+LSQELypKlbMAy6UQm2w|U5c)Y`hzyT3zZNvux|1^mlG(Opr7;bc6&HgRHiY!C0>Yd}E&Q{8&cO&*Wf~{0bu3`uvyAQWsYrN}@}CXA=`W01Fr4Lxz8!IIwFQZJ@4S7%NiDs!R>Ab6G%UX`KzLD(WTD-AePy9Hj9<JjHV`QO1(>)h@F%7?eU0KuDs|d!%QzR6h&yxH0m!O{+)1lv!mikyvQ3K|t2^qE&C&|Af^^no&W|r|UdF(h-Jhp5RP+T2Ay@vZK6ra^v#eVfmN|D8+#B=Wm79o87hXk30m$BG({GoXDa1GKz%5gZAR;?~nAPJLlaNiM^-Z8v`&VKdELh~-s7)}QGyl<C%wT%0eKl<B=)(>#wPxjH1lU~0k9*4YqANpRj9F`X",
    b"e@2$9TNUymsLtA~qXBq^6;-GKq|98xPCKeU#OSmvP`+>vIlZe2=c$3ytXn1XM&Nt~wSF<H^L7hjYZtLn-SkAdEG3t+u;Qz+ys;$P-S0+7iPC0JLaqH8sv@QQt7nKzg9upXk8)x-(|;8$IvlsI84}f)FNWHGj6GWIyoaW`wlT~Z8-1U;uHd)vS0Fu7?K6dq%YnGbEwK6mr;wqEcCAHTa%#%<Q0^^m*Z}lg22i{8hdL}Lc%}<b?CIn-C!IooI&8{9Xuq|!>E?OVplJRFGb<>mSUZRx&fPh;g`jVB1++RU&{O^Q(V(^SYFR;(v22DRGr-G_^dW3_;jc9L_uE;_&?e^EVh7c#@ZTJ-l@cf+>3!HU(x4C9dV^_DmL;F|C0hL=bm5Dlg#^~36<Oyr2VCxYPSXYFsy@Sjg*)8-m~+y9n%865vvXR)V|&hoN0t=hn)?!IBE~;oFdzOBGil9QE))q!F~IfHlK|SMA6Ikpw54!4Y1F+x%%z4BaT{$q88Yy8M&g;B$OWgawl5a*FXdxAoZ!Wuxc_-u$6eBIQ<&L{t!1ruiG$A5&gVf7iSg=Rfn}>cEFKU*#yP=g`o<i}sAyfLT~!5?t6{GTw-CWUSL8_B_V29;Ajkn)pXuLVoX#4r3E*rueoyKLAUb7k2%9@${@-|8(z3N+^<45kb6U!whC<T)txpxYiieR&9+ttrgeYfdVRmCHlC9iCz};i1oz!7WnG0~R4r-F3SWx43KT%L2+hPKX{n>-bRq?P2K0Iu2MPP>e-L$S*8nnH-#xR{N@?)jyI+rH0uo@#d=io^59#VaQwAe#~DTmNr=k*>yHPap1zCVXepsQB?-4iY|<Bez`YRIf#Oc+<vzKChg&;Jcv0omEd2LI#F(~8JD8)os*jdG&F+2s&@{-A`i!w}c$y|8#X>$OgQjU1n?>mRClDU}?pD^t58IhuL2M#yPEH#gR$huoqmaa_POMuO#y!)t;6_u#1XmdtcP0In<LC_+c3e7z^UcTyBa$0?nkOw!)?C=t7Lkk1IjVlik&4crWnreg?I;dX6i`87c|w43<-VaYjSWwi0=GZKefLQ9{{F?LUZm%t|l0&R{Jqh=`-lf((AqywOvM!JTk$LUIMJ&h{5dw>^TPt5nubErFLb-_?c=W+BM3+`PJIa7$qm0A9cks(cj|0CJoHl^z31H-a4yughtEEhw(ho(m2IF-H8Adw{j{6#Z`kPg_N$tV;vKD!;o&3%asaAPMQmd){#jXPc!&dE|dOu9Ip|Mo{_P9?XE(kQM7G^q?>CG|P>{o?;Nn$v|Xm~kTz`tvYV4~AY6Q&yd)JD9Lv(R{eL;AsUcJS3y{Au!UAj7*_T8@1BTq1cQWcPFUVL=I^HPH_)CwuV8d?`JCZ{m3Y1LPl_$y95@kGEq=?TLTH*3N?UE?Kp*bjta5G_>m~d5x{h8N#_KoS%W1xz~g+&kiwk$l~CJJADIT4Qs#4H0R<wb3&^T$1+DMAS#Cie0@Amu?$_wpMdt(g>xSw`%Ki6;YD*<s$h95_Q8Z$@bC!g`(0D{NWw>D;eRlD)$ysxN=fE?J-L86%@+a8zE@3$yGn;3l*ZEY>uwEM5*63Uw;hOcAG`}fBgl&G=W?_z+6Yf-8U6bi*gZ95V+p+Xd<ZEyox6*rszURCp!ss>c*U$YFc^-@B04sDUKqt>G3q#t1RE(lyPTNKI_umx*(YfSy?|+$z3839i%LDo}yy4cCUB=KN3CSEO`t%wX#ws;(>bILtkj)xaB=s&E&HTN<hx(MR-8+d>c+~&OZRF0{gND$kt<}z`|Kfx=L+l7Nmyaw%mQ2AWKcNEwh~Qz0AjD+P7~+~tY-HObrHKP6<AeGGImDh**ffPEet`-Gj@nTaIt5e#HVpm9)fc!icnGMLkI~xh>A?0DmzJM~>gaa-FY>O>3;I8M$a*iC95OnSR6A1l*Gl@|ue!H)6VEbB-EpZ>l=ad`Y^~vPp}h=kRH)yf=u!IQuqN8x=$>wPF(|iIj9*aQ^DX-#ERv`IKuPk_)<jN!F8_&d7yiB-7L_XLJvRW`1g`<QCrcwuJa|GhOSfhWRjr(A6x$$gWe+SBbXl%dfes5px(|KZFtV6t6IUOP1+ktP)^0Qham+30Uh}Q_jId=@IqE#8B1pE7gzK<Df;t6~+5z0a^;`H;8KWEz?R%OS^C0y8_mUceEh$4iqk>rS88&_P|K45Pg6DotrhrPm(}aOe4oQR|z~xz)&6@E)y@dL$6@*Z@#%ikZwFlv+Z}lX8^;Em+7t*j_-In+-0A!<R{0hT6qK-!~t$zTc%%JwNY5g8E)_&*Sw#ra}iR-J26x!r!O&ko3<l9JZv0sSst6M63e7XcvZ=hFpKD%4+u3vr&@2`Hy(p$O5d{eerfT*n+s}Z04Q0f7eqNn|P8reXI5aYSzCpTl<+MUh?0b^8GfgB5Wsp~8DE>F%(3c?~fO-U~FXFqx7<OFLwV=1%$GG^jzkA-Vmh>GUUHs(0tbV8v9C32Qa3j9oyVvjslbyJ*=OCm}3gioj0QLa)>wzikH$4(7eiL6HE&Uw1|t)zL|MS-5&05c#g1ihdJe5uDBGHTCYeSLb$7{4z8<?L0z?^o_@OH(-|4^wa^TGpTe|Mji84v17*v_f9zn;-LAHfgp>bg1%<jo9@_1yThI3gYg5&IBO1N8H}UaxYQ?pbR0+gXPori3NLP5-&JeVT*}Z-BC2?KFa6ZO2WODT<FD?&C1Qja8QBr8H1xb*^pXdhkIS)ubW*)8)`R8VSBzndpcrk9+{!-3?8mph#4r>#pAJp<CZiakEvu04l5^YJk@HZNv&3@w$!OWH?||mQ^#(x6~rC<kA58UqV7djD2l<~6auG8sP?>cHvbRbO5ca`tH+JdSju%RW~=ve1rfL$pYm1|BbW5v^1<WS;E_h%*2k{VP6c3m+766(M>lz_Ol({Rf^|91j_$2mN<P3A<I=ooD`dr=+A8c%qn<=ecqLuuC|7_}p)9FrX&Lxas~*@f4>*z1Vk&8cMMNPT_RE;N#1<{9KFnsEOu>+J98?w#3Y+pO?Y1wQnq4jkmm0&1O6BOPBX1*P^4RE9&wEwkB0~Y2-T<Q#E@T>E<R=%h^MJIQ)wOo7L3C2D^>spRQ;NCH5IJPe;mE;WW-QkAe@M(1QU5?gnXfM}@Y~gV=6{AzfV0jEvLe^fGS|@=!4Q#fm&UcjjW_;br<qaxE>7{;0`AZ5bq7k#Iie>RO~*4jnM+{NCb=+jsT;W`;V8Z8Lcs}JdUJu;jTp)O**un*wJ4*#^EW56MS%e?|1nA+bzAGMgVn(I5r8oYglkR-!_XP>4sQ&D{g{iZ{Wv2BsYdC3k}oshpac--%#X)ExOrh-UMK5BwCTo<D$yzH;Dneh(Jm2w;x00$-uTz<Ybk#6i8-Z|=4@n{ZK>=@M5vXOP@*8A*71adG8V_To>6K&E^}@E3v(gcB0NX_My#3#%bX7U6WtF+%7%!H?24v8IT(SnT$Sb{8H4Yz#p*2PqH{!(;f3$Q{iRsG11q)yk?YxlDBD}EoU=0W`Q-zhgm%{V^45NdjvZ>(lMiB5JzKi9Ww2k40wv`<T!mqh!FS!h^4)cOzzu+Srm_tB*x0~iEvq{x`qz51#<IaZwFH?S#vC`tf!tu8!Afo}A_^DR7{cKK{upOBI8iU^M&j&dN|l0=bLtUPJb;IYid=+FXr{6G#4TT(D6wXQ=st{{+qhlHjSetEq<&$T)2m+LMbk7>i`d%u=RP5I3&A5Mdobex1qQ#mT;w57E@WZGkQmy<hnc?&l5=X~N{qr92KUL0BB@mI+04{x&eg_&8%{6XeWJIyYvOW*J_0Bo+wGuFe@TRyoEeY4)jg1y)kj#Zl^sNFRagppXG;QlH3P>8HQr{Gz1^$MQ6w0#XI4o((gIb|lf7+zktex1G2169P#FG1M;zcjiL((c&T7GsN|><IR!?Y>N8?;j2{`wKnzG>aY(5p5UybwJy#+jPln5eb@xd0uV`aw!jMn0&5;bm%*WmnP46i6c$R5Ft5rk%KZ)0*wxE8l8{;A26U;?QBpMWv_lS{OBP`g&wN6IJYl1O0SZ!$>Oh<Q`4Sn-)nTqXIcr+`N3uA&3}0>n}FH|&P>+xwvncNFKU4A0WtMK_~3j#ucAJ*k{qe(fA^o&FtK6(gp=N&Q1Djq39O6_ZC2aH{!oG)`?gm5}Xe&X$$Cw1Md==4iEga}Il;3(D~=oOdGcePveB({(clDIH?Wfv+i)7_aPbl*O!~pVhsnNn4i+wj2$}iAp1eYq;a3C-b95Rur|tFC4G9Wck~l+)^psnJ`GH+9Qv}AyYlVz1T<VVGn?aK1smaFR0FLo6vQ}?l+gXxKM84*TbVlIaBf$6+)27d=|fNu`+`XBU;X?h>Ru9k%9%sx+Y-7P0msl?An-vGiP6o{~~V7J=aLl`GyIl6~v9OTRZYe>6azWD5TpP@QL}1nbU{o*E!W#ov<Z+d|n2QRD0H~?m10#`I}OA!Cy&%$GNmQMTxF7;X=D>W%>tFpqRK=oz{;#t1r&bORz`y)U}XaziFgb#d|izI}sy2DR_{u4)rn7M0Bq9v>vaQXb`K?$%v7!{YLz5QDm(~bo%U)vC6?m*qvB}B<k2xtl~wNaco`%HqC_Xp(#MDpNR~bvum&RIRiC5cw$D3v6=r~LdE2W4)!c`hXxIOZ`?Dbr)`$zQJ61hcqt%8(B4l&KStH%_)wF)ruGL*nHejY+d@(xqts*T35QI$;#D;fjv1g_SEmT+PkD^V<mx7ve+DB&hCC=Zl9^5UPb9xmUT5EFo=>ugbbY6g$}UE`!bfSCeq6eLU@AZ*(vXYPghs3rf;FcQGL$6(!=96EHvze<)`#lb>?im2mksc_$Pa&V$_A@a(@#>Vny|obn}kxm@khU+2&x?3>kv)+4J?k-{~J`FX%|LwWA2F7Am7!p)OVaA{TGzQGQf+cenODISA~65H#|b9Fd#i_d%y>PR={~{qUK2ppBDBuvJJQXMtU%8i?zdBB__IOFi&<w%3|Xao?ry)I`imy_y1B>XL*&8hP1<5(oZQ-?+lzp^H#Cds5ak|L-U|jNJrV4=vPoBpc?+>U=?~N*aJ$RYy1jNGezSUL(AuhQrYQtPHIp99FKLe$~-P-ob(-#YAs1NXBM!sCz-BS9n9G<GJ)lQ&ELmukzo7cS$kL(=3?HobVXo4)N`k&iCXdQ_vU4<LF#cfs{WwVt!KmVM*Z+XkVclz%eAs8Uy(146vqhz2YUNnJU0tBn?{5dN~=e9OoT{>YOk9De|rsUWXG<(wDWUnS!%1E2yvHoeQ;(XtmKy?lZNJkA{LnkHGV|xWT_4dot_fR9^(e?^W_EsxY{MNt0-W>rLK(>#@bY?OR$#wJ%g9tF5;tS7=I-x!k_!}HA-I5N&N3DR@>JsS|FhjuD<Gz?(GZZ_pYGN=zWu1=a7Ts(I9L$jr}H|YU59jSv=whHyD}NDzz%X@VH^qrRVdrk)3SBQnbEh{H4PsjJ%*FHj$jmX0ole2;UBO$04hwWbg2CQN7y>T32Qpn$1czYDX7k``e|dB>O+f(_zq@nH|Ez#W@5!kt7|tD;J;LC5jZdcmRW!3b*Ej^eJt{ef7UYr*I@UnW8VyxeEHqW|mFx_}lss;FhRR76e755&W{_#0v8n#vByV^URl4qAVP?xkcBv$;ndA!d-sIP~JD4jz}hG3<^vEX(RLz1j}O)*+lxkE9Ugdy5};}VL39_*z#K8*p`@vw7uu0cLU^-_jSW!l63KQb|<`xI*Uk(mhs~i!R0?|w;8xRVk6-i3M&0dVZkxxP+D>ckCyG&SMyPp4ii;=2GoLkkK8LT-c;f7M#7)`&j6Q}g_w;raFx6K&t~$05eU7JmnE0Bp-ZOSqCR8cEw+zx^=`jy@p8=ZOk-tPm5a7f@m$3ed2-hK<VBsv=O|YxD|f?g7J0njl446xQTopdJ9j1fH#}C(+9RfmnYT4GFdx}|n>>fh;kijRW*ljChqvFyT3H-6;y+;>DO~6dHTuXrZSS^-F3WOkVA4#>;_jA9Qp<G1I?FwpY(`<5y2IdS=++_wQt*!I-Pa^l+!DvHU)bohL&X{xuIln<%6#PLIaF0cCCH#XwxD`-Lg9f!6MNV6iDEhwe*#eXYo(@WN+H`gG%@v_<4SSiW^owvFw_N2kerY)9hAQQ<%ir;!6=QKt1{0xf5UPKo|rGME5E6%Ifkzg4qt2$WI`@$YLyQ_*zL5nL-12Ng_~ZncD0mSj^^x=gMZ;U$z%UcGZTst^S$<gXL(=2kv}Ri<s+T@BG@|*k2<ZtGEq%{E2i*e_|(UV<*NW#L*@u|YrU1R2B$7~`g7j*q+U39o_NLb^@R5tUi#*PKFh=m4Nv4LnjMRF-RYi}KLm-v$0R&JPR5g=m3PwXOiwecTo2~V_v7%P1a)09#fXb@%GXLo!-+2c67WQ5!lx4s{i2&@_i0=g@7~3wUbHB}`;1&>eND8&`!db6F&?9SJ!Rb!N@@j0kbQJf3{Z<d;vV(G@^qf=uudXAG>*;Go=p+Mjp5S%&{Gy?$><kGpf+74H15@zVqMn1JHu_`Cd7mT<R~Ri-b;Dwf*M+fP$yELa^0ye5sMNq@&{2zMupNEt;)S6xDZ$0);Bg;Rc8he>}*fi8d-paBLLbv$q_RB4-&>0TnUOL>OtvpUD)Dl2=YYNP$?>r2T(oX$HfD_TUtO^oXH!jAJ6!4EZG2RuBjj!^gmK@ssk!!QI^F-j$%QIGDq|WZIsfu{-rm)h@u-up6%Z`nIq(G*J{@H5#3&DW~T4uf%qBdkUEf?E(~;#DCg~9CWqiPD4dFPzQJphd)!d6P<5;>IZ*n}P6Hp)+>*YtW4(J|oBJViU`uZ+C5wxd4t+ngz43c51jdgM@owY+!EaR8777y2z8!ZX%z*FJ$EGTLS0S(CO-;6BmfIGv&Ptei!eu@pEx^U`ls%#7y`>Z~I!_P)O(~fdjKQH|GWJSP0SDj>r)B;{nbvn`gd)%Gm~uRo9hvn|+&CEKy)>kH@0AULvRomBlx9Uo$lWt?{a7+*yiKV>Ihy<Il|r?FAc<^8A2I^O=jJFESO&_fRT!j(3eTFxV55V+Qr;iq$}nsXr(<v*zYG<<|CW%DoEae@Dm{CB-a>z7e=TFW14o-P;w<JJd?*5X-L$46X_?#XwV*tkR!N>ObQw!dgnenp+JdDN2*}2Qt@W45AftHM;`S5X&k~|`LZ%vCc2iAz*y6ukYt~2LdMC}A>3v_B)z6Tw=2rS(7&-3pwBAnz01EY{i`y8QHUPy!Mp|{CCt#+p0WuwpfR*`Ax&XjM>{G1eCE)#PapDX@n1kyC#UF>7|Jw*EMG*18SN&`@4%v(vC~)*{`i`^JoM71Vj<lIQ=YJ8Z-5N=JDo=YvA+BtnmY5NT%`<|LyMNCW9^3l=ppal$j;u!yEqv*V-M*_^qSZQqI+B4i<%?_r)TPnUg+w9j6hLr;n5=RQfD=6n8%&suNbmDDGtqQU;QF<9FPVj?rEU&b_RRkGDcSykUZK{?+4-~=8Sz6p$d*jD!^FNVg{szC)5!w6Y&x*jldnGn(=_gff9~aJVYC@scXiZt?4Q8$X|PH?Q%jUY*0_`F&m4}6qSF7w6Hstjqy8&h0h@z;qyYLM=wx<p!h+TN6M9!*_6b<A%;MCK?!E!pk$5p;E<NI)vEUOBTZ;>bP1IK++y(ApV4p)g7?MG18P(L9L;nWsMoR1VQ}fkS(Pd?Ex|{303Vh>*+xD))j5m;rQGXJ+#B8*k>-HvRInERIK&DbUkr+vk=zEbLmqNlp9p6>MOaN$bab^wN?P&@<s-4-rX{<;RaI_@!Uzb+-0_#pT8}zlYN6+y6laz>{cAE_0;R`Tb>jPw#z1M(z&1`OnK9}y;5%GX-5~HcWP{&Hv<izy><z9QXPv8Aq6l=Jq(QBkcw9F;U-&u!dRI-vYMyVsBhU8mdkg#tD%~6?DIKx&fv`;=7SMgn>TuNoimBA6T9ehVIe%|fPSI=eD;+RZtq-Zx3ezMR7B)fyfOsO9f`Y$g?>*g)nL}`XgSw0%mYEV0gZwrzVfO1X}O^dtvv6-}%D|j&#5waKe-&w>2%qK~c6X3P8a&PjhUfWt#Q{+{);@%~IH%Y7uOL6wD9HvSc)N};rv96}TZMZ!Bp{v<85gbyf_&y+a)?GX`k@3WV9`i@Le7jqCG0|AkT^Aif>99ICpx52SJ|xUb&agN#S>`2&&h+l5yZjI22o4H2g3g0p4wHFd1LnE<EN9f((HUh{d~826+0mD6Oum25sU!?U9!{U}V)4c7<XRQ)KWy;-a9#B#rwBV;0>-317WOHqGLhnu#hA&=zy+!M00ti7*SQ9^MfsT{^Ii#B=Ou)-OYiKK9frvKDx7R61uAN7TGTGZsO-WKhBaCH=zwrY)!|jbhyat=oWXc0S?7;%^d7*V!4@J(AFOao#-ZoB2Wp6W(7M()`LU{Xr=U8|vuRoX!A|-GrbfJPQ5yfV@0Qa<uQxEwqazaCoS@8Dt0DcI3MkXldJzH&%&=`8kr{Arh1?%tN+*8`gJ-UgqkO!yVPAN=4}e>#*!2d1A-9&`$D~Wj(+^!zDyjH-v@#<~nv06!x7;#zXH7rS$L4mCb31uct*p0nd-p13q8iBV9+W~w2=Kv@3sd>ksD#z!u#lGOtZ5Vu_v~?k#_{~&Naf-w@X|r)88BORV)~!WcFr+cqk`}n26>rjj|W3$i&<{SG3ywK{xf*?gR4Jwb+b2pcE@R&RZ6^!c;a!@qMdk|vt=2-RfNsf%yw0Tng)HX>V&xLLrn;m#bFS-?E>oZ+0AQWe7Ykh7N=?qJ>?_7MmfiFtuj*(bG1-^HY>&QpYrk~tKmLHk@`tMCsS@Z#U|`bh}I6#=i?Wj-lxT{TJ{I)biU!lDS({orekV#ZIo(uHhRehYnvgMtcmhf?wD`s5>&pG6NiuTk!=Z_?wL|Zvo3-bW?=?Y1wONk?UJ6dne_w6t>X$U>U=IngYMrxfalSB;4=vS+0GcYCeP1r6SI|We@ritoMyePWHs!fPo!k@`n@v@^8f=G`4DLVoDD2f`!;g?8MPYw9UqXqoWK`=>G29NCK|>q4Z<t?CK}HVIYnc`%7r`mT4V7SLAl&p2{gtk-K<uR=voZbH=rais?!((Dp~m6Ije6DD?;BG6C%1!8;>dXHbWoqn}VYd*WFMGY<|!YsrpRME>J_s)~&Xe@t5O<#^v+z%b~hrM@AjBED~$Pg2)Y9jCjJV>+1TNeN#AC{9DNBs`kG!`Lb_@NiYP-sY}=L#;ma10(poxNHcOs4TQQwsG*yA8I!f0&V9ge1X+}BLdp-3u=--qiT(5rxO=v>A=G24gx!>mzK*r2S?yz^^C&)QZN8|F4WubTPwY?0k=;#1jN~8q!wOMg2FaM6bM3TiNs1-tVU&F3%JW1q)ORa)R%o$A<hvFCHP;aApV@cgc@av!WFLEMT|ZzPBUBkJ+B^@0tnUKCaaGmER}tJP5d$;8o+9_rsj|}>ED-r`gy>Wc7~NQzE4MdtJ&#qp)mT01ImL`!o-$I_nhHFI>we6~n5Pe(sz(meJ`7}H+}V_N=CK*`mTntkKohR`=-&;;29_7A&c_hFpxPf{-s>uX3%6lP{bX2_it3g-*18QFJMGzD)coG^K{Htr-~<BLiaQuq5#zfvj?&q5*0f-w4p-4Oc)NczP2UeUXIw-8I5R(&Ed>i8uH>bWUSV)ngWwyUqw+k4^Y|Gp5&%0SWq5ikf=V?tzoZ@1W_uF23P8D$4bAPi_PW;Zxd*4ZpIA}X3bTzM%sH~>5Q@+d%q~Q;5wf-2#%c9)?dY8qZZ!ADv?Ns{4_qI`m~`spNvt%*al1*ndB}2;1(RVu%A!1MEl}S78y|MHCpm2{!?5A3=myBJEO`Ze)q1J<7q-!=`nL~kF!RGc$q$h7Bs%V$<RGG77qLP#)n|u;(?NGM=wTo;$u+s{?j~?j3&MK)Muin)65Ak6^DQG%SFU@Cv2q#=B_+T0Wr0B$HO4<GeL(;40Dh2!eB-b(WOBo25o1h`VQ^5@vpSKr7)Cep%2BeGeVYREQ2OLv=TguR1C4xz)RoODZ)Sj}gc}BRx$rJak(Yc?ivQnKSm}7$0SZ|3IC?7dQiP7_yU>^nEC=j#Wy^_m+;7!f7w%`R6((`XM!eD*U$Vg_qUP3e`aC<A*~#-`sJOe|Yp~sv)iz7yD)T?rT6*g+E9bEJ^u)-JHu|16p)Vx?#<a;gL_H>*E!m<+pJzL!cfx=a&*&lCRT)(YU_+GLsR%t{cur(a)lF|D!XqJysb5p4IaGEu%bv&{+V`awfUg~&zXp_$ioH?IBe5X8x`~e9ZA3RQael8oE*C`GL6Q^b5N;C#X;X_ff<$Dq996-sEKJg+TTjd?jQ_8*P{+?2`#JPF1+qIR(px+y;W>_jk8lwWTE$!Bv>E#gLs>l<c>c4mnnC_Pt{Hl{$L?oj)_1=@(>CyzAXK<TsRLGo+RSU4%^fOWRV>rls}8tDyFDZR%zlJB5-?xB&AmA@5^6t_fXnuQ;km<zKqRv<OFznTn<esZTXKPL98T?HpDq2WDp&`3+XA{Z2~%vj@C6lvFll(C^b>UBy!!3}%!X$jO{-9`N{{XT3M=f8d38FR_WN<ZA`T3fzVEw3_tA`hdCK3<)m32?$GZ7&ER?PI^EM*T8CB<hS7z8<l6kncF3a}lABWk{aMr){UQlY-_h7dQEK)1cMtJrf0Iv(4@qq;Kdt5-sU8?D&SzcqPg3XfnhtF2Ew2y01sOMnaObf@u4_w+h5|<*@Ll-e|>h))7$O65`?Y+*_!X$StaoJc;NZ_fo5!Ua267Kc#LwiNEK%dsJ?zG9y+q1<nTH-7ebiKvr^(5NLK$M!-ceBXNsN%$(1Xfrs_@{#91FXI8W5IH}_oXar+!I_yK>1(7Qk%$4=mRvk#T*=Y)s7wx%Ayn|Aag<w8B)JS<jCH?k@*u`U)I*OWeZW_r4hGw<8$3LGdRJtpg`|l_LQpWj$~DNCLEc9B7KHA>3kLbxI#T$sp{VS*ytc~WPl-|_SJbX>0}Xa(cr{wzinxo_fFZ3+e8DHnIUz&#vg|uoHV+?is#tKwl=y=-?%Bwo3{2JSoJaQHR|bsD+{6CJ*13w5xU2QUnK(G|7!J%XTPSzt%R)DH?y5TVsrSS&_|B<ELeB0V3}K4j<z!MbR{k6ue=3jvN*=w3%2QlnUwI^gFXP<DS4@txNn}rnbM(F>j%@k65(osy7&CZg_8<T=ocTgx;#id^Zk3}WQ-<sbS=I4^{U_ojl-TBYI1GB68Go-qY+ET=Lg9o32U_rhL}}0RQC>HDnJN8euJg84S8<WD!2=mWyDq82Egq7bs;;H%7K10v|C4nBT5UeBkZ8Tp47tOTDQ`t{B;4^DaXiQw+si-><X$FPbaW^QbsxwW;f4q!xT`qLP2rgfE&qh_H{fuf8)lK&1Y50Ch@{tpix=__<3n*J;TeU3H6-a16)v3*{mS4(rW)+BTVb-;yRV_kDGi|CWC`sU{T;;;^wqzO2b+OL$j?-&qD}D^f>2FAMM3Y+f+Us#EOm+f2vQsp}i!(*)C5@&yLEB7jKN5-udS<-wLTZ9B55E(&e)YuHJuF_*bTAQYZ_iMbOtgf6xpMWLf5o>qhB-=ZYYm<ez$R_+<Z@OLN?rbw)~#K)CFt_*0w<$P9oQioVwupcO{nYA9!<=B$YcRW2Lt0O``QpLx6JvVfIm7m5<0TLY{YLx(xTV5Md>#`r5+HmH-|FqH!jHq3^t)US$?rB~h9w$<|}vijFZKu_AzG)=sLLkL+QuPk&J(9d<1uTFt}`ZxSbw4Huu);lH47&)X!)+`s@wymoypBNSQ^=XqSjIY7IK(lF3sWBJ=A&Ze)Z5+AFa&-o=hr)Wx(|9|-1+C9NPhw!U5eL%r@=29AH0LFG2ebEru5&d?FmapT(6#=@sx6ahA@&7@fFQBMXR=iN@l6clRM;7`-~gk)+srX_atSQf3cHy4XdJalQ@wYFe{A9IM@9)|E{aaf-jS??mpQ-g?7iJnERDo~Ez^nWk)VT?(pbfYa`4eo;pdB-?+mjdf?+84LlGAfG8j448&UBw;fxL+#GC1GJc!W)6LY|Gb#EuI%VwiEW<MS0;e2SPZO4o$-OauJ0YE$<$PQ{jlJQ(L1wHC!BJ<7XtGVmHaa>RYNql+tw%L+iz{6B2eVN#zJlq(X_;i6%51G{1^)RU7(pA2U=BxaSkkKHDSWIf(gf-S?(I=Ochdn53(5l4_d~2B8SCVEgS@xBgRK<+vWLD03zXrg{p6A9?-8V?<;i6941%+G(nT^6hRuEAieboB(O#lJMwB!czlc5vsGm#6Dqe~(LU#VLZY%=MyF@fv!B6l(!c~YdB%=Ysevu)_@ali1IErtyl_ANuN>uY6^SL~zlR`7_(2<Y5mVBW%kK~t(haw4z%1xdDf(Ry%GnN5RjOo+^PpH(Yv<Kbzmo<99_KO)0CnFq?mobvzN($<x~<8smlnXH0Nm5sb~mOU&~`Zw8F@(%C6tp^#ew3Y@UulY<n?cUCg*kNal=SgfsYq$q}Nd<HtmN3=Yv^8xBh=@|S9b+?AWUr7GH<MfYONb{VwdZndA=Xa8J|x2}KA{K}rB!{(?O~9a5_sTaJx!nc0hSf-d}ekO*tLh@9HA>)",
    b">is~o3}e$9Z~$&Y7E7@VTSa6UM4!bPNw(QP&8}#qm5aB}6v(LwNZyqeZ309bruaBI#Me{SErUyIf|ujoz5av>kEq)>l-Ovp_F`6R1d}43TmWSJc;Bq6TTwA<jqieRyuOan5=kT!X+!mE{YYK3UjDLvStlD@IInz1bR<U2NjF{Z=)<#YKH5!q2<+NTMV9p4`b<(<>n5K0REW8_D{_kjwuB~XjrwTR@nzZpVk(3ZwM!6-wSR6FL=q%irIWfam3pfa?E<{SNnMK<HjyAUg@Ozbf_8;qfu;%$#)*IhlEO-r`b{1K9xC`}g^s;QX4-cA6kZNo6rri?Ge6tS0k1|b!0J19WB?X>D?<&b;n!&@`S<tu;DADWW{JzA(x3;@a&w7<49p0z<VwUiK03VNd-emit38X_a@dr82^HRQ?hT^|Ip%+8czZrk#gLktA}Eo4H$t2W7)gK{2p^kia_~u1zhRB&zR*MUxvo~!kY?w^X?1^u=I+Nh0-UBgAT&^lFFLEVxegCnG^871E5$N*9Cpl!6hQL4=Ab|fF4&qH5Z?_vMGG=+pO%+&2mqt$?(pmf=g_z+sG3J%vent!uZe<1#tgMWZ`=&5Ey-xhb2uJ(lCVx^Yj<XAODQOg1rQxCi;?bUWTW|jq>6ry<K@$JI*EDY4|^Q3L5|Cfo5Kfo2VS-2zVZQ^85U4heSwI3E=#nfqW=r=G$E^{uepT-cb?oPOo12p=*cx|Ym4~g^R3vOkV5A3a>+QrK7ihdc!<WaWcen<8ttug$_XNp2v&Q3(+ZSrz1})!+d8d?xxZWf9?qSOUz5(H9V`QGIYV%lb-3?R%&nnE|L;6yj>{YLu3`r6O`^;tf!fe|<ThDeP8^#t-3%V=d|RAhjUk$h&1W=^K2Ed{MN7QcCtCc7E@5SCQ#PCLA40N<9)LG#k3?xOrP7g$l@XDl*q#}`3?1*(S$C!hAzT@A&@EC~!UEddqMd=_3>YPPt(cv2c=ECo))-%;oYhZU3nWiGz=`5Mpc~|!^|R;0%dOX@q5xRg+1Af=<+kY&cS&%HlW}vs`rJmnpuU5D{o!IFiAz9)_NT1lhP#CI?XV~y<&J+rXrxqD!_ZZf=<MQ(SwMRD1S&J|?jfE-WG`bGLF7p5D)TkC?S}j1VsCn`8P^U2EP@p8e-EK*Dka3!=KsgvGi9CbkH0>=hCBI7)B<ko&N}`z)=q5Ue|^>?5xBYPMygky?~?F+(R&j{y%oTcI(7F4o*tm!p~qEkzwSEGR&Q9Mbz;jo`=$1zu0&8F?ey-i%7$jr?sFK(cF?Pt6^UN01U)Z<QbJ_Qtfni&Sj}FNW|6h^6CQ(gV0Nc`D65FG9)FfM3NlX*6O#+v($~4Kig2#^LxVU-gF}H!mN$qW$xym>zt;OYGnsJ-V^RON4Y;bh6w%(7K5CYLMXAaXwL&R-S~L>Ha&U+XSqZ-s#69Rle%F%wY~+HNk%)+<oh<ce)d!=sB>OBR0<Vb|!)rhb+NyV!k<lU*qC&-zQkarDg_OfsgRz8LO>M5Lqx;>eDi!s)K?KkyMoR~q>@j9L+iow^F|)J{_}Nr$l9>k-tOG!s{?wW}a#F1VpelibS>Tw_Z8Qr6LW3IT=Zo)&R8`$L5m^C&P_bW~&9>U(d4NQDc;bE<OT4=Y)w1mVN`F$>)p#KFZJVp*TVYT>iUF_!*s_W@5v<{YAPaH6aEg2zl{Cll-j^UN%m0y!FqRu-w330f@9b_&KAPkLFn;dJ2tb9C=$cx;HnOOOTb+?^#8G9SO%ngD+H%fNC+gvw5t#Vf@RlXr_B>v0TnR;p%hpy4ds@UXNW5I}J?8t76p5JBWIFfIKm5ww$TI6II@h}FM>1>+MEG8;e5pzM1{w#ld(fnuC@Lt+C4W2CfiTjeFE?ID%*AfX3?&u(A2u@CRW}Fdv)(`~l?m(f6tsT6ub?N<y1iL@jI49%pdwPpjJDheVE4>smJVJU^~562OkrHOnZN0#36ZrRe<N-GlnMaO8ggv}j6Q{xNX#|^NgoSGLmO5Y+f?ua<(`m6QRMn+=}iLLh<Ngg^cBj0g@}=8dTsCpjd_}lrHLO)OPe}>$bnD4+gpt*u?E!d@0m{tF})yoUfi|4fQ8!<4<xs27*}b^aaMQnVniUrqaV>US^iogQ$jB$r|PGUCD~YyY?}%ji6o$c-tl!Mb7udnG3Wi?8-&nWtxo92rEE(t0+i+GQ0~eA1PaSIg*C&4^#4K+62M?n&^l8mfS%mWxz?PJ^1}wLCH0tDQa}L9D1;m$)Lpt$%umU|r4dFoju_;h&*Ix(a{}dafg>HY_PPPXOVLvPt44J!mN~_P0)_jX+vk9qY=sY${owM07VmDWOm@Bh2BjLr33j*bY2GDz1z|i{v<Zk5rZI<*_FHRqc<L@ecrn#k`^iBZu5g4+m4`3lqVYh+$$3tq0EkPA{?vUJW;NvWM#`2~6LzPUTWqJa)MRQLjglEB-r^b7oZ5dZL;Qe2Def3YGzBTT&O0-VRJqLm?}VCQs>+I;Yz~Auuit*@3T}-4B*t4%#96+uVRg8?bF-T|q?pr^>q5_0dy#AW7`|=kWF{maUOj%jqT}0(Q0BFEOF|~J(i2h^cq+veBB)4t4XWre?xSPpJ}n4_Vnl?0)H`j(Tjd*(8TGYCl56{S&;RWh8E#oxHi7R;;E<9p999!g3fi)MwNiS$c+S!WuTO*1u9oh1niCoj?on^nlKRq>U&N%r2^2RKB&C0I3WXx>R`X%jAy7o3+fKO)%I#)`x?~PewK^RUMs&p0dzmi&&hFJ1SL?up#Rg}3j=;u2fcI^{q$VoKe=kQ>dJR7cFaC89ToLN+gO>nnkc9h+M6tm|TFaN7f6wAyPn1Fc3V>)QFb)^(`R6QtYBYn?s~kn=HT-gyiWNcj(%JBr|JO6G7qs;pMw4r9%Ij|Lp=wGx5+RB9jP&p8lZXW;jR?Z7r|NJ`);t1rc$-XSfI{=mZvcix5g)XD(<U44;kxdKwoyMQKOqZlQoAf4gYrjnYOPS|piS${Y8tXm9hceBpcLj+(R+?WfY`h#Nr0=e^#R`(+4JL^1C{;}18cNX;IH5W<?S14xDG{1rdkgRt+AUErqxJi9lNV}7mr7z8MZ}lgBgkK<<!uHt#(LFL%GT>jfW1b`AwdsLY$8Xm4hk*6RjXAb`A6H8UQI!462dmTU1g?5XwG`I|q|evG>VSxhp!N9Q#&8_A<<mJ?&3T?(6C`+zaPo<%~$9w$mM*%X@wQ+&|#LaZ@gtDO0!tbwMf71)ab2_BqWtKSzq@bE*X^nlwUrZ?e#F*{Uilj1ZOnw=U#OF1#W<`;fiFGUf@hyLv1`$~;9Dw@h)3b?FTT9tU=bgLjl2QMlct+V6?|P;yERHq7Vrd(PY)4Ey!HVYqM|64farf%<^<4FrgEb@fzXE%hC=QNYBAJ!VJ_-yj+KnoUV`B9cULg>~wypOo8h13)$*(C$HbD{}EQoAo{8*2WOMHeM#&I}vi7dw3!v*}E;dt)e{>QkTIZU!^hy-DuVx80*#8-LZl9Ikdcak?)U@HYDgi+0pVtKqipjHVsjgVz=0x(S_pxbTDF7vLZ=_UlXYCPF_w;;_Ion`a|!DzWNwn+5yo$p@upIi?hkdxD?&zC}O>}0Icu?r5kW9YzV(T0Sa$QJ{YxK{uinypCZYg9NG@I)swNzU6T_!Q$h7gMRn*83(<5|&T3kMNbvEs)M-L0)OVADm<jh{(Te&-x1Pg2bU%ar`%Xv{jE_U(96=Am=CZMWp{7*sQ9W?KPSAh9AbSD%(ZB{dA<&~_XsEKm=f3jH#7vq4|A+OkyM&eH=l19>Bekjixk#`cpU~h0Br)6;0qg<x9Q?|L6<DJ4N|Klp;$I)Gq>GzFWpoMVR-bUG^}Qmz6H`%bTf6RF4YtW;AbJp5tJF5@3GVAHa-2oS^_StsB_EdWoCz9}KRJU|Hrq+-2ys2UT6x9@-(3m{q5wp$7y9fa?sDOVCybfJ*?>tNhf^J8-#iMP5n;g1X$8d<s2+pgqR4$XT>PivEDLf)^T;!O2W^lqk>A3lfbE|<m=rx77bxNaEtFJ+K&;pqJq-9Z^uM#yxkH;@PB9FY28y<34`{l0FvT@Z7<H<E1wkIXBu0sJ^LlFtkC?Es9oc<mka$id&urT43W?MmJc#3ymv=ZH{GS5esIy?A?)(CwS-><5w^chhOii+Fziav9>Ky=Yb=(t?okvaxl^NFjSQ+Q{8KWl4M9Py#)OoL&9tLpY?c@|Zm7G8caaQAsEu4c#QtewwQ0~dh^M1^M)~{*f_3k&a))qs6-{@EHycTj#IIU}0bS>!)$L^+?N+e{?wj(8*grdYj@*rAie?W-(KuzF#Y37ZHEqng<$?D+_EP6imb;X>Q;XT>M(gh-zzGuAD$_ZZyiY^Bu07V{eh~Bc68z2VI7vFXd-tMczffi)pnjE={WGrbwDCbi*3oA<hj};R(IYpTL8pC*%5HzR?V_gGP?XO2VmRJFBIN>uxCj-E#f+4hCtAv|kn<zyoDqFw!earz=$s_exgz>P*%65xB#P=qGw-JWYn`!F$+MlJ5KCCoUAMGV*q{d}KJ>a;34(&|GEXr0nz7e0cR`5>;$l=b>-l~mjMEuFp9OdYQ)lxVMU^q+9-v$TLLfaI;pmduX9d^{4YB^V{!2-hahNba>$RRPNB)GHS$hn!Jnp+SPs?DHoL9la~5fd;-^Cj)d%Atzw@D%2)sp|v}{OAJS_)`a0Ef=S)N8Xxi;=YO2A;A&|dV~gPU&x!XzxrqDli9<wP*S2^gU3&jYU#`vnr2E4c-(Ui?herGx4$`%+27pAL=;^!{!!K0n+4~9a-wlx3dpNSM*)OLq~1S==+s-@ZjUF5t>UlYd*}SydYmESHXiJYa1R!WEezlS3uh*$=>2~pFz{1{5-Ph68;^Aa<YJP@L95w~a1gfK<rN;#nYvk*C8db5rJY-8<r|$YNZRQLomCZTl3RjiOcO=)%z|R#iect?CAUu3TV;AHT`&F3ii+%b>Gc)|M7@w}IpKj2G>tTos4L~>9;AY>4-gRuq|T0$Xu<d9n}XiAdC9h#a3ve<q%9UX-gpwX*oQi&s(s{a-4#TLPoT8Pt#Q0S)CF7N1|^N_^c=(%NgFfrLr%Luq5SRc%7C1Q1<Y3O*3c?2IgC2vT1S2UEp4Eu)of|$vx;8#-3AK1me9go{mdY_v`I~MpUA%_0~Rkc(qnFAjr=i9b#oX+oFx=g`5P`E7fs?#lrP(b2hu|#Z+fW+-4Vi`n;wd3@TDOmYnX3dOToxrcoO}nO%chwC`{h^<8NI{uS*ZufyIF<oIHOe8v{jO$vYuLX&>)W%vX)5fxwO$Ess&Y6+ve`hw0XYLvuAj!GukLXp^v1Pl?{AW&xoN8$-G(8BD9n@#g}pkX=e#j9l)oO{BFoPw&0V{_E}SkUuN8#D24O25Mev`XA(r1yUQ&;#J^Y$$ysr$OHmbjj@sn?ViO}5^D{P@-!*z%eq?w1c!IjZ!~^MvUWB30J`Sl-PY*e`UT6njt`j&*G@_2H=#;SI|6K=ZD5`eC~V!z3O@mUxQZ1MM5&n!n3mnYhx@|_T^wYgm$==~OBUP}SYPrs%yIRSQ21qAgAv(bG=YbH%Hk}+B=+ttr~%OzVCeQ{NmEkgxj(e=&NQ96xO)+9#gMG;clz8{S*do&t=fthb3OP?-E7cNBCowBO;C(7j+XQacMrYv0nh5#9+0<d$>M3KC|asNDETFFue}5q_98N4F8`5n#8(fopvSae;~MHgb4e`*#EU7Zx;@tHx@CxmPH1`Gv`6~H)(NQkK`?&HV-s`S?T&CPjbS2CLIpSWn;Wy<z@HcL5IONV?tNsK0ze$Q@^#{|CEI}h?po>4&(>{$>C+Qj%2y_k=%BV>tEiyrauH?q1Kl$^z-n<P6Wr+%FChTvB?*gcCoh}JM=b9ldfp4ybw0~zH+s)wKi`mz;;@|LWCbV;q$I&6{}M5g1Lek#XaJCulLj%)K8_P?UF1(wyN>ya*xI>%+NeglnYImqWDQr~PwCeT#cy9ie7{w--QBA{k`q@Emk6pF$dCXQNzo%c93BUQHSa1K#TVnG?#BfF-)W=85C{;!Z0&gg03h>-w62uysnf4HIn&E^1azW2;p1wIt@n@+E%Or1P6=(Prxf98L)4&X&iQyt(CS1Y0Z52mEyT4o9*y3Dvpd8p7w!K*FEiVjQxf((-hHZP0}q=&F3(&8<4D!3HC%zWu}egwOfF=q85*$vyWXO=h@4^%1?hSAL$BA5Q35#YcA>}`MBX%y=IKAP>2B_)=0u?AZ;TETo=pVVBl-64IyCSHm_46rb%GrNiyF#y05Wdbex)8_?zcsX)O09UYoQV79MU7P8o*!3IR5zC*9KfmFO)EI=HJ#dMiJL8g3=(lv5cxvgGe314BrmZRU#D7Nvysnh1IrCo1rfNn%4uY|ATS6Gp2`+;jRS9gqL>v0&KgiN<BDqWXFLHl!srxp=xkgfm%&#Q)d`oxEDg=X7FNT*hN9eS-|lE-X{7&HL`Ez#oRd($z7_Kv8YPeJBv#XPjk&SagF|{8OkhRZ03e`kR-$B#GU)WD8SkKS><mf8CSD8A0bl8ft5m`L0r_zoLtWQ`FxiJg^UO6$jk>}<g5EjPmMqsC-?iwnr@}vz=V~m=T_>J$&!p})A|V%PmMNzYt*>1Mfclh*S%H<@8En9OyeG9e&CZ{SI@yZjXBG~9oLc$gpMOh@8|mxagF%|hI%6_us133SAI1A=|#`2H$~UrixSp77j@s{qSfv28O+22GrRIi3_VlXxJpOz)$hKLF$opJBjpLl=3-IxOS+&AIc+BxczxWdkyA4|N(s?}WhUs$5b^@7cfu^rP?$(UH8dvpZ+6k4@@-B|Q?Z<Cvi?Dy&0V<l+ho5$I7?LS2Hz7oI4QL{zXkCamxE@V#r!(!7xV634G$wMMK8017!xi_W>f0G7<;Hp3S#SETgrJG!(6mT5(=&ZnZ3b{M@AHBzPp24TF%_yW_JNLV^8_oR#S;M6kngT#UuwwV!yk8`g|_^l&1hKDSiblS=rWG;@~caAtS2x!G3j5$kCU^6l)uss=s15z9@u;spsAD8>@p&+^s5b`V(RV*hls1UafTWgCs=~<9=kzxxVLn0Efjp?_(#Nog;Xo8OiKV6G?B6Pwm#qAoh#mMT%9ArH=5ZS@uy-L#^*>0=Mv;ZhWVi7j`k>TMPFZSj_R;NA86^rYVh3;lJiZAO=LfeYY*8#>ZuBk_X+8LmeFFx7bBf&xDmOX!qBW^%0j`JI%NbcMyfD6c`G(k)dYD2o9LHiiz$!8nygQjpS2~hx~rInAK}OfY+OJU6uraxY8{7k<mFi95(U#{R`cZ=FXBAR7(%|5Sa8DihF+MP?WW5pG!eFxX}a_k>?izg*Aj)kiS+0W!2SL97~O;Jx$|Gb~g$hRcQL?0*)CE5mJS(f1vja)$@FWclVE=t?|B6Vz)e}xMcnsEf*79lFKpu=Lbr}aZL$)D|r~~*bFm=C#1Qb5JHFcp0rqsppsF{nE>NSBlGw;5fLjFa^#QN4Bhv|5n9|%W4l#sMVnVl_<qWZ26>Kgc>`=fEG@gSqc(g=sgjFliWjUBBwL9Vm?+ptxidM1m%wHJvn+s+0khVbX-4e`9Tg99>Mv#t#i^Akcib{>qK0<?_Fs=gVH024v(J;Q^{fI|;Cg8?Ih?(5_o$hD!!7Uto(j!<$sp7dY+I_-%DLL1@u=Y-PLFJaWIA;|4=_ZkZYfHJ@?9;P?AdWwnuZCwkISnL;Rr_LgqFT>EUoT)W`B4HGq-Z77tYfedb@fCD6eF*q;od<8-XCsM`_$9Ev1CcJ$5O!(3UY^PU{sF7Sz!C4R$XhH+;t-^WcZ=Es)IgUpwDWBM#HiqA&`?uoK?Am<FgEkVD?~@M}kGz|WB*4J^h!OVViQxoPRzS-!hy_)vG}Xu!P~w+xFDNF`S{3kj1JB?awPy9CTFyKQCKoI21NWNO1!?a}kiyu;<)u=aXhH&81Sz)kH<>SA%mO}&5j6IeURsV3x&ci*X%4B#6Oy2FMa=M-O{pf{KSEjZ#c3HicK_=wz^&AB8%WPb=5$uupx-=e1v&;7U_Z6Hc8&(TRzIJGw>Z=rOZ_hXP&#5Ig&J(w1E!K{ppX)!Wn@s<8}|A?jRWqYS0IaVOk83_ToRPHL<dkIk<(Bh?MuE=1pjvHHChF;hZeu}A}Ylter#8kg$TcR5dVX*lKo{ExsrpoKtJtA37O*0r@=F5qZAg5`=xOYQ_nsw<Je#(y%8>4U}xU2AT`Urx~vcI05hecMK1f)+jUKz%4<+m2?X4+uAjYy09y$vBNN_T%YzOeDj9wlo5GvO#q+#Ww%e@8O*%T%<2hN<g#G-7I3rs&htC7r+xWiYWMzTc53c#^=^pIkNFJ?$1}={lkR;2AeObR3FabmQpYhQ;va<S!h8N2q!oARQc<sZY_7+{ONbrblqE*gcA>-gM{;8HOk86WZK}IIO|#KLk?chu-cgoM;g=?UD-!RR#}zwh5!&nYlNW6e@5hj@Il5HvF0DHC6iYO<c=;b^?om9V@@()Ahg(-@qiv{olh#%X;z5HpHj_pR-H9RzlH4xf8iiz?ZQ9R}INf1pRijhP!CGbA()zzG1T^f(3C4o8OxiNb8-*{!$~$!iQOt*GH?YYhMOI#d4Cyp2Ql0Qjpg12LA*rXWcT3`l!Q}x|baZp;2vTum5P9C?@R75FZm^Ev5WL>R^y^x@Fjb)5$RLzyOM`>-d$>mrT_XGhPc4cQB$lMWHU-R6jtG8a{gOC3<Sw!0=Vzr7CFKN}5HeVfOtO{lWB+a5w7XrBuar?1JmrQNim-SR{!Zx$2Q3OV-O8t7)Pw_bM5RjFO`FVgzRCO2H`oC{VlncD>mSbrj9ad>jabfp#q<7_YO1ku(b7$z8A2rI$E|ri$kSx?Ffs9{8l{rjdKVUzu7SO8(1V7^Oy#A?3B_dR~;yiHOpMYkIR4?!jjbQ^lpA4`rL)iKrN9?PXN_9zo_=o#Tf;7B|_rnIy27%@_g5)*Nv6OX3I<D2AUFX6Y4VRL26HjH^&u+hdkN26CdI%YsySWR?sNaOQAD#cd&QtJA^D!m7^ClFk7xQ<AY`G%KVFYbdRCGyPwX8^W+>p}JRKJ=7V)jSO=qP8-~$b_CZzwTfz9l+F_-(%sq(_YIwR(`dYb!xm!UJ^LC5m|zqXt9Wx=vGpuKsPJb+#vo`m-)YQb{ccRP1eKxPU^5?9mK+>p@xaeIM(Cw*7B2H<iICSh6Ruw)2+u2ekyNSbV9|tzPE}~5a%@rag8OvC&J(LOk62tu*XtvCsyFClX3(o{Ttwpif~Qs?8eOH9v)zU~pJET%Oxtud{I`t8YqemhpT-M*^<dgyWCO+ax|Vw_^UG5T2MjAq4eCb~c{N1>=_31d-*3D}{;EA6|I(n&NTnG)KuGxR5Z@J5X-4l8%z%DB3-<Shr8Ea;-Yv(p03d%KUBk8Arr<^qv|4f1w!wP;g2_|Y>t4q!5@8wMM@vU38zl@#xHe}QKTY9)7J=){3jIL*eM$6vshTW@O2P)eTu<+g8vyqb0v`%+IN>@P^VAAzF}%7+>o4vi&n(;w+&Jc#I|4|`#jkBeRJPS+{WOb3owqVXKLU@&T8sVuS6HCNuzQotJdfYUWqOz%P+IkL<cmpqAxan5(+WmK{W@}Vx9q2HktCg_Xu*9mm0A0vk?o-yc{Y8iQ@1mq3D&ttV3!FtnfaM~mY3FXvZ-xLCf1;no(p1+$qbZ(>p3zVf*~|`CsOW{fElxIE|Xzb=C^f6<#&Ee%K0i6q{kw*>YGsB`X~?D|FwiYH`?I7i6FPgiZYyFH*jC(?KA{39A6kK2RDklsOtLuK%x;0!;jRmFx(`GK^n;*?3jy_WLGE5_7CVt#%E?iF{fumckCHR20mgKY|)8dGqss3_(dPzxbo&R1o;E4B-fhZd6EnSvFKBC%~~?miq}k$1OC=~jTK$<?eN_YDWdWjP`=-~6U5aa;>Xv2@hc)nC=y%atcUNFNHO0@ver%hpYarqEUQ|?ufxR)x^wT-$65Z4_oKA3eXF}^)#5!#qeXTQyQ=erCW?2AKR_*07SZXc3~ALaDUDz{3LkQGwR3iG`K@A}Wmpj<%KX~O8$F^|L!RYR55|L+ak!E=+xYC(0@xX@Tc%ZQ8zXDx;t&*AK0&dCFgwX%FSC&CZ{VcSIYe~yiUV}lyt%s4Ifv&sYvM{3$;(~htIP^pvL9M(`4f9gK_Wr6+=jjDuQIQ<$InXeXUI{0P)_;&pLg9ZN~`Oeoti0T;&tsjgngCBZYQ)Pl1i_zEz;7e>(h{LTTTWO>xi!Afmv8bVOOnUMg_8h0v`Ft@WOHm|3iCW=`vo-tUPQc#OfybZ&T-;i}wCpfjKu*3o#zXwfq+rrTj~sd{_E0{=dBV<xuz$)*qD7&@H^pgV6$1n*zNKMvL=Ygbe|t7HK~BZwF5#ZSe^`h{@PQEAy#DSDwOy{*Sc$B?5>W#Kxb^Ram<Xc~sKomuE^df8&k-Xt)Q}V~Umy<d!FU&v$@kEL_o?kpKwxn?qh1!2%E}0hRd{<?DbUtn|&56P3S<@d09f!EN}eiHBG5<kFt-R9b~BnecfvGKLqH8Ewc`G6ac8CA)XUZmUlTZo*S|NoerV_2MFvwVVhIqeD{QJpDm~r#8)Yr63yZ=rF~|n8*5q_9^?47>(Mcs-vACmZo!n0s>%7g%14U2NLjv;=KpGL(O=zzx}JKk6nHoAI?PwBTb_fS6Ewl`kcB|KZe!eRwNv1SZIXR;AItl1{w|~DU<x!6@Y=6Ls5p?g9!@czD3}G5@bRMenLaP8Gzd{?5ci7sOINzi+bfi*q%4FUZmq(it)bJ`$3rT%MSRVh6zX1?^><F6;@sFE*y;q+_Reh&U&vu`Sy3Q>J_}kq3KXq*ynLc=^qdNrato1ybDG^R_FMpwq{W@*3%(Vg6gcw6nMP+W=pwk^3a_~OQ&9vc0_bIKnhn`ltjuxzR~?J?@DGyWytu@yMA#;lj`qh@{eJ*G(A#C!0?vUMR*L$@d_S-?Ub}IT`r`FFykN}9|&zk1WdbJGuI^eJlD+359?0ZQ%+@jPvW<`=*M6eeXtUwhge4nrJEz=tB>eirXiVLW-xL>17Phb$Vd8C(zMXGV^947yh`9=!Kn=%N`!O4e<;haJZ=_T6uUFX<d=)aT~1qb)CHCKk8XdNamIC#4Q&i0nBm*mT;vM9s>_@vpZO_-xOaYr0eBn@wpZL$i#{zy>Uby#4`@{Osfh_?*k2y82}t#d=oQs0A6rkZEp0uv^>c}ZN@c1^!P)<>v%y@1(^3W6S&i|q9&}JiDlN{*Wx_NMLRoK?jpDZBkSuoQfiDO9YV<*G`1k~qr9{S5Nvbfc<^a~-zioH;38>hH+|r3i;17-th@;A35Vt=q%kJFPvA^82$bxGmA@2Cb?BOMC=~rjzt)aM@mkYB`X+*q1i@y}ccWRexB3Kjja%$twTN9jg8A<UwKI~i7rug@e!G5#^tdBc2=({!GhnNi;S4NX~twOahFHaEQCLHba$)-!$(Bz#~ym(%Egc9FL!{+N(Y7rAG?@$sJQFU#SFmfRoe1^=%<}Y=NveN5)jEmby^t#LV1hQ`0@im5-+&JXGCaAdPU_xXVE)%^WG&)}#f}X)L?~9>sdJyildv6E6u%a*a8PzUPuQp)=-qzOqd~PBvp0*5GFc=`=<3g=;1unyLLy>}ki2-nb#u}J;jXI`c-9k+i{#WTPD}8l8s)rT=jd=i<B@iD~Ln%kDk2XPqt*u(iD4BT`6<=oi6-Sy@WCwJt85V~J53!J%njym-Ifp(KpX0LuNMs<coh(6T(4ZKrvD`(Em`)!9uYdm>AYW1)Xb9YG0sEfc+Or4;fo3Y}iOcT-upB$45YGWg=24CzS_NcYauFJ_O4k+U_VGtcIosHleV}cXmB-8`CY+I5l+13YGEzM2PTPTk<U6-?gP}3TKA2uqd2X9vy+^Kx2J}PI+2=YSVHjSGzS;`Ax*%--GA$lSsgrim+`$vt$^ksjwqGX=Rb-B!Iii$Z^tL#=VDlsDGB-JznEeJPk5I^xx`DcgT<E?#haO)U-0c#9Ah%+9i+G~<+Y$IYF22$(6({xVdn0k<-P^g1#?z$99<<Qz()6-a^H)YT@0<4VUVg^DC4mc_m9|4UP8e8s<JPfz2anfd3#$~pdVv=9`}9d;YPJYK$w@Zq(C90|(4y-TD0f_um{=YI5)NO`<-?VPD~2^tj&>Rb-H=a=3(MS&q72h)<~*m6uSI>H<@04JFt|i68@A^hRC4%nL9|8Z0nCF}?7qJtI`15%ZZ=QQd`n7=@45v<5auIQA*bc2b+GCoprGKPvb^{-A#f16nd_4+rL`UVaH92HBR77uz-PRH7#%{hvj<QvRRls#Fs#-pUs-IYm85h$6<l)baDz)}b!5Y5o2&+^!}s<^b?V%|sYJ(zFlq$I=@IlzzM=d+&WM))EjJ)t7hbFZISJ5?{uh+}GwmqZCIUpM2)DByM^7acORiHwrF(%_HUCU>VIZ19HO0S5mZF)Pi_&3n2945Uno}(_H4sxCD#co$HpwVe4&Q=*DrqvYdEAFaV;znEfYF9rRJ2@@zbGfNTWeZl*qrXl(l)+Atw)HFRLpMtz6G<uc_8~ejJKB^PfnTN5WvvB",
    b"Tc>#CyM|)cU$Oj#_|a{Mz<^BXQ@kjQAOJU=S7mOR{E?Yr(Me`tpgQSQ>T%PJF>RQ+Xf-LqnXME3?d&z3AEvn974a{WY#~lylv1=-f*&MXrSl!I2OP0s#@dNK!kn!7_*2Ct+SpKGMvOUJa>304+#l}BVq<+vJOIVmVerwRKNvsGL*y6UwHY|i6FcE|7QIs%CF9L(txWi@hQodtu9Bq!pqEV9Cs;D}+Ob#<|2di4Z6_nTIK363Bsi??imTACsU4xt+KCASkEf4fW!Y%S_03KaN3{XFwx1%8b-|Vp53!v1;Ia-J!8K!>V{R)&8mxK2XT!KDu%bs>=k^@+h{+f9pZ<sl?18X6JDlDULK$g}n9|4^8Gg92HuMWJx!(5r0-C)WYPSi;^u)c#4e^Lnrpx#Ed*2ChFQJVpbs5Qjw!ORX!exSeTdaaFl@+1-SzruID+hjn!q;iF%&EjgZt{xBWn8K|c`r%ljUDQC9TjplB-9X5$otSKepcMeG6#hukBjGOjU9}e)wj*~(XANf82FST89u?o{ag+8Bn#cCa;y0$let|T%9aQhg96V5jJsr4fiA2GuCaMYbfFx2F8*Lz(|BJ)<guM-A>b#W5%jF2N60w>Ex|!Cx?#E$n4hJF`k7+Ti)}#4nNhNnMO?QIT2kqbRUE?5Zlcs{bNnu=3nZX2_{CRx=rdBChLqBpR5YP4lH^wF%YGdKCW&_;qj`Y{1PKuYc{n!+SPas$oj!mjf_>B#Cps0^sSEf@e%#|ZZrEhH)9IwvxuA#*HZy`wTV(PNz#<RT@?ZzUsSN3Y67j9mq(_hY-Nv#XE0F$$TDHkGGClR(a+)96(f4`MN;vi8_oh{o>5{WWtJJ)3coM0|C3{Pmb*iM@`(5|f78FMcqrfbl43EoyqVy<wS=7Wa$aA&<;qy@eV%N;0=NFk_89HlgU7HQDI#*`gs)sNp#$9;R3mac7=lXxXnn!rd{PF%^3il_l|Em7HZ0*{1eK&!PqTOSBwF~Yv0}1?dRMP|I^N(evUYXVhJSG4vPal<Nf9)jp{htSp@5a|Y9pM?pu2hf*$c580x<Rdc^dz0}kskEX5Wxpm4qL88mlGQl{XuZprsHF>nyE)pd7!RQ`n01f6E!V8OL79FL0vKr7LXd*mCG=AFJ>TJP>d{uUp&tuzN*fHZCh6Mr3Kr*ePQFMTl)PBPkwDc?2MDnbtz2NRz1WGUu87JLL?o-{b+-kE`r@1h4m)ZhoZ}hf|yO(_0n8hCJ5vPvtv6Yo)3)qF5m@iPsoU3Yw~-w=-@c3^9zg4>7Kv+)<Ieci>pt8!T=X3r!Wk-nce;@!9)n_K!h%>`BWnKOi^RGyIxvP0Q8vF%ezN1kA<ov?xPUz(09LODHqy@;nJ*Hm|sr5E}IGT(A`fWanlptvtYL4{VEVu{yo}SwIdI(yCJr=(HXNBV8qvj%vnq+p1uY7l_)tYv*InE<VKL^DGD06vbO9A1Qi*TE$z~_jAlJZ7j2$TQ5;ko(uKOA6W>O}cSIpJfa98Yct7LPm#}F{s|<0R8@q{kVl=CQWmpFiH9oi25+^B?$M8&{A=uF7E#Uk`49@3c%iN#~RM4!gVQNV5n}8zfEcrPNb&yesORLWon<03SEK42gZCO)K6u>iNXMp`8X@LfF)1eKqHN1VBRifyk9Gaq!+DNfyE<ArSH~<vP4p-&-kUZtL7eJ*Z1^9i@4yR4D-t2V2*G2{&?4nZ9nCNg-Lp*efu2KH(C+JhNp|wTgqLQpEh85D0?&IDe)(?q8F92%&?Q-QILo6;(nQ+G)lp}5e9jPZ!qOBw_Pf1I=?*9&wA|W_5J8UiB2!bgLBfol{17r4&j=PVGf!~~3pE~*knt&xq0{nsfex0bigeM3~1PH`uH-)IPk~|GS-{pV|Re^|?VnjB$EH{VqWh{H5TvrFB!UXNh-~ROw;|a&bIbaT=sb6+FBKr<PVURQz06sscMx3Cm7VVJ3_J$Zm&<jjX5Z1L*XxIVX#F_lL%V4oB`Xmb5K<hhY<UAF?H&D|nHrm(Q39%!tstp{@sHF<&fnO#9(cM#x#U83wRM%txV?oNG34l_Xz7Wg#Qy;qiM?1u5Qpx)KUM}Ar7CR#8DXX{&FI0w6h>4NcxZaNu>QuWEeNv3Qq1s$ieqM-!y2PpkvdxwdG=1IQxaoYpUr4;RZ18XhW$Q5oef!31sZN}<caR?9Nd?I5m;83Ix%Ng4Fw)>vejev2gzq4P5m0c_YeI)&yavgViY%SD`hw*F6<Gh=wm<Emaplx^jSD$5bu$=yRI@Eb@8gd3-`MtKa;^CIgqNhD;@r1gkIFhx4VwScgQ>Pxe!}4-jKZZ!!N`c7=?-kHkec^)GO3=RY>WMA6+iX>G^rrmF>VwCF}D~&ie9&1Bw||nZW#J93pbf0iv=^=_KG=e25G_IWhtt?PAV{VpfXET%&GW=_Z(!%;Fl)5_>k^B4+sn`;VU+E0N)Ag5-i%JwA<0@<sLex5#wQ)7~T|aKA@*Ua*pxl1a&&{5Df6oOBPJ}uq`5`P^Ih`6+Ih1-v*tA3z#zDsK_rTCu97MPNC;qkiR=xhLRi`W-l(plz}QQtt`}_pw*8KNC&f~q#s2%{3fFQI9aE@Ym7f<mI3=T+MVHWr|$@kCOyvf(%n~|m)p`Y_5ur%+vtCdb*T={uJOe{2CK7#0!=~4YTIm8<|kIxe-ATe;#|NA9j^@$=MO(btK@d&O3F!=W;&RHhqb_9h8R5y%ZqEsShM40olM7b&pSay3iY)DT$v?cJ+HoF$!rN#wIyAE8jC744eo5c8caV4yh>Q6g1af1`M-MkulS6AZ2j3gQ7Gy(uY|SWxg*pcVsi5!XPd1%ooX;sgF0C_W*niJ+q&g4c;p};5&W=b3u4tiaH83ZVz+6jF1l`k!ESz7)wtzGfk^yO?>cYE2?ql@C`;M!YEcB4A9L89`7kd7@%*vRq^OB@(}9X!&vp&5g313L1I7skd9a+6_;lm&p3;|SS;qSo_8ui~=(^7hH30AWDv7}P`+Ti&NP-D`<N#=B`_%YzEGFopfEa2pLN7~jKN&;VR@vVLxH%3mn46=7siP$)i_fR{dePQSA4h*y(U~VOv_1Q4$YPQ&Gid&q;~0(=%x4q<c;At0J1^$3%-GR&`GGs#5<ImjeHF@AavU6lS9-yPr{cH_$Xwop%eV4GLH&2q<1C)6KgG1E;n(zdc1k_yH74k*()k4?tvqGSyDt-<64AglWKC0oUxEkK(QY$8!8e)Evx_2p#49&AJT=V0r^LRvAUF}Xs)MZv5G6*X(Gfbkgr=1o@A<($q$^K!ctH#_bv&}rwyB(BNemgHOs`;rMj`l_05tDq4MSN~z+R3^GpGUX5jKkHI%NsghD&JfM&~(703V_}XF)=XY5|DP@Z@`)C~j{vU*aDkEeh)I3ZS~gaxX=3>c?W$+N9%7@ft;35IaA;0Z`PnwA((Q2)-F^)p@`xkN>FNA?BL`r3n$rIhp;i?cJgutD_))McMAk=Qq6{{vIw+**$;TNcnZ{$KrE=P0{0v5+UDXsM3L+>AT*bMoyu_j}$9jREET`T0Ud2tecmc>8Pw@$NO+>6eH#3`2_*RCJBY(k_?Aso8d)osZMnTz22lKX1E}Bz-RKgh+yi~=}GwiURg++mTVfm#C|C)Q^W5=SfSdSQkE&8ta0)P_E9yrT|?OiHYSXT`7*F>>V+#Vl8Hcq;;T*4T&1z+9={LTZ!ph{8=?X|pkr3Wt^GPZLZ@$mQQFq6)TdCuCl&nhE~b(EJ4a&wcG#@@8|ziClyw`VfRfl8INzzU5Q)?0*eK@2dzKFvU-hUY{a{MF-D>jqxjfU$6+KhQos%Wl9PC@q8=V`_#TB8CGfe(~NfJYBD{DILb-Zgl>kp=D40Tr5t%qReEKk4r+UOAMi0OX;>gOGQaX_9RBg)%7^|^}Hu<>b==QR0F4vy^Bds3=_6$=FI6ekfKG|&kqHg77eKziPd!vEWiPrh_agXl6JLiBY_<L=$%u4UE(Qv5ROp3{ywHFIfHp`z~CY9h=)qoarwR|=0w(!tshv9Mk?LK9s?*;`NAOY&P=!-N0qnq>GgHSjR~p=gZ43nrMAv?O907*WUonT?vwwT>pfN}Wyk+L|qdm&0kZphHbx<l@m+^5xv-eaFC5%A|T3vF+-nJlNomI1@ih02YlTl2y*4eO%aF@3r`t>q(EZ?{e%<O5KPe<ihFLV`^CbNlg))KcTKJ6STw_zskyZBytmQ<P^QfAJxVia)`1iHeVzcgEI^uKSr6k9q){Y*T>b+TG>*~g%^x!pDEUP4Mz^RD+W@#rwu{nzo47Vl({io&s`%6YSckQds%KRqeZuik4Qw08f17$Jqt)k)a}moX8473(!LkW7?gVBL?|#R72J_h%}2Cy)A%oYa+qwJNzj~r<5``8!yRP?_(v+rTYN@CRecOk+qp_I%pT8Ra=-nL)@?!Vz+VB>j*0(H0lm~|1Y}QzI-fx!5I|Ec>dumw8b5T9Z$LiGou)xeoM|cGeuPyvIpAUzSaHrqB`ZJ_Ow_#`><FeQE3R9QEN!!VsC=ZGy#s+?w$Oc8a<tYId{J2fLS|iX!dVz;RMcte{2;9;Db+vUdEpjdCBE<19#}>sR#C;U)b@7z(a?`jfQ@Dfa>))tBqQ%LMOb5svFq;${U@fpN?_#qrB3O$CmwxnlD?WSvRB`>2JyN39VBbvuq3RA8}|w%Ld#0e6tj?DFi>-5!Ac^ww)6&qN1tZ&LWwzso-GPp3uIiPY9m1u=qE_xcCRquib{QsW(zFX9PMj04jjtYGMWOh3cU^+jbFt|rHVSKMTy>xobg;kj17e}P{vyGD2Z*(-B~8u2_fOcdo<fj-Cvx6K|yA#FbCpvn1PYbc8=NJbMu?Z=0V(VVC&qPu5%dQXBWK6do}iKkBRGm2H;L^%%GVU&jckK31h^MsQ(D(zA9)*Bz;I0iXO_mK|lIEwkLJ$Bh8wjL0u{;+(wI%z2v`|O_dJ`2K0HzMFe=?L$5K(7`20(OWv3@gu3G*60quI=EX0|N6BWzB}{^6OMH?%25Tnw+S<i~OF}W(0TSd8(`xqn*tfIoAWRAH@Pn!Vmi7-06$d*T|042Fa#GPYvK;ty9x3=P9aQ;?WhQm>^;D7NIfGPFi?4S&E&N^~!2~%s3-Kcjo1W8t_XYO@w5JSf+%y`w3>6+A6+9o~-P!44=`glGwojq1))CHJuhd=b|1Ogw`^mS1<3Z6*g#~H2e9(}~S!zkxNL0yl65K~9S21ig%|>5tD|pTp4l|+3v5Tf$Ze+h>3bpJ>^pp8|sV%HfewY5b*5<F~s{Wu;`MrVp1wN*Kjz&$SHS(P|$$0?<K_au_hXCbjyb+AlWsDhKFOl`%tT2|J7rI^B?#WrmzYvnMx(KN9+xKx4LYI#fom`18ow^(_Q}Jhv*C&ye;@<L<K$#<kL#&NR_dY_m1E<&8eMnReq1Ml0B<d|*R7o8xl>lFPLh3r|Mih^>|Arc6qgtMTah3>2bH(f{G-+eqDTluhaTvnksG!3pKrTB^a3Y74K7`@{|D{D{0kN>}Avv;6O?dJ`Hn>y1eeG$QxC-RJWnsfU9;DA0?4C3<@wB?!m2ACECW}JQL5p~jyvkG7Q5+9x<x-9-9;Z<F{mJ#6eawS-Ru_j^2CcsIw&MH?YNI_krZBBg(3Kr0vS}{Zx^@BnYA6Lv1mZ2^d^t~?USVs_<3raiQ|YR;09h#%yN@B7)WD955O~$K$&bhA{^2HgN4J>{%RUwFyZ_P-x!WK*>xRpp##KD;ysA&DL*&ef7BaLQp(?#m)q<!5^E&WG`}hHAio+o`|NUSkw(3CI{pC4f+3dej1)cg{SW$Jf*>F0c>6YthwthGg(Ww+Uy}_^~dmj9wS@!l#1ObB8?!{54GjLW+uwE`~Z(3s-snhNra=;ypwH^#oT_Gf){##T+`4E0*e)ymv6=I3|W{BbP;k}t?^ee&i{`{-|gStIH^glw!s*Zy>{mdv~RjYe{d0^2j)Qri*dFvD!??c2j8UQq{zyf@%W>z<UHQkR1_(L7<v&N~yE9B4AFQ<CC_(C_r<}BP_+Yx2hUDiX!_0x;-N9eJi6@Z=3epg<V!2ZR9>7lu4-eW_+DZjjRaz;^8%m9zu=~X{1>f=P#TRi~P^>CpqKp`qp%`k6TmVtsy0JJynPv_ccbKc_o)y6cFJ0VHF$gmmNo4F(69KO>tG3DEurGpNBW<MYT?R|u{<=-piuiVX$=ze{_QlE?Tw3vF`Nv|YXkK%QF(Try`pWkiX^7dN_)dL-9DR&T|1Tzk*9e)aDLpiBZO{OKg0jnZz#16`uHu3?G<mn&>QI$#M00<x9TanocNBX3w3%d{jpe<Qe+jl+w7De4o!xn7Ij$rI0Y!rZZCn*`W(2mB{7#k4so@PBN!1aiJmrl!V&uPtV@S2_$fHD6CuUj_MM~OB~^qfdlHQBQWMqDZNQ!REZMc5Oy_bqr5&G0G2m_m!-hiFQzO{vt9^4Loc78>v3fJCg!9`GuT8kG;+IGaVSW_?KtNEYS4!E1c<v59ho3%^gohWR=ElXq8dA3?G}jBX>R|Ah<33grjQBNpN>$_Pkg#S&^ngD$~IMCsQlwiNqIj$MxK<qeStQ>6ig?_@&j-Jz^(#MLEO6X8Ze!U_WnW0o8qi|#_WX~3oSH<RcjMtok$F0d^{(R8SA9UedA&Dwie%u#8KyQCmkve{qI8Fk+m{kwa_EUo;W-5S~38;$)Y&V+reQPQ31E!&A{HI=!YXoa38dyBE@Hti_Urc?v}r?`ik%tMJH0pwrK;a*a=*s65vOxHXNI|dWVh4c~7<k6HygM*yZ^#li9fGm?=>9F7HP|aysyUWGHs->lWn4Z@xPH#gV)15OGPeQ#4qrqj0v|rVtKilg^MkcP=uNct_jyPE&4kskOaOm}Q$nouJAl3IN3BKD%ubFIzvJj`|O2oQRrIYwswR^_NhQc3f3Zw5l*XD@GikrKiJ^)(puDs(NP9MvF>PKkLF{6sW&45P#=^JU6L8PzE#U>^vN|9XiC4_d@+cG&t3sxeHJprEm9>M79g)C|)1xz=1s`!6!W)3Wk0Q|JvF2<iFFR)-aDVbna5cusblD#hVsD3tQ3Dwl0sr<sL!66ZvJPfv3_e;y=cp4FR19BT*kq?fhMiuz$4vnR<2^v%5YIwbh1r+<xK%{ar)W^DwB4}bXF`g>D=H6JHj5xa2oCWq$J(fm+8B`=D5Rg&bWjKrAh^W7t>@i<A=#&3_)6bY2m8m3(ntGK;b{t*p*BHrBvS5BeddewX3`fU1-dLV$uKxk*HLZrm1wb~guU?DA^VXC3AgacWsBao1LT;8o$m$){xm}{I$U-z(WE;9y*>EiuYhB!Gfl_#H%irJ?K1tqI+(S}?NgYWRsi4Kbwx3V$gP@a#?Gt&x-_pepKslx02Hz!1wEyH2XQpQ@sw9tnqjHL47Teeb*V{Eq1aG7GBo!qf<<_3<8ZM~hpG>~>O@d$ywRr!`*E|7ZtzJkW?Up*g>+Kab7RMY$FSh0Swhk%_Dv~!uSc+u0Y9!=A&&dN7oVOC?E^xZ|MgUi5T=nohTC%P^JeLmM2TirpT(>wpA!fCxD8)x7xgE0_k<MS+L8r51^R9Bs(}ab;??Us6ym_Ld$mm2bd#d*1o|_vDf%413)F1PKqFxyE6t?9wO>Y@pMvSAs=?9$0R;8^<<))V}VzOSKxY~4qqm9zG3K@pY1RRs7#xk)T+2}VF0u_o(x|=qeYb$ndORpHo?x#`5l3p34?Ize9m8{pIWSyt%SjrWf@=3%zR{~|XP{|w)Mo20PYB2BZVfVGPj86CU`qpObUQaD3ggcp>mCqluA*18K#U9y*2Tmf2uM-I3YM{%v?i)GcvB6>#C8WJItJ(uifhEXXpRGu|y0Se2uxp2^{DH50LjpO1W>JJyn<=PLX4lcSr^nkmle4mu2-SVdsFoAm54v?jqKb07y_DJJg|(%3zNbEDgF%cVF7m_1)*-zq-WNimLFt5W#PlQ+qM?#G+*N{sIT{?U@Sghxb<tAIUEq1Skq;}i2J@{t#swIxyyZcph;GlQV#7rAi?xBGaUNV`@Pq#4%6{}(!8omi`iX{RwM*zxVyV6)d8=QpBzRgqIQ!~2Z6`E{0%-C>kD~moJp6dAvIXr+9l}E30m-dQ*i~85@jYkbI`jJ0eq3Es>!U4w=68LVm^=cDoBGwB{8vgHv8(8<O_p-QaZCyYEQoD0e%({k?GYe#x<Ys0jUULvVBY&yDjlmr>*dV~M|wrPV=9}}rp@o@3o;@eEs&g>Hvqc}PAK~ag!m#%wFeGFCW`v`kB;MLHq(~eshp8-)V3TsPgTSM=B%wP7<JT!c#m^tR<jo*=tqxY!zHBhhG=+@{TKj0NMGL-Y%U~ORql%QOMPH$XZ&2V#ea3^YHXQi=L6Oz1}w>=zAZpj=AUu<RG^Csi%UVP*t|bm274dYaaZxFuU&x=6A)Ec04-Pq{Z;Df?c{M6><ub2Ck*5PLkJE!jFHbTUly@?TV-9<AE~7LEH|Yv$$Xg^Jn3BqyNLc%u6cdei<H)(aEGbW>n>L=kSc{nketvUUgf)^b7(!<BIN&!BmhfO%S!qddyd?{lKYISE`}N?2Z%#x(<cg4;H~nvqkGQ06s+k3;g(-?Vl9549A@0neZhF0VCm?~h3s)YW#}sXD_5zuDCAxmc<crwxX-vl;z5yiY3|MH15qy|c!1xlVbg=`Er5VgrteI=K5`2T2l4=K1~NZ^gl>A&&8Redz+jA!4+Lq+CTH;i$lnm{T|PxS9)$S-g&ai?Zg6!&B}l{ICO}1U2OA_=Mcfi9?xHHc-wMiQoJQ;uLj<OZuO@Iz^WoB@T<uvk@@m&c=O?IOW%21{sG$Zfj^muK*pEb=;hdl-D&HF1jc7&42Sf&<yl&t`S!|S#8F*my{GTtM(M9Ac(1<U0^#l7!&bM-YtKKy#?u4LgI;Vti&?;>MMab9>G^9M~OAoB`=CCXCf~CgNH><y9@gtE9NWBGd8>CvOBq%{mFsrtUEqH|V{st9V$W+r#Yz);!Vo${ipB3?;d{@Wc9~Vw+&F$EI*hGf2Jlp9>T69#Ai1i8@l}O}9ycr_XL%gjEaZUXG$6@8QPysA^XC6%0S%=Yyt2V48lc48Hqg&A54Q?6!tND43iM<wYU$daI*q|!7CDf1G=9hcxtLbLb`VdQMog}6JWN0si=P)JE-x63y6Gl26dOi>kCG+L^@m|(*31}w~w3w1^YO7+DA%VM$m)P>59WL(}o)(+N8JZ==4NpG7+BW@jI)nhQpf?Ibyefp!bYfb$w34L}eV3VR3+7#P@K!=LY6i*zdkG!Ax)}P7=&h8;P}%KBe79>=k-VrWVi8{rPER{;G{_O)R6X%ooxCK>jUBQ>^r7nQKt|3VrvN_IYxJjdt_uH$%2&)F;i`KJmLpBUz~*$Mxy0>T%X2)_;t5+JoQP22&AHkO=ZdZGCXHvnh{)4pBZF4AxD}NMPSOsH#r!;8Q}_JqpyJQs4}e!yBwrt_*+_#!rK18xL1E$r>W@#Lge#dOw{a~1PLpIl*xrrTJu=bxr{l~>oX0fBbg6$PmF!j`TEApEM}y^0=_Np3(^z)H#efJXGm^T~uwbj^vpT7JUP;<M-_e%>0*Ku>|2I?Pm);N*fr>h@N4c0Pz~XvXiMxj%^4WCC-7ODQ$^SlKKsOvi3EM^+r4p97ic%tJCWNENZp-C$$#e_s`Bt++6MiMoxD&4$5FEI-Q;6_+LhGgA2lBZar6DLb<;W&cFT1+FBPtX7!&U3owSRPjc!M3xjp#cS(4w~E{9SFETv(>-<}MzxO(&Z#U*v!GqY_^*s>pB_xiEE6mpx$+9-KN|A-O42CbS1Hv<3zSn=j9c5TtwFd9EN#%frf=*{Ihfi_pE5E<1F=L-y0xuQ7GR^^X-OeMHV;x9uA~eWY0UchFX3YF<eeL6RV;my2|CQgwelVGN2+5#PJ40tt||C!&1TChNh<eRB@08)A%$?{8F;ejacW78MKd6oGBF_QcZ3sa1-)3^Gx5dzJ|-P-k=UOmY#Y1>%jBW#EIUq#se*-4m&u^ck2}(FBkje}UQ0y@yKWlvU#UEFTkI`Xi~)fsOxIj)x#p7E2d7TUTl7o!|*eJQ4+yrh@8dm_6-UbbH-_#k-b_obv%<ZaKz&uL)56xsZVs_|cMJyaq{lkamalR{~f@Za`YW^D(C}O^XvhMGmVdr<Y#h@ESIPPere?0psHn^Cg?VSaX$NM)J=!bKp$x-UW(=sc3;%S^sR{2D5(Sc%zKg4PcG_)Hz~w^hoSZ=e9$m(!mlkgJ7(Yj?V7<GylkfiRIax(usH?4LG9TRoqc<?gbD?$Fsy&fzgbPr-^MsXgCW@U#px$7d!kW9?D#j<CUHBl5x%>H^oZl@_SBSoQL7#cf%nt<QJM7A*kt_*mB>IQcl-1wZXy^8*V!m!OiVM2vl|Qg}_%42xEI}`vqQ4n0{*`tVn(bX)WvI;fq^oztuD~W~d<;3%c<~wGRece(ZdV!eGO+SsPyMOG^2K=Ru7q4%%xuj=fPc)6MMuqSLpeSASLPkBL|ml>P3<6coYmPXBVi;o*<W5c%<53~0bZVyld**ePqVxXXamk?V0kj!Tv$;hAYex2eiV;;D4se}`HSAL0OR5kK@$uS+5y5wLUNx`G`HPZ<G@Q)dwKdJ?-J-8s{;{%=SRL>mW*FM`ir3bJBN70L_hpJ|+F)u&Ua9T!VGdG<Ye(XkHW;DtDfv6SriVmC0i1>QV^mN(QO9^rpkTUn)_s9P}ts{zJk9&NkGkF<qv^4#+Vs7ktp?@x?(mD#lNjDS#t7Ys>IwF4w-tm|}|Lt95<m5{GRPjGy<Q^QizjdzB{HrZswx}PdXm~+=cD)8N-tdQ;Y#5F07hDyqz3O23Pa}b^cx7f2S^ctvHmOo+vfApXCZ>+r-aGPUlVGqqK{2aW~d_6KzjK|_Qd>ponrMJq(tB$sdxJ6|sbxxk!IYFHhlU3(RcL>T5z?kJ85BDdYQyPEt?Au~+z(YmIR+>7A1^_q*%5ZEbjg<kF6Q~gE3dJASur7jd(Rds9d-8ZUF$HMqWCSN*IbO|J>B($LQ5EE)GbFWr$Yui{Uxu$_gBdnYE83G}4vi3BB5%0g|L5(izR~DguWOg{^qKaOUYa0?X9$aUT>Y-JK~k`z8(y<fzMGA1$dWe34tNhMXcPX<Y&^R(OePFHjU-lwctA^7-xoO#?2CNmzMiyh^7F-y@HN-jD`K~GPN5cjG`bY?-7oz4D5s0#5N9jq%}wjUhWIR|XLj>nKy&&XPO8?ZX<X#j<ek?RF(VU))|QH?##bkF-K`J<xLl#(8oUbnebjzJboA%b4%jd2*Mv$LhJn#^o|}CLB&ht2zdj*YnO@YD7L#rM*g?<ASzIIN>7}QjsZX*#2Z`I433N>-gi%jo3cSnkM>^OWHA=_4khiR*(T@d8*%^=~P$NduPThg}rinoAv~6G%)#WOJpmce$bUlXWR1P-O?S4u?%!OWj7|Iz(>KFjlR)h=kC6<QP$akU*3rdL*Jlqe~<<!oUTchJGGs{fjoZo-`q(KD;^xTBTMM=X%Fvl!Vx~B;qu}DGFnK;~uI&W|Eg6sAup_T4)URR)nsmcW7MJ<D5hwTJUmf=0Mp|OvX8??&$$g|SDY%^d(yEQCcoU<bx)z1d7%2Xq)r7L5~(0!mT_qFf?yf7wlxS!h`>-GY};PwA{F=&qlfR~Y}mS6D<xm;fK#RBQTwP)dr8l9^g_}+C(xdaUfi!{05-(`<-&)0>XdOx;nb2|A8&AbwLwXv&Ou!5o~bbSeM7%cqmdL4meG}?YKZI{F!xqFyY|N3b|vjBA+VGu3sPzY?=M^H-^N~2zF><~MjFU?l2ll0Jx-qf&mR#cmA%Q*uM_cK`YwKNgSq}i&jRpQ9m-IJgs35~R6J#75l&g94A<0INSOtu3ubF*&Kak*{CfEC9s3~u^P8$xqNY9L_Nly>M*RBQXkf_&%`!bWHz!}C&$a-JL}p_doTG>!L(?VQ^kqB!wL?6kRC*I`Au`CUQ|z3<ECPL=nzMjQ`@y;f<d)C(7Q7~J!jj?rrOjCohtY3Aqs>l|}8@;`C7L3^k1XaREh#j(H!5a9P!b%F6r2oR6MCXho*5yFr-IYsxlnpM5A@0t!R)jvvnq6GzGRan&ugv?i%hgCG<@|=KXUaK5h?~wNe{a_v`vM`TQ=f^tf!;p~V>)E9cWFI9L|8C~8r>uJpc?U2DmQLE3xz9&qyIo0WO9`8#Adh2<?0c$AO0=LTY<nRB{3xy4GP1NcmZ}KM5?#^EG9>J+hk*nX?ywna6(_tV-=30JjVPZLFG$G<TSNtgYPHh`mz<#e%@>k9TvT6BgM+Ijn>^y?p^mQ++}=QA#-4;<)Yx7gp%%YR*YQj=512u6MCof2oKU9?zG{A&5CApY8Uc?9M^l|_iRm+3r1*&h5LCrR`k^X3Xtv(~C~fQ2JithcQ-K?<J=8z<0^*9#-n-I{#g-}mKR<7V$pPD9LVae-=;fL(CiAj>VU8s*3rRa)mQ=SIU5(*j8mHDB1zTigP?s?QN?LTcei?{`(KvXhnJ))tpQSpja(cub5M+tS;qfQ0{``IK($@E>p1R0(*Gd#!*37_T;?U8M5$+Ypv+<Ei>vzl5+NJ",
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


UNITS.setdefault("dh", "J/kg (sensible enthalpy increment relative to T0=25 C)")
UNITS.setdefault("ds", "J/(kg*K) (sensible entropy increment relative to T0=25 C)")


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
    if all(math.isfinite(x) and x > 0 for x in (rho, cp, k)) and math.isfinite(mu):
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
    freezing, boiling = _phase_limits(vol, model)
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
        values = {name: _evaluate_basic(name, w_f, t_f, model) for name in CORE_NAMES}
        derived = _derive_numeric(values)
        return float(derived[_DERIVED_BASE.index(prop)])
    return _evaluate_basic(prop, w_f, t_f, model)


def _evaluate_all_base(w: float, T_C: float, model: dict | None = None) -> dict[str, float]:
    """一次返回 rho/mu/cp/k/h/s 与派生量；无效工况对应项为 NaN。"""
    model = model or _load_embedded()
    w_f = float(w)
    t_f = float(T_C)
    values = {name: _evaluate_basic(name, w_f, t_f, model) for name in PROPERTY_NAMES}
    nu, alpha, pr = _derive_numeric(values)
    values["nu"] = nu
    values["alpha"] = alpha
    values["pr"] = pr
    return values


def _evaluate_checked_base(prop: str, w: float, T_C: float, model: dict | None = None) -> float:
    """相态与覆盖有效时返回物性；否则抛出 ValueError。"""
    model = model or _load_embedded()
    _require_property(prop)
    w_f, t_f = float(w), float(T_C)
    if not math.isfinite(w_f) or not (0.0 <= w_f <= 1.0):
        raise ValueError(f"mass fraction out of [0,1]: {w!r}")
    if not math.isfinite(t_f):
        raise ValueError(f"temperature must be finite: {T_C!r}")
    vol = _vol_from_mass(w_f, model)
    freezing, boiling = _phase_limits(vol, model)
    if not (math.isfinite(freezing) and math.isfinite(boiling) and freezing - 1e-9 <= t_f <= boiling + 1e-9):
        raise ValueError(f"phase_invalid at {T_C} C, vol={vol:.3f}% (freezing={freezing}, boiling={boiling})")
    value = _evaluate_internal(prop, w_f, t_f, model)
    if not math.isfinite(value):
        raise ValueError(f"{prop} has no data at {T_C} C, vol={vol:.3f}%")
    return value


def _trapezoid_cp_sr1(model: dict, w: float, t_c: float) -> tuple[float, float]:
    """相对 T0=25 °C 的显热/显熵增量；覆盖外或跨相界返回 (NaN, NaN)。"""
    if not (math.isfinite(w) and math.isfinite(t_c)):
        return float("nan"), float("nan")
    if not (0.0 <= w <= 1.0 and -50.0 <= t_c <= 125.0):
        return float("nan"), float("nan")
    if t_c == 25.0:
        return 0.0, 0.0
    a, b = (25.0, t_c) if t_c > 25.0 else (t_c, 25.0)
    inner = [float(k) for k in range(math.floor(a) + 1, math.floor(b) + 1) if a < k < b]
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
        ds += 0.5 * (cp_nodes[i - 1] / (t_prev + 273.15) + cp_nodes[i] / (t_cur + 273.15)) * dt
    if t_c > 25.0:
        return dh, ds
    return -dh, -ds


def _sr1_phase_status(model: dict, w: float, t_c: float) -> str:
    w_f, t_f = float(w), float(t_c)
    if not (math.isfinite(w_f) and math.isfinite(t_f)) or not (0.0 <= w_f <= 1.0) or not (-50.0 <= t_f <= 125.0):
        return "outside_domain"
    vol = _vol_from_mass(w_f, model)
    if not (math.isfinite(vol) and 0.0 <= vol <= 100.0):
        return "outside_domain"
    freezing, boiling = _phase_limits(vol, model)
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


def _nan_array(values):
    return _np.array([_np.nan if v is None else float(v) for v in values], dtype=float)


def _interp_nan_np(x, xs, ys):
    xs_arr = _np.asarray(xs, dtype=float)
    ys_arr = _nan_array(ys)
    x_arr = _np.asarray(x, dtype=float)
    out = _np.full(x_arr.shape, _np.nan, dtype=float)
    inside = _np.isfinite(x_arr) & (x_arr >= xs_arr[0] - _VOL_EPS) & (x_arr <= xs_arr[-1] + _VOL_EPS)
    if bool(inside.any()):
        xc = _np.clip(x_arr[inside], xs_arr[0], xs_arr[-1])
        out[inside] = _np.interp(xc, xs_arr, ys_arr)
    return out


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
    mask = _np.isfinite(vol) & (vol >= xs[0] - _VOL_EPS) & (vol <= xs[-1] + _VOL_EPS)
    if bool(mask.any()):
        vc = _np.clip(vol[mask], xs[0], xs[-1])
        i1 = _np.clip(_np.searchsorted(xs, vc, side="left"), 1, n - 1)
        i0 = i1 - 1
        snap0 = _np.abs(vc - xs[i0]) <= _VOL_SNAP
        snap1 = _np.abs(vc - xs[i1]) <= _VOL_SNAP
        snapped = snap0 | snap1
        node = _np.where(snap0, i0, i1)
        out_lo[mask] = _np.where(snapped, lo[node], _np.maximum(lo[i0], lo[i1]))
        out_hi[mask] = _np.where(snapped, hi[node], _np.minimum(hi[i0], hi[i1]))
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
            coefs[prop] = _np.asarray(spec["coefficients"], dtype=float).reshape(dw + 1, dt + 1)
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
        _cheb_basis_np(x, cache["max_w"]),
        _cheb_basis_np(y, cache["max_t"]),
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
    tx = _cheb_basis_np(2.0 * w - 1.0, dw)
    ty = _cheb_basis_np(2.0 * (t + 50.0) / 175.0 - 1.0, dt)
    return _sr1_prop_np(cache, prop, tx, ty)


def _eval_all_props_np(model, props, w, t):
    cache = _sr1_np_cache(model)
    tx, ty = _sr1_basis_np(cache, w, t)
    return {prop: _sr1_prop_np(cache, prop, tx, ty) for prop in props}


def _sr1_base_mask_np(model, w, t):
    w = _np.asarray(w, dtype=float)
    t = _np.asarray(t, dtype=float)
    basic = _np.isfinite(w) & _np.isfinite(t) & (w >= 0.0) & (w <= 1.0) & (t >= -50.0) & (t <= 125.0)
    vol = _vol_from_mass_np(w, model)
    basic &= _np.isfinite(vol) & (vol >= 0.0) & (vol <= 100.0)
    surface = model["phase_surface"]
    freezing = _interp_nan_np(vol, surface["vol_pct"], surface["freezing_c"])
    boiling = _interp_nan_np(vol, surface["vol_pct"], surface["boiling_c"])
    basic &= _np.isfinite(freezing) & _np.isfinite(boiling) & (t >= freezing - 1e-9) & (t <= boiling + 1e-9)
    return basic, vol, t


def _sr1_coverage_mask_np(model, prop, base, vol, t):
    lo, hi = _coverage_limits_np(prop, vol, model)
    return base & _np.isfinite(lo) & _np.isfinite(hi) & (t >= lo - 1e-9) & (t <= hi + 1e-9)


def _valid_mask_np(model, prop, w, t):
    base, vol, t_arr = _sr1_base_mask_np(model, w, t)
    return _sr1_coverage_mask_np(model, prop, base, vol, t_arr)


def _valid_masks_np(model, props, w, t):
    base, vol, t_arr = _sr1_base_mask_np(model, w, t)
    return {prop: _sr1_coverage_mask_np(model, prop, base, vol, t_arr) for prop in props}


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
