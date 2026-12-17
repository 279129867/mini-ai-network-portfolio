# 03 · 控制面验收清单

> 标签：**执行清单**。以下检查必须在你的 Containerlab/cEOS 环境中逐项执行并保存输出；本仓库只做了 YAML/引用静态检查，**没有**代替你声称 cEOS 已通过验收。

## 0. 环境与证据

开始前记录：

- [ ] Containerlab 版本、Docker 版本；
- [ ] cEOS 镜像版本（例如 `ceos:4.32.2F`）；
- [ ] 宿主机 CPU/内存/负载；
- [ ] 是否使用 `spine-leaf.clab.yml` 的原始配置；
- [ ] 证据保存目录（建议 `results/network/<date>/`）。

证据保存方式建议：

```bash
mkdir -p results/network/$(date -u +%Y%m%dT%H%M%SZ)
```

每条命令的输出都保存到文件中；不要只截一张“已经 ping 通”的图。

## 1. 拓扑启动

```bash
cd lab/containerlab
sudo containerlab deploy -t spine-leaf.clab.yml
containerlab inspect -t spine-leaf.clab.yml
```

- [ ] 6 个节点全部 Running；
- [ ] spine1/spine2/leaf1/leaf2 的 cEOS 管理会话可登录；
- [ ] host1/host2 的 `eth1` 存在；
- [ ] 没有节点因内存不足反复重启。

## 2. Underlay（OSPF）

在 leaf1 和 leaf2 上执行：

```text
show ip ospf neighbor
show ip route
show ip route 10.255.0.1
show ip route 10.255.0.2
```

- [ ] leaf1 看到两个 OSPF FULL 邻居（spine1、spine2）；
- [ ] leaf2 看到两个 OSPF FULL 邻居；
- [ ] leaf1 到 10.255.0.2 有两条等价路径；
- [ ] leaf2 到 10.255.0.1 有两条等价路径；
- [ ] Spine 也能看到 Leaf 的 Loopback0/VTEP Loopback1。

如果 OSPF 没起来，先检查：

- 物理链路的 `eth1/eth2` 是否对应到 `Ethernet1/Ethernet2`；
- 接口是否 `no switchport`；
- OSPF 的 `network` 是否覆盖 10.0.x.x 与 Loopback；
- 是否有 IP 地址冲突。

## 3. BGP EVPN 会话

在 leaf1 上：

```text
show bgp evpn summary
show bgp evpn
```

在 spine1 上：

```text
show bgp evpn summary
```

- [ ] leaf1 的两个 EVPN 邻居 Established；
- [ ] leaf2 的两个 EVPN 邻居 Established；
- [ ] spine1 与 spine2 的 EVPN 邻居 Established；
- [ ] spine1 的两个 leaf 邻居被标记为 route-reflector client；
- [ ] 本地 AS 为 65000，Router ID 与规划表一致。

如果会话卡在 Active/Prefix-limited：

- 先确认 Loopback0 互通（OSPF）；
- 确认 `update-source Loopback0`；
- 确认地址族 `evpn` 下已 `activate`；
- 确认没有 IPv4 unicast 的误配置导致地址族协商异常。

## 4. EVPN 路由

初始状态下，EVPN 可能只有本地的 route type 3/5 或为空，这是正常的；**MAC/IP 路由要到主机发流量后才会学习**。

先在 host1 上 ping host2：

```bash
docker exec -it clab-mini-ai-net-host1 ping -c 3 10.10.10.12
```

然后回到 leaf1：

```text
show bgp evpn route-type mac-ip
show vxlan address-table
show vxlan vni
```

- [ ] host1 能 ping 通 host2；
- [ ] leaf1/leaf2 的 `show vxlan vni` 都显示 VLAN 10 → VNI 10010；
- [ ] leaf1 看到 host2 的 MAC/IP 路由；
- [ ] leaf2 看到 host1 的 MAC/IP 路由；
- [ ] `show vxlan address-table` 看到远端 MAC 指向正确的 VTEP。

如果 ping 不通：

1. 先确认 underlay 和 BGP EVPN 会话；
2. 再确认两端的 VLAN 10 和 `vxlan vlan 10 vni 10010` 是否存在；
3. 再确认 `vxlan flood vtep` 指向对端 VTEP；
4. 再确认 host 容器 IP 是否真的配置在 `eth1` 上；
5. 最后看 `show vxlan address-table` 是否学到了远端 MAC。

不要一开始就改主机 IP 或加静态 ARP。

## 5. VXLAN 数据面

在 host1 上：

