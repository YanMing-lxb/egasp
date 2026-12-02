# 旧版 VBA 加载项

此文保留通过 `egasp.exe` 计算的旧版流程。当前 CFFI 加载项的安装与迁移见 [表格版安装](spreadsheet_setup.md)。

### 旧版 VBA 加载项

egasp 附带一个纯 VBA 的 Excel/WPS 加载项（源码位于 `excel_addin/`），在单元格内通过
`EG_*` 自定义函数调用本地 `egasp.exe` 查询物性；不依赖 Office.js / Web Add-in 运行时。

### 构建加载项与完整应用包

1. 安装开发依赖：

   ```bash
   uv sync --locked --dev
   ```

2. 构建纯 VBA 加载项（复制 `.bas` / `.xml`；本机装有 Excel + pywin32 时可自动生成 `.xlam`）：

   ```bash
   make excel-addin
   ```

3. 构建 onedir 二进制，再汇总打成完整应用 7z：

   ```bash
   make build
   make app-builder
   ```

4. 解压 `dist/egasp-v*/` 后运行 `configure_egasp_env.bat` 配置环境变量，再按
   `excel_addin/README.md` 在 Excel/WPS 中按顺序导入 VBA 模块。


## 升级

```
pip3 install --upgrade egasp
```

winget 安装的便携版：

```
winget upgrade --id YanMing-lxb.EGASP
```

## Excel/WPS VBA 加载项使用说明

### 使用方法

#### 1. 使用功能区按钮

在 Excel 功能区中找到 `EGASP` 选项卡，包含以下功能：

- **初始化 EGASP**：配置 EGASP 环境与可执行文件路径
- **物性参数查询 / 函数向导**：按提示填写浓度、温度与物性参数
- **清除缓存**：清除计算缓存
- **缓存状态**：查看缓存使用情况
- **关于**：查看加载项版本信息

#### 2. 使用自定义函数

在 Excel 单元格中直接输入函数，例如：

```excel
=EG_RHO("volume", 0.5, 25)  // 获取体积浓度 50%、温度 25°C 时的密度
=EG_MU("mass", 0.3, 10)   // 获取质量浓度 30%、温度 10°C 时的粘度
=EG_CP("volume", 0.6, 30)  // 获取体积浓度 60%、温度 30°C 时的比热容
=EG_K("volume", 0.4, 50)  // 获取体积浓度 40%、温度 50°C 时的导热系数
=EG_H("volume", 0.5, 60)  // 获取体积浓度 50%、温度 60°C 时的焓值 (J/kg，相对值)
=EG_TF("mass", 0.7)  // 获取质量浓度 70% 时的冰点
=EG_TB("volume", 0.3)  // 获取体积浓度 30% 时的沸点
```

#### 3. 高级使用场景

##### 场景1：温度变化对物性的影响

```excel
// A列：温度值从-30到100，步长10
// B列：体积浓度50%时的密度变化
=EG_RHO("volume", 0.5, A2)

// C列：体积浓度50%时的粘度变化
=EG_MU("volume", 0.5, A2)
```

##### 场景2：浓度变化对冰点的影响

```excel
// A列：体积浓度从0.1到0.9，步长0.1
// B列：对应的冰点
=EG_TF("volume", A2)
```

##### 场景3：质量浓度与体积浓度转换

```excel
// A列：质量浓度
// B列：转换为体积浓度
=EG_VOL("mass", A2, 25)

// C列：转换回质量浓度（验证）
=EG_MASS("volume", B2, 25)
```

##### 场景4：综合热物性分析

```excel
// A列：温度
// B列：密度
=EG_RHO("volume", 0.5, A2)

// C列：比热容
=EG_CP("volume", 0.5, A2)

// D列：导热系数
=EG_K("volume", 0.5, A2)

// E列：粘度
=EG_MU("volume", 0.5, A2)

// F列：焓值（相对值，同一浓度下可直接取焓差算热量）
=EG_H("volume", 0.5, A2)
```

### 支持的函数

| 函数名 | 描述 | 参数 |
|-------|------|------|
| `EG_INITIALIZE` | 初始化 EGASP | 无 |
| `EG_PROPERTY` | 通用属性查询 | type, value, temp, prop |
| `EG_RHO` | 获取密度 | type, value, temp |
| `EG_MU` | 获取粘度 | type, value, temp |
| `EG_CP` | 获取比热容 | type, value, temp |
| `EG_K` | 获取导热系数 | type, value, temp |
| `EG_H` | 获取焓值 (J/kg，相对值，以各浓度参考温度为零点) | type, value, temp |
| `EG_TF` | 获取冰点 | type, value |
| `EG_TB` | 获取沸点 | type, value |
| `EG_MASS` | 计算质量浓度 | type, value, temp |
| `EG_VOL` | 计算体积浓度 | type, value, temp |
| `EG_CLEAR_CACHE` | 清除缓存 | 无 |
| `EG_TOGGLE_CACHE` | 切换缓存状态 | enabled |
| `EG_CACHE_STATUS` | 获取缓存状态 | 无 |

### 参数说明

- **type**：浓度类型，支持 `volume`（体积浓度）或 `mass`（质量浓度）
- **value**：浓度值，范围 0.1-0.9
- **temp**：温度值，单位 °C，范围 -35~125
- **prop**：物性参数名称，支持：
  - `rho` 或 `density`：密度
  - `mu` 或 `viscosity`：粘度
  - `cp` 或 `specific_heat`：比热容
  - `k` 或 `thermal_conductivity`：导热系数
  - `h` 或 `enthalpy`：焓值（相对值，J/kg，由比热容梯形法积分换算）
  - `freezing` 或 `freezing_point`：冰点
  - `boiling` 或 `boiling_point`：沸点
  - `mass` 或 `mass_concentration`：质量浓度
  - `volume` 或 `volume_concentration`：体积浓度

### 错误提示说明

- `#ERROR: 未找到EGASP可执行文件路径`：请先运行 EG_INITIALIZE 函数
- `#ERROR: 无效的浓度类型`：浓度类型必须是 volume 或 mass
- `#ERROR: 浓度值超出范围`：浓度值必须在 0.1-0.9 之间
- `#ERROR: 温度超出范围`：温度必须在 -35°C 到 125°C 之间
- `#ERROR: 无效的物性参数`：请检查物性参数名称是否正确

## 常见问题

### 1. EGASP 功能区不显示
- 检查宏是否启用
- 重启 Excel/WPS
- 按顺序重新导入 `EGASP_Cache.bas`、`EGASP_Module.bas`、`EGASP_Register.bas`、`EGASP_Ribbon.bas`

### 2. 函数返回 #NO_EXE_FOUND
- 运行 `设置` 按钮配置 EGASP 可执行文件路径
- 确保 `egasp.exe` 已正确安装

### 3. 函数返回 #EXEC_ERROR
- 检查输入参数是否正确
- 确保浓度和温度在有效范围内

### 4. Excel/WPS 崩溃或无响应
- 尝试清除缓存
- 检查 EGASP 可执行文件是否为最新版本
- 减少批量处理的数据量
