# China Southern Power Grid Statistics

# 南方电网电费数据HA集成

[![hacs_badge](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/integration)
[![GitHub release (latest by date)](https://img.shields.io/github/v/release/cubicpill/china_southern_power_grid_stat)](https://github.com/CubicPill/china_southern_power_grid_stat/releases)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)

## 支持功能

- ✅支持南方电网覆盖范围内的电费数据查询（广东、广西、云南、贵州、海南）
- ✅支持使用手机号、短信验证码和密码（可选）登录，支持南网在线APP、微信、支付宝扫码登录
- ✅支持多个南网账户（每个账户一个集成），支持单个账户下的多个缴费号
- ✅数据自动抓取和更新（默认间隔4小时，可配置）
- ✅全程GUI配置，无需编辑yaml进行配置（暂不支持yaml配置）

可接入如下数据：

- 当前余额和欠费
- 当前阶梯电量数据（档位、阶梯剩余电量、阶梯电价）
- 昨日用电量
- 最新一日用电量、电费（取有数据的最近一日）
- 本年度总用电量、总电费（非实时，更新到上个月）
- 本年度每月用电量、电费（非实时，更新到上个月）
- 上年度总用电量、总电费
- 上年度每月用电量、电费
- 当月累计用电量、电费（非实时，有2天左右的延迟）
- 当月每日用电量、电费（非实时，有2天左右的延迟）
- 上月累计用电量、电费
- 上月每日用电量、电费

❌**不支持**阶梯电费设置（仅能获取当前所在阶梯）、峰谷电价设置和电费计算（本插件只进行数据抓取和转换，不进行任何计算），
暂时也没有支持计划（南网暂时没有统一的API），如有需求，建议单独创建对应的电价实体。

❌因为南网登录API调整，不再支持登录态失效之后自动重新登录，需要手动重新登录。

## 项目结构

```text
china_southern_power_fix-master/
  ├─ custom_components/
  │  └─ china_southern_power_fix/
  │     ├─ __init__.py                 # 集成入口：校验登录态、加载/卸载平台、设备/实体清理、移除时登出
  │     ├─ config_flow.py              # 配置/选项流程：短信/密码+短信/扫码登录；添加缴费号；设置刷新间隔
  │     ├─ sensor.py                   # 传感器与协调器：并发抓取与合并、最近日推导、上月/上年窗口更新策略
  │     ├─ const.py                    # 域名、键名、实体后缀、属性键、阈值/默认值等常量
  │     ├─ manifest.json               # HA 清单：域名、版本、依赖、iot_class、配置入口
  │     ├─ strings.json                # 前端字符串（表单/提示）
  │     ├─ translations/
  │     │  ├─ en.json
  │     │  └─ zh-Hans.json             # 文案本地化
  │     ├─ csg_client/
  │     │  ├─ __init__.py              # 同步客户端：API 封装、RSA/AES 加解密、异常类型、账户模型
  │     │  └─ const.py                 # 客户端常量：API 路径/键名、登录/二维码类型、加密参数
  │     ├─ csg_client_demo.py          # 客户端使用示例（非 HA 环境）：登录与数据获取演示
  │     └─ utils.py                    # 工具函数占位
  ├─ img/                               # 截图（配置界面/传感器属性等）
  ├─ hacs.json                          # HACS 元数据
  └─ README.md                          # 说明文档（本文件）
```

### 主要模块与功能映射
- `custom_components/china_southern_power_fix/__init__.py`
  - 启动时校验 `auth_token`，失效触发重认证；加载/卸载 `sensor` 平台
  - 删除设备时移除关联实体并更新配置；移除集成时调用客户端登出
- `custom_components/china_southern_power_fix/config_flow.py`
  - 配置流程：短信验证码、密码+短信、南网/微信/支付宝扫码登录
  - 选项流程：添加已绑定缴费号；调整刷新间隔（默认4小时，最小60秒）
  - 处理登录态过期（重认证）
- `custom_components/china_southern_power_fix/sensor.py`
  - 定义余额/欠费、昨日用电、最近日用电/电费、本年/本月/上月用电与电费、阶梯档位/剩余/电价等传感器
  - `DataUpdateCoordinator` 并发抓取与合并：当月/上月每日用量与电费两路接口合并；当月无数据回退上月
  - 历史数据策略：上月（每月1-3日）/上年（1月1-7日）窗口更新，其余时间缓存
- `custom_components/china_southern_power_fix/const.py`
  - 域名、配置键、实体后缀、属性键、状态标记、超时与阈值、默认刷新间隔
- `custom_components/china_southern_power_fix/csg_client/__init__.py`
  - 同步客户端：底层请求封装、错误码归一化、RSA 密码加密与 AES 业务参数加密
  - 原始接口：登录/二维码登录、账户/计量点、日/月统计、余额欠费等；高层封装常用查询
- `custom_components/china_southern_power_fix/csg_client/const.py`
  - 客户端常量、字段名、登录/二维码类型、加密 KEY/IV、公钥等
- 其他：`manifest.json`（依赖/元数据）、`strings.json` 与 `translations/*`（前端文案）、`csg_client_demo.py`（示例）

## 使用方法

使用[HACS](https://hacs.xyz/)或[手动下载安装](https://github.com/lesamly/china_southern_power.gitreleases)

注意：本集成需求`Home Assistant`最低版本为`2022.11`。

### 配置界面

支持的登录方式

<img src="https://raw.githubusercontent.com/CubicPill/china_southern_power_fix/master/img/setup_login.png" alt="" style="width: 400px;">

配置界面

<img src="https://raw.githubusercontent.com/CubicPill/china_southern_power_fix/master/img/setup_add_account.png" alt="" style="width: 400px;">

添加缴费号

<img src="https://raw.githubusercontent.com/CubicPill/china_southern_power_fix/master/img/setup_select_account.png" alt="" style="width: 400px;">

传感器列表
- 余额
- 欠费
- 当前阶梯档位
- 当前阶梯剩余电量
- 当前阶梯电价
- 上月电费
- 上月用电量
- 当月用电量
- 当月电费
- 本年度电费
- 本年度用电量
- 上年度电费
- 上年度用电量
- 最近日用电量
- 最近日电费
- 昨日用电量




传感器额外参数（每月用量、每日用量）

<img src="https://raw.githubusercontent.com/CubicPill/china_southern_power_fix/master/img/sensor_attr.png" alt="" style="width: 400px;">

参数设置

<img src="https://raw.githubusercontent.com/CubicPill/china_southern_power_fix/master/img/setup_params.png" alt="" style="width: 400px;">

### 数据更新策略

由于上月数据和去年数据在生成之后一般不会发生变化，因此对于上月累计用电量、上月每日用电量、上年度累计用电量、上年度每月用电量，数据更新间隔将会与一般更新间隔有所不同。
具体更新策略如下：

对于上月数据，在每月前3天（1~3日）将会跟随一般更新间隔更新（默认为4小时），其余时间将会停止更新，但数据依然可用。

对于去年数据，在每年一月的前7天（1月1日~1月7日）将会每天更新（在每天第一次触发更新时更新），其余时间将会停止更新，但数据依然可用。

如果需要强制刷新数据，重载集成即可。

## 一些技术细节

### 登录接口加密原理

登录接口的请求数据和返回数据都经过加密，其中请求数据经过两层加密：整个请求数据的`AES`加密和密码字段的`RSA`
公钥加密（密钥、公钥具体值见代码）。

加密前的请求数据结构如下：

```json5
{
  "areaCode": "xxx",
  "acctId": "xxx",
  "logonChan": "xxx",
  "credType": "xxx",
  "credentials": "xxx"  // <- encrypted with RSA
}
```

返回数据同样经过`AES`加密，密钥与请求数据相同。但返回值其中暂时不包含有用信息，验证状态码正常后可以直接忽略内容。

### Web端接口和App端接口

对于南网API相关信息的提取主要通过Web端的抓包和JS代码获取。
之后因为登录态有效期问题，对App端抓包进行比对后切换到App端API。
经过验证，Web端（网上营业厅）和App端（南网在线）的API接口基本相同，差别主要在于：

|              | Web                        | App                     |
|--------------|----------------------------|-------------------------|
| API路径        | ucs/ma/wt/                 | ucs/ma/zt/              |
| 支持登录方式       | 手机号+验证码（+密码），南网在线/微信/支付宝扫码 | 手机号+验证码（+密码），微信/支付宝跳转登录 |
| token有效期     | 几小时（有待进一步确认）               | 较长（有待进一步确认）                      |
| Cookies      | token包含在cookies中           | 无cookies                |
| 敏感信息（姓名、地址等） | 部分信息用“*”隐去                 | 有明文全文                   |

另外在HTTP请求头上有细微的差别（如：UA），但实际上对于请求的返回结果没有影响。

### API 实现库

本项目代码中的[`csg_client/__init__.py`](https://github.com/CubicPill/china_southern_power_grid_stat/blob/master/custom_components/china_southern_power_grid_stat/csg_client/__init__.py)
是对南网在线 App API 的实现，可以独立于此项目单独使用。
详细使用方法见`csg_client_demo.py`

## Thank you
- [lyylyylyylyy](https://github.com/lyylyylyylyy): PR [#30](https://github.com/CubicPill/china_southern_power_grid_stat/pull/30) 短信验证码登录支持

感谢[瀚思彼岸](https://bbs.hassbian.com/)论坛以下帖子作者的辛苦付出，排名不分先后

- [不折腾，超简单接入电费数据](https://bbs.hassbian.com/thread-18474-1-1.html)
- [北京电费查询加强版](https://bbs.hassbian.com/thread-13820-1-1.html)
- [电费插件（Node-Red流）-广东南方电网](https://bbs.hassbian.com/thread-17830-1-1.html)
- [【抄作业】电费插件(NR流)-南网](https://bbs.hassbian.com/thread-18122-1-1.html)

自定义集成教程参考：[Building a Home Assistant Custom Component Part 1: Project Structure and Basics](https://aarongodfrey.dev/home%20automation/building_a_home_assistant_custom_component_part_1/)

项目基于：https://github.com/CubicPill/china_southern_power_grid_stat.git 进行调整






