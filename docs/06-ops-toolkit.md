# 06 · 自动化运维工具

## 1. 三个工具

| 工具 | 命令 | 输入 | 输出 |
|---|---|---|---|
| 配置备份 + 差异 | `backup` | 设备 running-config | 快照 + unified diff 报告 |
| 端口/光模块巡检 | `inspect` | `show interfaces status`、`show interfaces transceiver` | 状态/温度/光功率/告警表 |
| RoCE 计数器告警 | `roce-alert` | 两次 `ethtool -S` 快照 | delta、阈值、告警表 |

设计原则：

- **只读**：只执行 show / ethtool -S 类命令，不推送配置；
- **无第三方依赖跑 demo**：零成本演示只用 Python 标准库；
- **可测**：解析、差异、阈值逻辑都有单元测试；
- **可接真实设备**：真实模式通过 Netmiko/Paramiko 连接，配置样例在 `config/`；
- **密码不落盘**：只通过环境变量读取；
- **输出明显标注来源**：demo 报告带 `DEMO FIXTURE DATA`，避免误用。

## 2. 一键演示

```bash
python -m netops demo
```

或者：

```powershell
.\scripts\demo.ps1
```

生成：

```text
reports/demo/index.md
reports/demo/backup-diff.md
reports/demo/port-inspection.md
reports/demo/roce-alert.md
```

演示使用 `fixtures/` 下的合成数据：

- 配置差异：leaf1 增加一行 `vxlan flood vtep 10.255.0.2`；leaf2 不变；
- 端口巡检：leaf1 的 Ethernet4 有 notconnect / 高温 / 低光功率，Ethernet5 速率不匹配；
- 计数器：host-a 的 `rx_pause`/`rx_discards`/`rx_out_of_buffer`/`tx_discards` 超阈值；host-b 正常。

这些数字是故意构造的，不是硬件测量。

## 3. 分命令演示

```bash
python -m netops backup --demo
python -m netops inspect --demo
python -m netops roce-alert --demo
python -m netops roce-alert --demo --fail-on-alert
```

`--fail-on-alert` 在有告警时返回退出码 1，方便 cron/CI 判断；默认只生成报告并返回 0。

## 4. 真实设备模式

### 4.1 安装依赖

```bash
python -m pip install -r requirements-real.txt
```

### 4.2 准备配置

复制并修改：

```bash
cp config/netops.example.json config/netops.json
```

然后把 `host` 改成你的设备地址，密码通过环境变量提供：

```bash
export NETOPS_PASSWORD='...'
export ROCE_PASSWORD='...'
python -m netops backup --config config/netops.json --store-dir backups
python -m netops inspect --config config/netops.json
python -m netops roce-alert --config config/netops.json --interval 30 --fail-on-alert
```

Windows PowerShell：

```powershell
$env:NETOPS_PASSWORD = "..."
$env:ROCE_PASSWORD = "..."
python -m netops backup --config config/netops.json
```

### 4.3 支持的设备类型

当前默认：

- 交换机：`arista_eos`（Netmiko）；
- Linux：`paramiko` 执行 `ethtool -S <interface>`。

其他厂商可以扩展 `Device.device_type` 并在 `inspect.py` 里适配命令/解析器；不要直接假设 Cisco/Huawei 的输出格式与 EOS 相同。

## 5. 设计细节

### 5.1 配置备份与差异

`netops/backup.py`：

- 把当前 running-config 写入 `backups/<device>/<UTC timestamp>.cfg`；
- 与同目录中按文件名排序的最后一份快照做 unified diff；
- 输出新增/删除行数；
- 首次运行为 `initial`，没有变化为 `unchanged`，有差异为 `changed`；
- `difflib` 只做文本比较，不验证语义正确性或部署安全性。

注意：

- 某些设备命令回显会带时间/终端控制字符；真实环境可能需要先清理 banner/prompt 再 diff；
- 建议配合“变更前快照 + 变更后快照”流程；
- 不要把密码、密钥、SNMP community 写进配置样例。

### 5.2 端口/光模块巡检

