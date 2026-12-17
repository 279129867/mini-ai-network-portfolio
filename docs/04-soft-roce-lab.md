# 04 · Soft-RoCE 双机实验

> 标签：**真实可执行的软件实验，但不是硬件无损实验**。  
> Soft-RoCE 能验证 Linux RDMA 工具链、`ib_write_bw` 流程和基础性能；它不能测硬件 PFC/ECN。

## 1. 实验目标

1. 在两台 Linux 主机上加载 `rdma_rxe`，把 Soft-RoCE 绑定到真实以太网接口；
2. 用 `ib_write_bw` 跑通 RDMA WRITE 带宽测试；
3. 形成可复现的记录表，能解释消息大小、链路速率、CPU 对吞吐的影响；
4. 明确记录“没有 PFC/ECN 数据”的边界，为后续硬件实验留下接口。

## 2. 硬件/系统

| 项目 | 最低要求 | 说明 |
|---|---|---|
| 主机 | 两台 x86 Linux | 现有 i5-7400、i5-4460 都足够做功能验证 |
| 内存 | 4GB+ | 8GB 可跑，16GB 更稳 |
| 网卡 | 任意有线以太网卡 | 1GbE 是零成本档真实上限 |
| 连接 | 直连网线或同一二层交换机 | 避免经过 Wi-Fi/路由器 NAT |
| 系统 | Ubuntu 22.04/24.04 裸机 | 不建议 WSL2/VMware |

> 如果使用 VMware：只能在 VM 里做 Soft-RoCE 流程演练；不要把它写进“无损实测”结论。

## 3. 拓扑与地址

```text
host-a  192.168.50.1/24  eth0  <---- 直连网线 ---->  eth0  host-b  192.168.50.2/24
```

- 直连时两端网卡通常需要手工 `ip link set up`；
- 如果直连无法 link up，可以接一个小交换机或现有路由器的 LAN 口；
- 该链路只用于实验，不要与默认路由/管理网混用。

## 4. 安装与准备

两台主机都执行：

```bash
sudo apt update
sudo apt install -y rdma-core ibverbs-utils perftest ethtool iproute2
```

配置静态地址（以 host-a 为例）：

```bash
sudo ip addr add 192.168.50.1/24 dev eth0
sudo ip link set dev eth0 up
ip -br addr show dev eth0
```

host-b 使用 `192.168.50.2/24`。先确认：

```bash
ping -c 3 192.168.50.2
```

如果这里不通，先解决二层/IP 配置，不要继续加载 Soft-RoCE。

可选：在两端尝试 jumbo frame：

```bash
sudo ip link set dev eth0 mtu 4200
```

只有确认网卡和中间设备都支持时才能两端同时设置，并在结果表中记录 MTU；否则保持 1500。

## 5. 加载 Soft-RoCE

```bash
chmod +x setup-soft-roce.sh run-server.sh run-client.sh collect-evidence.sh
sudo ./setup-soft-roce.sh eth0 rxe0
```

内部执行的关键步骤：

```text
modprobe rdma_rxe
rdma link add rxe0 type rxe netdev eth0
```

验证：

```bash
rdma link show
ibv_devices
```

预期：

- `rdma link show` 中存在 `rxe0`，并绑定到 `eth0`；
- `ibv_devices` 列出 `rxe0`；
- `ibstat` 可能显示与硬件 HCA 不同的字段，以 `rdma link` 和 `ibv_devices` 为准。

## 6. 运行 `ib_write_bw`

服务端（host-b）：

```bash
./run-server.sh rxe0 65536 30
```

客户端（host-a）：

```bash
./run-client.sh 192.168.50.2 rxe0 65536 30
```

说明：

- 服务端先启动，客户端随后启动；
- `-s` 是消息大小，`-D` 是持续时间，`--report_gbits` 输出 Gbit/s；
- 记录完整终端输出，不要只截取最高一行；
- 结果受 CPU 频率、后台程序、电源模式影响，测试前关闭不相关程序。

## 7. 测试矩阵

