# DeathAdderV3HyperSpeedFirmwareTools 炼狱蝰蛇 V3 极速版固件解放工具箱

> **2026-12-30 · 离线校验 / Offline only** · [本批文件与验证范围](OFFLINE.md) · [SHA-256](SHA256SUMS_OFFLINE.txt) · [JSON](offline-bundle.json)
> 未做真机刷写、掉电或恢复验收。仓库不分发厂商二进制。 / No device or recovery test; no vendor binaries.

> DeathAdderV3HyperSpeedFirmwareTools — Razer DeathAdder V3 HyperSpeed Firmware Unlock Toolkit

## 1. 仓库定位与硬件范围 / Overview & Hardware Scope

- **适用型号 / Supported Models**: Razer DeathAdder V3 HyperSpeed（炼狱蝰蛇 V3 极速版，USB 0x00C4 / 无线 0x00C5） / Razer DeathAdder V3 HyperSpeed (USB 0x00C4 / Wireless 0x00C5)
- **光学传感器 / Optical Sensor**: Focus X 26K (0x7F Paged SPI)
- **官方基线固件 / Stock Base Firmware**: v1.10.01_r1
- **轮询率规格 / Polling Rate**: 1000Hz 原装接收器 / 选配 HyperPolling 8K 接收器最高 8000Hz（1000Hz stock receiver / up to 8000Hz with optional HyperPolling 8K receiver）
- **配套仓库 / Companion Repo**: https://github.com/qimosakuyu/RazerConfig
- **开源协议 / License**: 自定义非商用与实质二次开发协议（可自用/改 UI/优化底层，严禁商用与原样搬运换皮，详见 LICENSE） / Non-Commercial & Substantive Derivative License (see LICENSE)

## 2. 功能详解（真实寄存器 + 全部档位 + 大白话手感 / Detailed Features）

> **证据边界 / Evidence boundary**：以下功能描述仅反映源码与离线寄存器映射的设计意图；不证明实体设备已接受、功能已生效或性能已改善。所有真机刷写、读回、断电、无线与恢复行为均为 `NOT VERIFIED`。


### 2.1 本仓库实际固件能力与 Focus X 26K 安全隔离（炼狱蝰蛇 V3 极速版 · 00C4/00C5 · Focus X 26K · v1.10.01_r1）
- **源码候选能力**：离线源码包含 `0B:86` SPI 命令路径、最多 16 槽 RAM 重放结构及 Focus X 26K 寄存器候选；设备是否接受命令、模式切换是否重放、帧率与休眠功能是否生效均未完成真机验证。
- **重要边界说明（为什么没有 Motion Sync 和直线修正）**: Focus X 26K 与 PAW3950/PAW3399 寄存器映射不同，RazerConfig 通过 `DEV_SPI_FOCUSX26K` **主动屏蔽**了未验证的 `0D:48`（Motion Sync）、`00:56`（直线修正）、`0C:4D`（落地响应）、`06:6B`（静止死区）、`0D:4F`（高 DPI 平滑）与 `05:44`（动态降频），防止误写导致传感器异常。
- **源码候选（RAM 重放）**：源码包含最多 16 个参数槽位及模式切换后的重放路径；DPI/回报率切换是否保留、设备是否接受重放以及断电后的状态均未完成真机验证。
- **English**: Source contains a candidate `0B:86` SPI path and 16-slot RAM replay design with `DEV_SPI_FOCUSX26K` isolation. Hardware acceptance, runtime replay, and the two Focus X 26K feature effects are **NOT VERIFIED**.

### 2.2 Focus X 26K 传感器扫描帧率 2 档 / Focus X 26K Sensor FPS Presets（`07:42` + `06:62`，共 2 档）
- **全部可选档位**:
  1. **Focus X 26K 高帧模式表候选（`0x29 / 0x20`）**：源码映射至 M0/M1 候选值；实际采集帧率、动态变频、延迟与功耗均未实测。
  2. **Focus X 26K 标准模式表候选（`0x53 / 0x10`）**：源码映射 M2/M3 候选值；设备是否接受、实际扫描率与无线续航变化均未验证。
- **大白话体感**: 两组值代表源码中的高帧/标准模式表候选；是否被实体设备接受、是否改变轨迹或续航均未测量，不作竞技效果承诺。
- **English**: Source maps candidate Focus X 26K mode-table values (`07:42` + `06:62`) for High-FPS and Standard modes. Hardware acceptance, capture rate, tracking, and battery effects are **NOT VERIFIED**.

### 2.3 禁用传感器休眠 / Disable Sensor Rest Mode（`00:40` bit7，开 / 关）
- **开了有什么用（ON）**: 源码请求设置 Focus X 26K `00:40` bit7；设备是否接受、Rest 状态变化及首帧唤醒延迟均未实测。
- **关了有什么用（OFF）**: 源码选择原厂默认值候选；实际休眠条件、唤醒行为与无线续航变化均未验证。
- **大白话体感**: 该选项旨在请求改变传感器 Run/Rest 状态；首帧唤醒延迟与无线功耗变化均未测量，不作场景推荐。
- **English**: Requests a change to `00:40` bit7. Device acceptance, Rest-state transitions, first-frame wake latency, and battery impact are **NOT VERIFIED**.

## 3. 离线构建与验证边界 / Offline Build & Validation Boundary

> **仅限离线研究 / Offline research only**：本仓库没有独立真机刷写、功能读回、断电保持、无线稳定性或官方恢复验收。生成的 Unlock/Rollback 文件均为离线研究候选，不是经验证的设备更新器。
> **不要运行候选 EXE，不要连接设备刷写、降级或恢复，不要执行 USB/HID 写操作。**
> Do not run generated candidates or use them to flash, downgrade, recover, or write to USB/HID devices.

- 允许范围：源码阅读、离线构建、静态分析、模拟测试、文件完整性与 SHA-256 校验。
- NOT VERIFIED：设备是否接受候选包、固件上报版本变化、无线/电池行为及官方回滚效果。