```bash
docker exec -it clab-mini-ai-net-host1 ping -c 5 10.10.10.12
docker exec -it clab-mini-ai-net-host1 ip -br addr
```

- [ ] 连续 5 个 ping 都成功；
- [ ] host1/host2 的 IP、掩码、接口正确；
- [ ] 没有误配默认网关；
- [ ] `ping` 期间在 leaf1 上能看到远端 MAC 学习。

高级可选项：

- [ ] 在 host1 上抓 VXLAN 流量（需要容器内 tcpdump 或宿主机抓包）；
- [ ] 在 leaf1 上验证 VNI 映射；
- [ ] 记录 BGP EVPN 的 MAC/IP 路由条目。

这仍然是**控制面/连通性**验收，不是性能验收。

## 6. 故障注入

每次只改一个变量：

### 6.1 单条上联 down

在 leaf1 上关闭到 spine1 的链路：

```text
interface Ethernet1
   shutdown
```

- [ ] OSPF 邻居数量减少；
- [ ] 到 VTEP 的剩余路由仍可用；
- [ ] host1 仍能 ping 通 host2；
- [ ] 恢复后 OSPF/BGP 重新收敛。

### 6.2 Spine 故障

```bash
sudo containerlab stop -t spine-leaf.clab.yml --node spine1
```

- [ ] leaf1/leaf2 各自到另一台 Spine 的会话仍在；
- [ ] EVPN 路由不中断（取决于收敛时间）；
- [ ] 恢复 Spine 后会话恢复。

### 6.3 Leaf 故障

```bash
sudo containerlab stop -t spine-leaf.clab.yml --node leaf2
```

- [ ] host1 到 host2 的 ping 中断；
- [ ] leaf1 撤销 host2 的 EVPN MAC/IP 路由；
- [ ] host1 仍然可以访问 underlay 中仍存在的 Loopback（用于确认不是 leaf1 全挂）。

## 7. MLAG 概念验收

```bash
cd lab/containerlab
sudo containerlab deploy -t mlag/mlag.clab.yml
docker exec -it clab-mini-ai-mlag-leaf-a Cli -c "show mlag"
docker exec -it clab-mini-ai-mlag-leaf-a Cli -c "show port-channel summary"
docker exec -it clab-mini-ai-mlag-leaf-a Cli -c "show vlan 4094"
```

- [ ] 两台设备的 MLAG 状态为 active；
- [ ] peer-link port-channel 是 up；
- [ ] peer-link 的 LACP 成员存在；
- [ ] VLAN 4094 的 SVI 地址正确；
- [ ] 关闭 peer-link 后，能观察到 MLAG 进入故障保护状态（这是预期风险演示，不是成功状态）。

本实验没有接入双归主机；因此不要声称“主机双归已验收”。主机双归需要额外的 host-facing port-channel、LACP bond 和故障切换测试。

## 8. 运维工具验收

在仓库根目录：

```bash
python -m unittest discover -s tests -v
python -m netops demo
```

- [ ] 单元测试全部通过；
- [ ] `reports/demo/index.md` 存在；
- [ ] 每个 demo 报告顶部有 **DEMO FIXTURE DATA** 标识；
- [ ] 配置备份报告能显示新增/删除行；
- [ ] 端口巡检报告能显示温度/光功率/速率异常；
- [ ] RoCE 告警报告能显示两次采样的 delta。

真实设备模式需要 `netmiko`/`paramiko`、`config/netops.example.json` 的副本和环境变量密码。没有真实设备前，不要把 demo 结果当生产巡检结果。

## 9. 安全与收尾

- [ ] 没有把真实密码/密钥写进仓库；
- [ ] 没有把生产配置原样带出（脱敏）；
- [ ] 实验结束后销毁容器，释放宿主机资源；
- [ ] 保存了本次证据目录和命令输出；
- [ ] 如果改了拓扑/配置，同步更新 LLD、IP 表和本清单。

销毁命令：

```bash
sudo containerlab destroy -t spine-leaf.clab.yml
sudo containerlab destroy -t mlag/mlag.clab.yml
```

## 10. 验收记录表

| 项目 | 结果 | 证据路径 | 备注 |
|---|---|---|---|
| 拓扑启动 |  |  |  |
| OSPF |  |  |  |
| BGP EVPN 会话 |  |  |  |
| EVPN MAC/IP |  |  |  |
| host1↔host2 |  |  |  |
| 单链路故障 |  |  |  |
| Spine 故障 |  |  |  |
| Leaf 故障 |  |  |  |
| MLAG |  |  |  |
| 自动化脚本 |  |  |  |