| 轮次 | 消息大小 | 持续时间 | QPs | 重复 |
|---|---:|---:|---:|---:|
| 1 | 64 B | 10 s | 1 | 3 |
| 2 | 1 KiB | 10 s | 1 | 3 |
| 3 | 4 KiB | 10 s | 1 | 3 |
| 4 | 64 KiB | 10 s | 1 | 3 |
| 5 | 1 MiB | 10 s | 1 | 3 |

每轮记录：

- 吞吐（Gb/s）
- 平均/最大时延（如工具输出）
- 重传/错误（如工具输出）
- 主机 CPU 负载
- 原始日志路径

把结果填入 `results/soft-roce-results.template.csv`；至少保留每次的原始输出。

## 8. 预期观察

- 1GbE 链路下，大消息的吞吐通常会被链路速率限制，不可能长期超过 1Gb/s；
- 小消息更容易受 CPU、中断和软件栈影响；
- Soft-RoCE 的 CPU 占用通常高于硬件 RoCE；
- 同一台机器上跑 Windows/VMware 会引入噪声，裸机结果更可信；
- **不会出现硬件 PFC pause 帧、ECN 标记、CNP 或 `rx_discards` 这类硬件计数器**。

不要把“1GbE Soft-RoCE 的吞吐”写成“RoCE 25G 性能”；这不是一个量级，也不是同一种数据面。

## 9. 证据采集

每次测试前后：

```bash
./collect-evidence.sh eth0 rxe0
```

建议同时保存：

```bash
rdma link show
ethtool -S eth0
ethtool -i eth0
ip -s link show dev eth0
uname -a
```

注意：

- `ethtool -S` 在普通网卡上显示的是普通 NIC 统计，不是 Mellanox 的 `rx_pause`/`rx_discards` 硬件队列统计；
- 报告里要区分“普通网卡统计”和“RoCE 硬件计数器”。

## 10. 常见故障

| 现象 | 优先检查 | 处理 |
|---|---|---|
| `rdma link add` 失败 | 接口是否存在/UP，`rdma_rxe` 是否加载 | 先 `ip link`，再 `modprobe rdma_rxe` |
| `ibv_devices` 没有 `rxe0` | 绑定是否成功 | `rdma link show`，重新执行 setup |
| 服务端启动后客户端连不上 | IP、防火墙、接口绑定 | 先 ping，再检查 `ss -lunp`/防火墙 |
| 吞吐远低于 1Gb/s | CPU、后台程序、消息大小、MTU | 关闭无关程序，固定 CPU 频率，记录环境 |
| 重启后 rxe0 消失 | 没有持久化配置 | 这是临时模块/设备；需要 systemd 或每次手动加载（本实验不自动改启动项） |
| 两端 MTU 不一致 | 是否只改了一端 | 保持两端一致并记录 |

## 11. 与真实无损实验的对应关系

| Soft-RoCE 实验 | 升级到硬件 C 档后 |
|---|---|
| `rxe0` | `mlx5_0`（ConnectX-4/5） |
| 直连 1GbE | 直连 25G 基线 / 经 10G DCB 交换机的 2:1 incast |
| `ib_write_bw` | 同一工具，增加 QPs、消息大小、重复次数 |
| 普通 NIC 计数器 | `ethtool -S`/`mlxlink` 的 PFC/ECN 计数器 + 交换机计数器 |
| 无 pause/ECN | PFC on/off、ECN 阈值、pause duration、CNP、重传 |

硬件到位后，不需要重写整个项目：把设备名换掉，把 `results/pfc-ecn-hardware-results.template.csv` 填上，模型结果退到附录作为“实验前的假设”。

## 12. 面试时必须说清的三句话

1. “Soft-RoCE 是软件 RoCE，能验证工具链和基本性能，但没有硬件 PFC/ECN。”
2. “真实无损实验需要物理 RoCE 网卡、PFC/ECN 交换机和 2:1 incast 拓扑。”
3. “PFC/ECN 仿真是我用来理解机制的，不是实测；硬件到位后我会用同样的字段重新测。”

