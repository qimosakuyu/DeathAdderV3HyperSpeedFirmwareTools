# DeathAdderV3HyperSpeed · 2026-12-30 离线批次 / Offline inventory

未做真机验证。以下仅核对本批本地文件，不代表所有历史版本或其他构建环境。非官方项目，不提供厂商固件下载。

| 文件 / File | Bytes | SHA-256 | 证据 / Evidence |
|---|---:|---|---|
| `DeathAdderV3HyperSpeed_00C500C4_Rollback_v1.10.01.exe` | 4487291 | `c417eb0fd89dc331acfa3a94b989c3f3f1211a37b8f318499254a6ef2fd3842c` | reference-match |
| `DeathAdderV3HyperSpeed_00C500C4_Unlock_MaxRF8dBm_v1.99.00.exe` | 4487517 | `7d3ed11b8d94bb798d21e07c8f31c43b9af41a341aa7892d43d4480dfd493c7a` | double-build |
| `DeathAdderV3HyperSpeed_00C500C4_Unlock_v1.99.00.exe` | 4487516 | `18946eb646f787496436eb6dbcf8187b2bdebedb60227a6b77617691f4480fb8` | double-build |

仅校验同名、同批次文件。PowerShell：`Get-FileHash -Algorithm SHA256 -LiteralPath 文件路径`。校验失败请停止使用。

**double-build**：核对原厂输入后，同一台 Windows 主机、两份干净源码、分离的输出与缓存，逐字节一致。不是跨平台或两种编译器复现。 / Two isolated builds on one host, byte-identical.

构建入口：`build_dav3hs_exe_offline.py`。原厂输入：`DeathAdderV3HyperSpeed_00C500C4_FirmwareUpdater_v1.10.01_r1.exe`，SHA-256 `7e5e59950241698264546ded5d682fb829daecaaba7d56a71de4260d002eca3c`。

本批双构建项与 12 月 27 日对应文件逐字节一致。旧参考记录保留在 Git 历史中。

**reference-match**：对应仓库既有 SHA-256，未在本轮重新构建。 / Matched the existing reference, not rebuilt in this round.

[本批清单](SHA256SUMS_OFFLINE.txt) · [机器可读记录](offline-bundle.json) · [仓库说明](README.md)
