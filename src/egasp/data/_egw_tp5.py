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

_EMBED_DATASET = "egw.tp5"
_EMBED_VERSION = "0.1.16"
_KEY_PREFIX = "egw.tp5|0.1.16|embed-v1"
_DIGEST = "94f7a296e1e21e3b6e241359ddd5e162049d6a23b233b3d3da60c5623ec378c8"
_PARTS = (
    b"5zoy(Tv*yLYujYx|BLC12=)$!Ww#8N&(~0hpUv7B+efoen;CN2b%K_S;wTB_d@uvE2*o!75rq028@S-i8sz&8IH`3>J2+B~E3Ckqjvcgb$}t%}SG2|bBU2mGdm2jut<T?VKAlN_J>EUg>lK(FyjYCk7;@M|48?Qo$s@diamEIyF0ru*p<9jX6&C?ebBe8ldqpM9E6k*U94>8n0Sk~TGo-c%rz>a?p})OnNKbePrYk9g-m!$fS8nW25C^{>>m1$u%`Wh*i3;^3<bWh?$W;u0bj2uXzD2)9HyB+O>r8J{Lq}+kZ(+kT$({dJqv@b-^vXc@X<v8;a2h%>0);?9j4d)92LY;bMA;C^A)pM5bQdGRsD@6C!G+r8gACu$iBcLbqJ^Ux>8I^;J@%3INnc>{q9$x0I>_}Ri^-{!y6{?%)&&cawX>w#wyRrSa%gH_2~GE(SKJce1}wbWm*H=|z4FI{^w>22cu-~|t)6sYK*JF=yayM@&bQ}!UZyP<!;4wL<vn&TuV}f0(*Vh(#Z`@s4*A+{La%e9J&sDy-(VB#pxn3ho05tWM!yoJ$D~Pwf_Q1du6K<@zCZ%MRXr?&I}0HKvcJs2w~d4Vp^v1wf^IAy`OHo6J{qI-xG=mTZsdsbKeoPTz|t<kJB3?ydK@`eOA@THwONO-Qx;70eXe#K1IJCO3uIad3~5@DcHJ|I))!Z~p3Yy(<}s;110zkhjy`Q_KKf*h9V1+UVtPl6><oylxo8on!S@e5Rqdj1F(ZW93`WC0(HnE_VkLA~73D*JY%oUoST|qnV6$}#TPZlcj-^)u=6qX~vg7q>z90?COo929<qX_oY1nTWbF*D9oLL~6;54j+uN#K*Ln9pLs{|wEQX6w4I&h{rgL{p>^g=EU(75isbVu?4MlNRw%URk*8`e`Ri=88ScX}rc^QfhSwPAd{vd?WGM=~<dp=xDkPUG#Vp}qT-f-UJ1wcgEMdnC-55R(c4nns>kv0MZ|T%aR_iY{)|_Fx#SAnp80O-KXAWykq7eZn}+nk$ml`H?W1VJ&!%-B&=j!>EA7;~#EDmxUoL1v<aNW@sFxEU~tjrEG@v@^}Oxf}i4}eqJw)V+?ydbvc=C#_mixTvSgehk;hUN}VZRJx_Y4p~JwLkTG>VFeBR{_<BD>U=WbsN4|HDP&TXJi`XKdqh>|Te_6AMwz~bBmba6HFpr*QYp#VvQE<;ENH!4{#)M|zzFK;Zu?rVND+3h&Onj^)yG&%lZG3h&@<TU09}p5T`l_HoUef@I1Zo$iJ@9zV@foFVEeh;L%sI?(N<y-@0|{lcVOPT5k)e`B0$xbKU=p62Ram&HZRC@+)T)t!D!w#6O9;q+5h~Rqd^`%_{6yyqoIwcEE9GcLmq|Aix|E)k%s7E5k=Jh>BmexmQqlGQjM=^Dd4DM56uJ9jx)Kvpr+y_w#i*G5RN7}521unz=8YyTQgs=c;yBFD(git7`XY^!5yoP0WStd3RK+wz5CVSUZmwh2Ni_)?nNSEFrYUC~i!a0FhNLqHwr{iwJM+fd;3TrN%~B+2=&RF;AJ@O2rCk303?#+T+03e)M5{c_?pODZ{DJORT->QbFKRQxc>lxIV~ff$67*1df$&5d2fnzGThsGr1uL4dg65s{EFZC{V#jy;F~A$=_tw>m{F!b`AIGNRGRWgQ=w}vi9kRs)15pDw+XCTtyF*OE^^R1c@Y7qnelZffEk_VyCOARvi$cWb)UkJLmX5qwTTy=}TPvF39L1Pd?Dxt^NgdHfJUE1pRl>l^%inr=U?$C=9z-nR;gvTAXlDED6H{Kn*FZ<~eHfSxe<%6hOXXt7TiyTHZ2#K71uCgwe&9~b%0eRORhvJp#&zamhgp{GZ9h5zuh3w3u`7QqoS`_xLkYKFx6Er;;tZIl*EL29o0vKaR9`#5lH5RgmAPk?6~*7_l1lRgf!E{sr`{61;oPi^*90K_r0%(4Q)Ox&VR0+`sG3igu^5Y8&hHfnh}$(E`-35&`23UuFa+5-)%ObK3QFVbv;K)C*ql(~N3nb#Kq=QQaE6)Z>2EA%#r8SiMs+lhd7<$Mr|mcoW*CHnFSkJb0r8>~Q%OW8a5d_srFdTqhrBUEU6+Z-TW0zkiTn;5UeFgq@O^AAlSzWZxYH@@u|l;1{8=uM78!FP+L)I=oLua5p@>)}R?IInt5!~L_RKv-VJsoc72h)^t7}_deIxVFn^{REk)@}ks2@{(^{hw_spSBP-fLHuoKPP}c8xF@#CK$c%lHoQyT=5UrRCTr&apf+5XEYh0JBzyQ%eLz(-2j)1J2;gA|%tnw_zC+sZW}1{bHFtbU)k_-U+5+iH~!q7rYb=AGNiw5kV9oA1-&Dz2X?~G411zr`UaJ5y<Atj*W62f&!Pb$+IAa(gc$ki@DQNl-0^heuV^CdDcdcRo+~DsAEV{K+pb8k10gP4Z7cvpQi*)#(!lwJnVS34uNf%IwxTOQwwdjQS&_m<i^kFh9$s)(IC4KN6*UzmDQj&>~73dIkgg;+zwnLkop_wUn)I=yOI>+%W!DQlE(nBhfYJ*;Yqq+?a^`XO_OHp1${{9WN2QnjAvI<dK=KVzH+KG9d8FX1bl2{FDfj(q1V7l+U}I<;pg)4<c=)zly&%)=ohS?z7)w&F;S7bZ>1aeENj{~JioTrVKmrH;}Vz^*Ft54Ghj1?Dl@<V>}&VG70Sq_RiFWd+`S1_l9#1wOb^&*I>A_%$eKqTd#+m^`9J@n=%(A7`KheM=bMOI01OI-OXT}37Hp(M2g41H|B>9lvm3&p3qqN*lMp1+c*FxhcJ7_XlS*dqDAaQPY%O_wGF0P5mHeN7;6DCBdL#MzjHxYmc6O~7<y}uLoOR;Vsvm_H!%-H)6K%^hSjsiRJIcQ<oN?;l1bK?i4{xg+?PtyU0IX!T5e$M7Bud5*$&_MsjeFe!*3C9!qCt5`<0H2_zTYp&eHleFHrm(f",
    b"jA+9tMNs*k9vdAVR(J_SPD_^zp^^Uk96#nEt!>;dlm#KDajjr2;*iF$*cq<~3^S(T>Vaj$1mMAeV|T0dAqo9vJ9&+jVqoz%Vjfgyc_F2lca;F*-!i3-CVQVWe8tpJ*|5eRt<Ny8zoQ&OrseKFEY&KI<fz7>UH1R3CUbt!thJ>0nVqG3T7)*SHWf)eN?IXeu=Etn<c027+*u>DiJ`>TghaHO=-7ieY<j?P6==nv-$0PMFOOZE8_Vy5zS($(`0z<nvQzx}ncJf8%B;J3v`lYf3sd?f1X7HSeiP){5NTQEm*izJv&}L%20{7I;a9Yg^9^|oQTr!Zk=Yy)ZfD?Ye3~SRh??o>NNq`;Gh&Oe?1jE~C;jLM-^Ct5`dSL+Oq8D|0;;eV_1IiU^6zb1W&u-=$*2PB?|Ugfu;55-eu#$8qB~M16XFXJ6m76hJl!mkj*6D}>Dt{fmF9F$OXkz<ESGt5gfb&Vsv`Vjz}kncrjLFADg(@(<L6@Wi?0gD8t8N_4pz#QDsDSEH#DR8+lc}GVoF9FqBWFt2`prf6v#!Oxe{In1}Q;Xa^*xBU^IyHon3ow#r+wKlM3sMoJaMyP5%NI6IX8na3C8)sA>u?MI%1L(Cc*X$pX3`s?DF=-%X1T;W)*KY#}n+9v0#n4g_?>&C=ayLbSCMJt5OQITXUU<y!eB_w^i~o2#rvdaV@M@isS~ay<}4pg>MJrmMK4>x=@e=~I>%DQgN0kR!Xm306M^lJ|n=y}gP0#0<H6XP#a`m#X}N%s%&@+OHnD+=W%v@f9IKyb%K~ZnNcYwNR7lVw>G=5&8^OZx?d+ZKi%wBl^NnkhZ)JNwy3E$&no<qtWKEdMSMm$n}6L_`{Biwl;9p5Ycup)e$=(`zxD~2O7^xmrMx4IQ6B#JKG<oMH{QI>m0~nAs&_pmFAh5*y}%v|K}0pr_@1dMT&%YpmVBj{l2RMr`V*~$)&T>_=7D{KZL_>?H~QGDL)&AXiHihG0?GYx`>J^0!8ztISETDAn>JbqYzP;Sl->)ZSFKyv4xUx)hK4Y=cA%5Cf><ERwcfh$pDQ~(<ff*3$#Re2qZ^R0)K1!QjmC!79%hEv)h}Sq3nbsD3In4U}tKlH}8_e$Csc&y396pH~uKAj^U^9izURc{**y@eO@>Mr?)hF?|&WSRdWfO*jOpXkBam#%6o>gN$ni`RTV^7pjF?sBTnJO)SUN6!g{eFNF{OO%<`=8EVhIRA3JR|FVGj3g_;r|&^KcNI*5%RV6!4-N>w+fBA>2bin2Y1v_Fix3<h^@)!i^P=E4UM@smKz+Ny<??^``30_5FaqeDVELjTWjeOZkosYR@5>*n1`t)8dxYa_lZdi}&O+RTufC>2m(q34<&wCi-I{z9MruaH4lK9@^^x#k^z7U5Qz3O%sSJ7GvM0B0<v=2W4=xnrT#=@vhitNQi}r-2?VDdDiyU=fcb|Fx~baX^IRagBp*dX19Z;c8}ylFTU%ym-Mo=Rr=I{=VhD0ehd^Fvqg*I(Nb?n^K-ep{m?cE<z7GA}x$E;QQb=T;Zy4^;wB+0Scm4bkY~`whGFq(TD@ViQ4L=N&h9ft+N>EzMEM+P5@b+1_IqX(D%Lv`_Qi6fIXpp!s^Ha;xl(FUJ<Hk%UN=iYQ=EmIeqr7=l3zGGPg|g-lYO93`<<V5OTuFJ@hu?=qwQd3kA^==?Yp;#<S>*L<XtYR3uA(!{vY|x7^E@RMN-sx6h)z>Rc;9_Ws8dZd;S9?d@fI#wdk=AMqEeNn}~^b5`W+DhiIMV2FFTPKHc{`(Keps2SXJe-p@<r0u{8D(3lZw2i#U_><9#^||xD8K}ULB?mIHyG#qB`2LYWek7*C+D98CY|>4RB_&;UF~kBc=D2Qlp+v03;A3pTK4l_$!HBARa^Xo>HS^>LSE!{Lf6n%WSkRFTq`skA5<5j;;8ocS+EN?BwZaVPlx=jHmt|)5&DRTb%jy8Y28YOp^;M&P{WwRks013k%Jc9UikYmv)#z8tNeo40=FTFg1FAQI<$F06Vwfh7y2~Uw-`_gDwfZ8mvOcC!05lyLOh8c4{GnE+Y&PQ`mLvvVay~s{KQ}1)Ed${jh-Grb_7F<6Bp&wiB%ErEW)`wHf)G+g+6Y3y0=}K?cJ@UY#O|p=cp`OT)`Zd+w4uJ>;s+8rS?&~i4g!P!ueT*(E=El~k)iOW;|WnaQeRJmw5YWZ@i@h3U@PQK9)w+*O9QmvQ30D%O5N~*Q?gHax^Yp6j?yimuI)R{GIJap8l|J%;WJB$QP+G16c+Y+IyBae+z3vo*LHCNPMXXMKK4~KvhBME5HQ$p9oyNQ%R_N@at3lS+`dM*B|CT@52XC8)Hy?0XS(1m!6en^tHITmlIKn#lQ#lvCxGnmx9ZhP?R~>2ceDw0cR_vI`0v}F;3Lnh9LZC6l=G>6m+TfLUlZS9*Pgx+PhqW!CYZ1@EG9#GUW0a^n-}8<&A1WdX|-@R;zwr3hu79AQ$ymLg75U5*5Vu5VmwUdElwL4G&x!SR|0Wn;W$pZv6=Eg!`I{CUU6*V$~`Q!HH&2j?MSk0Agt@yE&<VT;94MqH>d?l+;7DXJ&e7}APr}A_a`NhE^jbB8yu8-<d6~pdt!*v`6q|kz`BO++6lQ%;KB@N`u=dael=w=Zcy3fN_^<2d|6)#tGoq};hj)5f3LdY)3qlVPj}l!>b;gj3J9*25~Ak25YuC_@D^TuM5zcOXmyBmlOq(BD({xP9i(JJ$H0CkOwpWY?<yhXHm-8~<TzZ$ON7;=0$x$~{jRHxhKz0_G)8qoKGU%O>+sE9dQlG$jHwRt^~VE$kkM%!rKTcNLklpw6;9h)dtX>9uyecqoq+0rHLpH}eM|70_NIx|YlZj|n4u5aFU&CBB6sd1IE?E%H$*e(Y{US*!&KN5Mbb2mmnuFM5Svi6qSC>3@{wCpTV`9Aj()U%7RCVchP&+=zaD;q%(yV0",
    b"$UfE*Q%k~Y(?v$f_K2LK{U{ZNe5|<8D!hrd5IB)x3+Q>7duA1}N|MYf4cg7?mjN)y)Ug#n^=1CkV2EV~aR>T%ZZww7E=XB!dkK*GG}H3Y>J;BuqA2m6@Mj``9BE!8pgf!aG@m*pi}S#g4E)=Z3iu-Zn*6`@K4oi2CdHUQ&(zgn#2Mm)J#W5fl-YlM<+IyG{lF)MF1^==zVvT7DE1QFM}x>M%mAy;P15HN^SZJjg7g}<mnfYDm8cB4w&<7<fq6c>QKxvmEU}}{3})iP_?QAN49@p=`c?WHd6iF<kxQDcP<~6Ddt-%QwMFfJxwaOYCjqq4c88c8QXW@)?_BP274a!P{6~($j6_EE@a-Dz4(1zh1Ba*bwEPJ2uqFj7N`nnVu|V&&lw8krGkpa3mVR;!g@Cx|a$RR_6gnqiXOI3SE^Xu%n+s4_iRlY<iWaX|^|e>`>bG9ZXI=#Md@U>ZOYHONnr%pPHb2d-rF~fA(}MRx0p2|l{&4z8g30(fKgcfAYlz1hmM4gEwGHRjAH5+;*<&(Kronm7XG_374Z;jx*OW9@|7?8+wdPq8sfn<wi1i5G)fk$PWC@Vs2!FCXnrRMlhAw0%#`lEXo?fFX>vl^5$LVxH%s-u~P)Z9x3mF`82-2W<KITav`8a1XS}5OzPpKQsZK2cojj0evse?RDpu)EjJh3ex%g!0SG+k^(WDq$*05^w}X#oUa3DBu6JRzt5j;3nz6Ojz9eamp#(Ew!P)*(6p)hxX*6%@C!ui#1ck8ipR<_>+lgr?WNFSNeSwh`G2a}td?!BZb@j1;p>A^%<i8*!I^{02irpKGD@im@V<Ec>3<A5e>5$)SuPVEV)wFt4y4sR9Mx8S3k&i?*T76c%Zu6!O<)KBhdE0C$urQlgrNh*|h}#klE|KCfzNhgP^oF^&+>@oXkVLo#64F{-9=p}j)X(0z>U2|F>5wdjS#8HTy@RuR;OmY4cQkffAvC!O5(BO9`+!vzP$v_?{Vr!j;N3-Y&qTSx6cUlVa^G@_beRv63`Qgp&rU8$u01E#rk&rrn*;`GY~@21C%3z^&k-Q9t-7rZHL&ZejEAEyy-+oT^nWBv2^l_D#V^eM{bMYOij!4W>{9K?2lR$Y5z??c}O(32-je<&1mYVn@ZW;o7xVQsHvol0JHGwc=;<yME6tIF*w;MXp*IhmkS9ZQ~{BCH4x%lRmLh2s%Aa4QYq0U}Z$_p#6YRrud_VHD{}CNj(}+I;z0jLxY7IZD3Xwg9r@jd{I89(S~pG+d?pgW`0gdYxT2Ms>;DOXq{BB<QgntrF3Jzb=*#bh@2o%YNCrrsBD*6t&sn^M_6rv#k-V42j_+U}ha#U1o!a9<oTNV<)Q@v93_w*wt_8zyD%zOm&?R96@%mp(?bdMOncP*qo{?1bTMD13sarRpyxmHwph12yoA_AEYCiEaxR;S!+m-uYoIckITL+qZ230^?P@)B{#GOG&mvz0K#8aM1^B889?_u&qhqx602rN=~WE7MDOi51T<;gp-nr=OfwU)ai_i`jic1u5fWegT2+xb1>lFZ7q5qt5tzZVQeXnU3#hqASSCR&cfRL^Gx&SiR(bz|OmWJUfN%`Y4ge@!Fu;Q_V_j`WCJXKugDhzC^q|w7doaIerkzeNo6EHSFg1=_a&*Smh?l&w7eFZY;AXPjxG1(M4_zVK{z@|6aNe=W@Q4VChTM>;K6LbM;-q=NSqc)lD_k*xRUCFngtZ|SXlkgNQHtV4U@Q1?2ZlNmTJ#&N6B74$srQK*UT1cXM6uRBv?CPZ>(>eR6Y7#D7}{RV06A2D{c%jOp}Vv2LXsd&cZg8IE@UXI1ztA^OB%a$yjgLbwdGVnsTKFCw`*arhN)N(r^lTV2gE^NKg%FVH1(cn_@2!zLwh=xEcAhd%M-?I`#>Of{=3)bJd9Aan%;62m{#4U58C~vURJpE2GXio_>o>vr$kt$s*^ym&bQZJnNHrsT4y&JJz33$Z^6y@0*Ba!^uBuQbaC2t)QiP<zw}p->ynju^a_)>4ya~)U^hkmQ*^5nrsxhCsih316gcXGs6Cj&_W-V`f1Z_Owfvs;yQMzrR1v_X_I7dx?PyOxYAF1zJ>3BkcT*^{f4vNz&|&Ye+)794TIO{wFKAqs<|W;B%0an7Am<P!S8=Ij$U%e6x(k8l@|8nfL>Pb_IadO|rbVFLK*t;$n4tQC|1e3X&FzLzh<ojR1>11YLEwO_&cM@^XFkA$T_TiQzztx|=Q$8PSUY0<*FgSfGH$RoH}`+l$NddWTJS|ztuI`fvnoNA=N4z`@*Cj7cArHn*`EUBdtAdK!;WA7KD%2H6a$a@0eSkn>I!dU<}zE4-LT>S#xg&p^Jf2(T)CR1cR6<KX<DbYeBL5rF(<ZLnjW-SsTI)JmSJV+4{0IZ;57Q+FCJ#8uqOqxK5~<rIL-F~y#`$Nv$XhE;(6RFhj&N6Gn67brs@}M04b-+Zxyi;Hh_qdA(6<bp%eZOg6zhS?kt>WZyVQ?Y}Yy#Uf=N8V@K!OjR{Ya0eKNZCfg#CVG>>@<o)?Z)#>zt5v#8As?qL6*`2l%o;8j*5ne@Q@}?CY_KyUBcVmz3{(f~!YW<gP&e%3>@qvqSPiEG$_nj!pf+1l)DzQ$ePYY^Wwz`CY9^YK%GgBxBjD_NEiG@6+XjpVPBpd%Bg~lFc$~PL&#rpt{TwzzBBp>zP#Q%-)TiR;aR^S%^mDKW0{{m_EY2r-}v;4MDxzy>{Ia1N!<misWuvlR`bEJ@gNV#$Lmum1XVi8iwL^VGwBx*$MI`XTH>TacD?@tyOlw|OW;chTs`a6d@CbKb}s?50M;y2Toi{22i?ijh!(@h?WBd^)2`L<dpLd50KmKIYGqNIV&L`h&Y-qzF&j7$|M3X+elnz1M`f}&|uU7F$(f*@Pm5U{U!XLh#s!kJdT23QcQ$OlFkb67VIH#~YKjH}MK+~CQ<8<X6v",
    b"N7?62@MV_KE{(XCHYfa=jVm%<edss|oMK=IeWdf=l9g}qCv5>MjjY1T0E>7ewx<PP1tw(MMVKjcaqy-_!e~$3^FqZP&rD;pcqskikE0@~(F+VYnq%Q3T8Yc*YnNeR$jwED^^}VI3Yl$=i;Zi0^p%oJ^ROPmNKNe<9c4hv!GFR&zhkt<;m6vv<k2<*7I#;a<eUt=!}v4TG&9!`sQ8JS$K>^v7FKlNp4an?*q+Q(4_G}E^J)oxUkwrVrl`;CA05z4K*<kgSL?3{?3Eh-q3#_73IOY@GFLX_v|Wb`e^?Xmyk6kjSUWIS+^R=tzR*J44(7ZniVB}b2AS<?bD1u>lI9%o8-HgZdV7{@t66K;sj;L4Vw?UHZV#9HbrPoEdb%SZXU)hN@f46iDaeRBV{VP`@y)MXD~JiyDptLZ+8^y!AO&hH`#AM%1f~7fI*imHbG}9ucD-{8oP;~&0<@#e@<Dfj*dAW$LZ;R`Z?Idi0tlu>m&|%z?7m?WF0fDrkb0VhK8yp6=3N4R=0xdM#Kc=QPI{12k=u<-{X)>qMZvrXa;4)lK~!<3+mOFfz`8yLuNfZ}Jv{2jxgY<ZFxpW6aUnFg3`{tLN#!a*AZXgO)x#WLQYOkSb1+HAbT?Ww%oWX{sE48zn3dy9y3)GdG)_DP*A}t*q$Tr_(SAN7Qc=GY%TkJ#XNEhi@zoRH2Nsu0G0btB+XY`h6oZ~Ng6o3RCVE;@VrFY*d8}enQG8qYNEe#W{7F39H%kiRWEV<ABtnK!x;x6hbIjqdx`%j6leZS0CNjwMZ~*J0vF=r(neBMB#!e%f!vnSW0&+MCLWA+a7LtZ%*d7yp6Jfk>p>pdl-Bk!_Gmdwlw5Amr=XN~E?uWyM!z85w)aFx>Y*;k;cTE{LqNUm?tm-nNjBU=Sr5ZIYvvWVfeNyNB>xr0e$g==Y3V|C|S~QwRtIMdC9(6i7u77?^OtF9#f^H+r`^97-?!Z}ho4cl~-X^i$w^>S&6R#WeAIFwQYw4(H$hlR}G^QXv)F>HQ<+kqjt5-Fp#)f}EWOIdw)|u%ruV~XXG4BQ%BA7F3!}kq7Nh%d0fG#0UHz~SKLGG8aB#pD@%^m=C1eYcGAp>BTQ!IRT|KxJ;n`Z}%$YlMjq{(=v>a_FWt1<ghRL#eOa~B8V{^-+yVnQ+{6s0$D8$f}nE)!h~==y-tUwQDOEqn4PB4>=)Rr%|XmGz`$ayBx5MvkHwnvzo;v*Z7det;r3JZ?pFHX--w@|9~=clW>EUhJuP-NA6Uq-ts;uYSUF0fHp4Y`KPeJl~NhjF#4W{d=mCQ%O`IDnZ^|{~}gITwe?%g4`a5?wZ9xz1>;p3Wc4NLLfS@0#HBw6dzS7)(0c4|JNEUB;miwPNZRBFch{1K--}hwY!9vW)2p@haECiqhq0E_J8e9q+qr+%L5*?o!c*R62(jWDU%3tj}+ztMJSyn$R_3N-+X)R#U9)<Y0{8~B%*3Ojvor_1e!R9ZZRHF+iT1^5jX*qLQ;Rr+CwRwu-o$bO3f_Y&a|rO%mS7D-M6B*P)w9p1A1jzo3io0RA3!hu$ziC2HD_k0hDz5^3#@!X`q%XWV=D3-1-W{<8Dfga~G1`ivw|Kd@L~TtZL_XPGaPBAqpU71ObQCdkdJ@Ks=rNBdjyS3f*(-X(VrUY*27}oKkyIZ{edbTMCdo$V0pgasqHo+dd4Pnayq8NJP$~etf_2+TATFm1gT;b(D4z1GFrYw0_pb=2WGb*aUflsBIZT?k#I)>Th79$FReO$HG1UYECJn^a|%=<S7O_8i)Ubm52_X#1oMQWG}~+tLpwtqHUGYE?#Q*8S`TNOnoj;Tz<w$Q!Y6teqZeu=9{09mT_bjB;?P%otS59?p!}YB`rj)ct*4^o2U6LqArfSiX>I=570*D5;8=UqeK~dx|>kaT1gvTx}d-gyMdEq2v|3`TpZ~38W$mlPLJ%pvz{B&43S<*K8C6go<1Ht^+jz!U`Jn7V;n4_mI1YBm5>^`OzQtm>oLdO(Yy8YbM9~CZv5R6iKVE(GwxW8ExnyZ<b|uyZ?ION)VHcl(cU`vwc$-la7eD6?B+4FPXjqk=?nf-cTo8Vw0b@myr3UnJKj2pY4214!{Z9J4lQmNp$re{S^38iv0Jds?rZf4MjH?3Ma7<<q44h8a0tG~%uhDt2b$qq7%eFzMY{}h9_xjOlV&T3=2?C%@A<EXensXHQw@J8vf8XOvCuegg*ctpUGM)`<h>H0vb^G^a-pX9E@#3FOrK(?>Zu<p*?X%df<B@vG1^cZFu0sk$c(#RA=Hp94QQN>*GNMDxSOmYQv1L6=`ex`=lUS5fs`fWOM?19RlOsG-gqH*<lKoI3o@c#G!@Nv40r5g)KYA;jYOUu@_`PIfBTZP@KO3S$o<xvoG&+fwok{B8{kgpI#U`ojJ;cw&757&C1*-%+1&p1#Ne_v0sC88SCO|<?{tNG#7W~P5-iOJ_&O=R1J}2>9m5bua3dGTMm!*J41ml~(h9FJceGapv}&PaQ-R}MahLJZvY$+#iz5Rnf(ek;c~C|*tD44PzT2-hUyDpOE-up4!hH&mOTE|DveB5%=qQ<B-J_+jyW6(dM^=?%;KsB|2AWU9+y{mW0a$@9PbPW=sSnRfgwUe?uV7?yl_QkR%7NwGCLE^KuhnLx#yitqe`6={syh_+%T>77THhv$=A=o|DyH_5sSU7NX2MT4=T8!R5K#k~cZ&ppjUj&Op3L=D`4i2#Wh&#@Pho2LU7neXplsMf<dcjcB2FEqdnMNtsp<w#cpr2TIPd2h+iShsh=A2+b8mq<_&PO$!FGts*MRY<3ZYB_cxlZk8u|ZyoW1{BElLf!z?g~?tZ2DLHIHDi%ra(#vCfyLW@GbyP?MZP4Lo{Yt8KD1t{<C}8Q^)E%l2eTgpOq1B&(SpGV$$n>hV(7q(c_bjIGiEZE(&f2mme{Yz>z;JZ#4jq0s",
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
    """统一批量入口：返回六物性 + nu/alpha/pr/dh/ds + phase_status。"""
    return _evaluate_all_impl(w, t_c, _load_embedded(), False)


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
