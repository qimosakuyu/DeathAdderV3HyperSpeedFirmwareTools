# DeathAdderV3HyperSpeedFirmwareTools

> [!WARNING]
> **使用前必读 · 非官方 · 本批仅离线验证**　实验性固件研究工具，不是官方更新器。错刷可能造成鼠标或接收器永久失效，回滚不保证成功。普通调参无需刷固件。
> [完整风险和责任边界 / Read before use](DISCLAIMER.md) · [许可 / License](LICENSE) · [反馈 / Issues](https://github.com/qimosakuyu/DeathAdderV3HyperSpeedFirmwareTools/issues)
> Experimental firmware tools. The mouse or receiver can become permanently unusable. Recovery is not guaranteed. Offline checks only; no hardware validation.

> **2026-12-30 · 离线校验 / Offline only** · [本批文件与验证范围](OFFLINE.md) · [SHA-256](SHA256SUMS_OFFLINE.txt) · [JSON](offline-bundle.json)
> 未做真机刷写、掉电或恢复验收。仓库不分发厂商二进制。 / No device or recovery test; no vendor binaries.
> **证据边界 / Evidence Boundary**：本仓库当前只有离线反汇编、构建、仿真与文件校验证据；功能说明描述设计意图，不代表实体设备已生效。未完成独立真机验收前，不得宣称可刷写、可持久化、可降级或可恢复。


> [!CAUTION]
> **真机刷写状态 / Physical Flashing Status**：本仓库尚未完成实体设备刷写、功能读回、断电保持、唤醒稳定性及官方恢复验收。本文不提供经验证的刷写步骤；在独立真机验收完成前，请勿运行候选升级器或回滚器。

> **下载前必看 / Before Downloading**：本仓库遵守零厂商专有分发原则，**Releases 中只放 SHA-256 校验文件，不提供现成 EXE**。请先从[雷蛇官方支持页](https://mysupport.razer.com)下载对应型号的原版升级器，再按下方命令在自己电脑上离线合成解锁包与回滚包。

**DeathAdderV3HyperSpeedFirmwareTools 炼狱蝰蛇 V3 极速版固件解放工具箱**  
**DeathAdderV3HyperSpeedFirmwareTools — Razer DeathAdder V3 HyperSpeed Firmware Unlock Toolkit**

> **完整中英使用说明与功能详解（含开/关对比 + 专业术语 + 大白话）**: 请阅读 [USAGE_AND_FEATURES_ZH_EN.md](./USAGE_AND_FEATURES_ZH_EN.md)  
> **Full Bilingual Usage & Feature Guide (ON/OFF + Technical + Plain Language)**: See [USAGE_AND_FEATURES_ZH_EN.md](./USAGE_AND_FEATURES_ZH_EN.md)

## 硬件与固件信息 / Hardware & Firmware Info

- **Model / 型号**: Razer DeathAdder V3 HyperSpeed（炼狱蝰蛇 V3 极速版，USB 0x00C4 / 无线 0x00C5）
- **Sensor / 传感器**: Focus X 26K (0x7F Paged SPI)
- **Stock Base / 官方基线**: v1.10.01_r1
- **Companion Driver / 配套驱动**: https://github.com/qimosakuyu/RazerConfig
- **License / 协议**: 自定义非商用与实质二次开发协议（可自用、可改 UI/优化底层，严禁商用与原样搬运换皮，详见 [LICENSE](./LICENSE)）

## 核心解锁功能速览

- **传感器帧率档位候选**：源码包含 Focus X 26K 两组模式表值；设备是否接受、实际采集帧率、动态变频与跟踪表现均未完成真机验证。
- **禁用传感器休眠候选**：源码包含 `00:40` bit7 设置请求；设备端休眠状态、首帧唤醒延迟和无线功耗变化均为 `NOT VERIFIED`。
- **版本标识候选逻辑**：离线构建会更新候选包中的版本字段；升级器是否识别、是否完成刷写流程以及回滚包是否能被设备接受均未完成真机验证，不得承诺升级或恢复成功。
- **可选发射功率参数（`--txpower8`）**：源码包含发射功率字段修改候选；设备端是否接受、实际 RF 输出、抗干扰/丢包表现及功耗均未测量，不承诺抗丢包改善。

详细寄存器实值、大白话手感说明、断电边界及中英离线构建与验证边界说明，请直接查看 [USAGE_AND_FEATURES_ZH_EN.md](./USAGE_AND_FEATURES_ZH_EN.md)。

## 离线复现与校验（3 步本地合成） / 3-Step Offline Build

- **前置环境**：Windows + Python 3.10+ + `zig`（用于从 C 源码编译 Thumb 补丁，加入 `PATH` 或设 `ZIG_EXE`）+ `unicorn`（`pip install unicorn`，离线构建与仿真测试必需）。
- **步骤 1（自备官方原版）**：前往[雷蛇官方支持页](https://mysupport.razer.com)搜索并下载 `DeathAdder V3 HyperSpeed` 官方原版升级器 `v1.10.01_r1`。
- **步骤 2（本地合成解锁包与回滚包）**：
```powershell
python build_dav3hs_exe_offline.py --official ".\DeathAdderV3HyperSpeed_00C500C4_FirmwareUpdater_v1.10.01_r1.exe" --out-dir ".\out"
# （可选）运行离线 Unicorn 仿真测试：
python test_dav3hs_dispatch.py --official ".\DeathAdderV3HyperSpeed_00C500C4_FirmwareUpdater_v1.10.01_r1.exe"
```
- **步骤 3（核对 SHA-256）**：
```powershell
Get-FileHash ".\out\*.exe" -Algorithm SHA256
```

## 验证状态与使用边界 / Verification Status & Usage Boundary

- **当前状态**：本仓库目前只有离线分析、构建、仿真与文件校验证据；尚未完成对应型号的真机刷写、功能读回、断电保持、唤醒稳定性及官方恢复验收（如适用）。因此，当前不能宣称固件钩子已在实体设备生效，也不能承诺修改包或回滚包可被设备接受。
- **如何判定真机生效**：必须在精确型号、硬件版本、连接方式和固件版本均匹配的实体设备上完成刷写与读回验证，并保存原始日志和设备状态证据。仅凭驱动界面选项亮起、离线仿真或文件哈希一致，均不足以证明固件已生效。
- **雷云（Razer Synapse）兼容性**：当前没有足够的真机证据确认与雷云同时运行或切换时的行为；不要把未经验证的经验描述当作兼容性保证。
- **风险底线**：在真机刷写、异常恢复与官方回退路径完成独立验证前，不建议在唯一主力设备上尝试本仓库的实验候选。离线生成回退候选不等于设备一定接受降级。

<!-- LEGAL-NOTICE:START -->
## 安全红线与免责声明 / Safety Redline & Disclaimer
- **刷前四项自检**：① 核对精确型号与 USB PID（严禁跨型号混刷）；② 校验文件 SHA-256；③ 备好原厂回滚包；④ 知晓刷写可能导致保修失效或设备变砖，风险自担。
- **非官方与零原厂二进制 / Non-Affiliation & No Binaries**：独立社区研究项目，与 Razer Inc. 及 PixArt Imaging 无隶属关系，不含亦不分发任何受版权保护的原厂固件镜像；依据本仓 [LICENSE](LICENSE)（非商用许可）按原样（AS-IS）提供，反作弊与赛事合规由用户自负。
- **免费防骗 / Free & Anti-Scam**：完整源码与脚本均在 GitHub 免费获取，严禁商用与二手平台付费倒卖；作者不提供付费售后，请警惕二次打包篡改。
- **权利人通道与完整条款 / Contact & Full Terms**：权利人如有异议请通过 [GitHub Issues](https://github.com/qimosakuyu/DeathAdderV3HyperSpeedFirmwareTools/issues) 联系核实处理；完整条款见 [DISCLAIMER.md](https://github.com/qimosakuyu/qimosakuyu/blob/main/DISCLAIMER.md)。
<!-- LEGAL-NOTICE:END -->