`netops/inspect.py`：

- 解析 `show interfaces status` 的标准列；
- 解析 `show interfaces transceiver` 的标准列；
- 按设备 `expected_speed`、温度上限、Rx 光功率下限检查；
- 光模块缺失时不强制报错，但会记录 N/A。

告警示例：

- 端口 `notconnect`；
- 速率与预期不一致；
- 模块温度超过阈值；
- Rx 光功率低于阈值。

真实环境注意：

- EOS 版本/平台不同，transceiver 输出列可能变化；上线前先用真实输出验证解析器；
- 空置端口会报 `notconnect`，应结合端口台账判断是否真的需要处理；
- “温度高”不等于“光模块坏”，还要看风扇、环境温度和告警趋势。

### 5.3 RoCE 计数器告警

`netops/roce.py`：

- 计数器是累计值，必须比较两次快照的 delta；
- 阈值表示“两次采样之间的最大增量”；
- `rx_discards` 阈值为 0 时，任何正增量都会告警；
- 计数器回绕/重启（delta 为负）标记为 `reset`，不按告警处理；
- 缺失的计数器标记为 `missing`，不伪造为 0。

默认阈值：

```json
{
  "rx_pause": 1000,
  "rx_discards": 0,
  "rx_out_of_buffer": 10,
  "tx_discards": 0,
  "tx_pause": 0
}
```

这些只是演示阈值，不是生产标准。生产阈值应根据端口速率、队列深度、业务 SLO 和基线调整。

不要把 `rx_pause` 单独当故障：pause 是无损控制的一部分。必须结合：

- pause duration / pause 帧速率；
- `rx_discards` / `rx_out_of_buffer`；
- 应用层吞吐、时延、重传；
- 交换机侧 PFC/ECN 统计。

## 6. 真实模式的边界

- 当前开发环境没有真实交换机/网卡，也没有安装 Netmiko/Paramiko；**真实模式未在本环境执行**。demo 模式已通过测试。
- 真实模式的命令/解析器需要按你的设备输出微调；第一次上线建议先用只读账号逐台试，不要批量。
- 只读不代表没有影响：登录、show 命令和 SNMP 仍会占用控制面资源；高频轮询要控制间隔。
- 备份文件可能包含敏感信息（ACL、community、路由策略），存放目录要限权，不要提交到公开 Git 仓库。

## 7. 调度建议

### 7.1 cron

```cron
# 每 5 分钟做一次计数器告警；有告警时退出码为 1
*/5 * * * * cd /opt/mini-ai-network-portfolio && /usr/bin/python3 -m netops roce-alert --config config/netops.json --interval 30 --fail-on-alert >> /var/log/netops-roce.log 2>&1

# 每天 02:10 做配置备份/差异
10 2 * * * cd /opt/mini-ai-network-portfolio && /usr/bin/python3 -m netops backup --config config/netops.json >> /var/log/netops-backup.log 2>&1
```

### 7.2 systemd timer

把命令封装成 service，再用 timer 触发；生产环境应加：

- 独立系统用户；
- 环境变量文件权限 600；
- 失败重试和日志轮转；
- 告警接收端（webhook/邮件），不要只看退出码。

## 8. 测试

```bash
python -m unittest discover -s tests -v
```

覆盖：

- unified diff / 添加删除计数；
- 首次快照、无变化、有变化；
- 接口/光模块解析与异常告警；
- 计数器解析、delta、missing/reset；
- demo 报告生成；
- PFC/ECN 模型边界；
- Containerlab YAML 引用检查。

## 9. 扩展方向

- 把 `backup` 的结果接入 Git，形成配置版本历史；
- 加 `--json` 输出，方便接监控/CMDB；
- 增加“变更前/后检查”模式：自动跑关键 `show` 命令并对比；
- 接入 Prometheus node_exporter / 自定义 exporter；
- 给 EOS 设备增加 `show interfaces transceiver detail` 解析；
- 真实硬件到位后，把 PFC/ECN 计数器汇总进 `results/pfc-ecn-hardware-results.template.csv`。

