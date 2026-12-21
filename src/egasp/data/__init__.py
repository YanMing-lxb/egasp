"""egasp 物性数据包。

物性参数库只保留两个内嵌系数模型模块 ``_egw_tp5`` / ``_egw_sr1``，
由 ``egasp._datasets`` 加载时校验契约，``egasp.Mixture`` 直接调用其公开内核函数。
"""
