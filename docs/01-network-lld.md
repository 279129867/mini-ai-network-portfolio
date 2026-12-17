# 01 · 网络层 LLD：Spine-Leaf、EVPN/VXLAN 与 MLAG 概念

> 标签：**参考配置**。本文件描述的控制面拓扑由 Arista cEOS 模拟；它不代表已经完成真实硬件验收，也不包含 PFC/ECN 数据面性能结论。

## 1. 范围

本设计覆盖一个小型智算网络的控制面基线：

- 2 台 Spine、2 台 Leaf；
- 每台 Leaf 有双上联到两台 Spine；
- OSPF 作为 underlay，iBGP EVPN 作为 overlay 控制面；
- 两台 Leaf 作为 VXLAN VTEP，提供 VLAN 10 / 20 的二层扩展；
- 另外提供一个独立的 MLAG peer-link 概念实验，验证双机链路聚合状态；
- 两份 Linux 主机作为业务端点，用于验证 VLAN 10 跨 Leaf 互通。

不在本设计范围内：

- 真实 PFC/ECN、队列阈值、交换机缓存和 incast 性能；
- L3 VNI / 对称 IRB 的完整生产配置（作为扩展项列出）；
- 物理 Spine-Leaf 硬件验收；
- 与现网 BGP/OSPF 的对接。

## 2. 设计目标与约束

| 目标 | 设计选择 | 原因 |
|---|---|---|
| 小规模可验证 | 2 Spine + 2 Leaf | 16GB 主机也能跑，拓扑足够体现 ECMP、RR、MLAG 概念 |
| underlay 简单可控 | OSPF area 0 + /31 | 先排除 underlay 故障，再查 EVPN；适合教学和复盘 |
| overlay 用 BGP | iBGP AS 65000；Spine 做 RR | 覆盖 BGP EVPN、路由反射、EVPN NLRI，且比 eBGP underlay 配置少 |
| 二层业务分段 | VLAN 10/20，VNI 10010/10020 | 展示 VLAN 到 VNI 的映射和 VXLAN 封装 |
| M-LAG 可单独验证 | 独立 MLAG 拓扑 | M-LAG 与 EVPN 同时配置会引入 anycast VTEP/peer-link 细节，先拆开讲清楚 |
| 配置可读 | 每个设备一个 startup-config，注释少量 | 面试时能逐行解释，不靠自动化脚本生成黑盒 |

### 2.1 为什么 underlay 用 OSPF，而 overlay 用 BGP

- OSPF 负责把 Loopback0、VTEP Loopback1 和点对点链路打通，收敛逻辑直观；
- BGP EVPN 负责 MAC/IP 路由的发布与导入，是智算/数据中心 VXLAN 的常见控制面；
- 如果直接把 underlay 也做成 eBGP，需要额外处理 AS 规划、ECMP 和 route reflector 的组合，容易掩盖 EVPN 本身的问题；
- 生产环境可以换成 eBGP underlay；本实验的 EVPN 设计思想不变。这个取舍要在面试验证时主动说明。

## 3. 逻辑拓扑

```mermaid
graph TB
    spine1["spine1<br/>Loopback0 2.2.2.2<br/>EVPN RR"]
    spine2["spine2<br/>Loopback0 3.3.3.3<br/>EVPN RR"]
    leaf1["leaf1<br/>VTEP 10.255.0.1<br/>AS 65000"]
    leaf2["leaf2<br/>VTEP 10.255.0.2<br/>AS 65000"]
    host1["host1<br/>10.10.10.11/24<br/>VLAN 10"]
    host2["host2<br/>10.10.10.12/24<br/>VLAN 10"]

    spine1 ---|"10.0.1.0/31"| leaf1
    spine2 ---|"10.0.2.0/31"| leaf1
    spine1 ---|"10.0.3.0/31"| leaf2
    spine2 ---|"10.0.4.0/31"| leaf2
    leaf1 ---|"access VLAN 10"| host1
    leaf2 ---|"access VLAN 10"| host2
```

物理链路与接口的完整对应关系见 `docs/02-ip-plan.md`。

## 4. 设备角色

| 设备 | 角色 | Router ID / Loopback0 | VTEP Loopback1 | BGP 角色 |
|---|---|---|---|---|
| spine1 | underlay 骨干、EVPN RR | 2.2.2.2/32 | 无 | RR，反射 leaf1/leaf2 的 EVPN 路由 |
| spine2 | underlay 骨干、EVPN RR | 3.3.3.3/32 | 无 | RR，反射 leaf1/leaf2 的 EVPN 路由 |
| leaf1 | VTEP、接入 host1 | 1.1.1.1/32 | 10.255.0.1/32 | RR client |
| leaf2 | VTEP、接入 host2 | 4.4.4.4/32 | 10.255.0.2/32 | RR client |
| host1 | 业务端点 | 10.10.10.11/24 | 无 | 无 |
| host2 | 业务端点 | 10.10.10.12/24 | 无 | 无 |

## 5. Underlay

### 5.1 OSPF

- 所有设备在 AS 65000 之外不运行动态路由，只做本地实验；
- OSPF area 0，所有点对点链路配置 `ip ospf network point-to-point`；
- 每台设备的 Loopback0 和 VTEP Loopback1 用 `network ... area 0.0.0.0` 注入；
- 目标：每台 Leaf 都能通过两条等价路径到达另一台 Leaf 的 Loopback0 和 VTEP Loopback1。

验证命令：

```text
show ip ospf neighbor
show ip route
show ip route 10.255.0.2
```

预期：每台 Leaf 看到两个 OSPF FULL 邻居；到远端 VTEP 的路由有两条等价下一跳（分别经 spine1、spine2）。

### 5.2 为什么不使用 BGP 做 underlay

本实验的 BGP 只用于 EVPN。这样可以先确认：

1. OSPF 邻居是否 FULL；
2. 两端 Loopback 是否可达；
3. BGP EVPN 会话是否 Established；
4. EVPN 路由是否导入。

如果 underlay 也用 BGP，一旦主机不通，排查面会同时包含两套 BGP 会话，不符合“先隔离变量”的调试原则。

## 6. Overlay：BGP EVPN

### 6.1 BGP 参数

| 项目 | 值 |
|---|---|
| BGP AS | 65000 |
| 会话类型 | iBGP |
| 会话地址 | Loopback0 |
| 地址族 | EVPN |
| RR | spine1、spine2 |
| RR client | leaf1、leaf2 |
| RR 之间 | spine1 与 spine2 建立 iBGP EVPN 会话 |

### 6.2 会话矩阵

| 设备 | 邻居 | 说明 |
|---|---|---|
| leaf1 | 2.2.2.2、3.3.3.3 | 学习 EVPN 路由 |
| leaf2 | 2.2.2.2、3.3.3.3 | 学习 EVPN 路由 |
| spine1 | 1.1.1.1、4.4.4.4、3.3.3.3 | 两个 client + 另一台 RR |
| spine2 | 1.1.1.1、4.4.4.4、2.2.2.2 | 两个 client + 另一台 RR |

注意：本实验禁用了默认 IPv4 unicast 地址族，避免把 underlay 路由错误地发布到 BGP。OSPF 负责 IPv4 可达性，BGP 只承载 EVPN。

### 6.3 EVPN 服务

采用 VLAN-based 服务接口，先做二层 VNI：

| VLAN | 名称 | VNI | EVPN RD / RT |
|---:|---|---:|---|
| 10 | COMPUTE | 10010 | 65000:10 |
| 20 | STORAGE | 10020 | 65000:20 |

配置要点：

- Leaf 上 `interface Vxlan1` 指定 `vxlan source-interface Loopback1`；
- `vxlan vlan 10 vni 10010`、`vxlan vlan 20 vni 10020`；
- `router bgp` 下为每个 VLAN 配置 RD、route-target 和 `redistribute learned`；
- `vxlan flood vtep` 指向远端 VTEP，用于初始 BUM/ARP 的 head-end replication；
- 主机侧端口是 access VLAN 10。

### 6.4 为什么先做 L2 VNI

- 这个阶段的验收目标是“VXLAN 能不能把同一 VLAN 跨 Leaf 扩展”，不需要 L3 路由；
- L2 VNI 的故障域更容易定位：underlay → BGP EVPN → VXLAN → 主机 ARP；
- L3 VNI 会引入 VRF、SVI、router MAC、symmetric IRB，适合作为下一步扩展，而不是第一版就混在一起。

扩展生产设计时才需要进一步考虑：

- 每个租户/业务一个 VRF，L3 VNI；
- 分布式 anycast gateway；
- MLAG + EVPN 场景下的 anycast VTEP、peer-link 和双活转发；
- 路由目标、BGP 收敛、ARP 抑制和 MAC 迁移。

## 7. MLAG 概念验证

MLAG 的用途是让两台 Leaf 在接入侧呈现为一个逻辑设备，主机通过 LACP 双归到两台 Leaf，提高链路/设备冗余。

### 7.1 独立小实验

`lab/containerlab/mlag/mlag.clab.yml` 只保留两台 Leaf，中间一条 peer-link：

```text
leaf-a  Ethernet1  <---- peer-link ---->  Ethernet1  leaf-b
        Vlan4094 10.255.255.1/30                Vlan4094 10.255.255.2/30
```

配置要点：

- VLAN 4094 作为 MLAG peer-link 专用 VLAN；
- 物理口 `Ethernet1` 用 LACP `channel-group 4094 mode active` 加入 `Port-Channel4094`；
- `Port-Channel4094` 作为 peer-link，`mlag configuration` 指向它；
- 每台设备在 `Vlan4094` 上配置同网段地址，作为 MLAG 控制通信；
- 验收命令：`show mlag` 应为 active，`show port-channel summary` 应看到 peer-link 的 LACP 成员。

### 7.2 生产接入侧的概念配置

在真实双归主机场景中，两台 Leaf 还会增加类似下面的 host-facing MLAG port-channel（本仓库的 MLAG 小实验没有接入主机，因此不把它写成已验收）：

```text
interface Port-Channel10
   switchport mode trunk
   switchport trunk allowed vlan 10
   mlag 10
!
interface Ethernet2
   description host-a
   channel-group 10 mode active
```

两台 Leaf 上的 `Port-Channel10` 都配置 `mlag 10`，主机侧把两条链路做 LACP bond。生产设计还要确认：

- peer-link 带宽和故障时的双活转发限制；
- MLAG 与 EVPN anycast VTEP 的配合；
- 单 Leaf 故障时主机的 hash 行为和收敛时间；
- peer-link 故障时的隔离策略（避免双主）。

### 7.3 为什么把 MLAG 和 EVPN 拆成两个实验

MLAG + EVPN 的组合是生产重点，但对第一版来说会同时引入：

- MLAG peer-link 的控制/数据转发；
- 双 VTEP 的 anycast/单活选择；
- EVPN 的 MAC 路由、ARP 和 anycast gateway；
- 故障场景下的双主和黑洞风险。

先把 MLAG 的 peer-link 机制单独跑通，再在 EVPN 拓扑里单独验证 L2 VNI，面试时能分别解释两个问题，而不是把“能 ping 通”当成全部。

## 8. 故障场景与预期行为

| 场景 | 预期 | 验证方式 |
|---|---|---|
| leaf1 到 spine1 的链路 down | OSPF 收敛到 spine2；EVPN 会话经 spine2 仍可用 | 关 leaf1 eth1，观察 OSPF/BGP、再 ping host2 |
| spine1 整机 down | leaf 的两个 BGP 邻居中一个断开；EVPN 路由仍经 spine2 学习 | containerlab stop spine1，查 EVPN 路由 |
| leaf2 整机 down | host2 不可达；leaf1 的 EVPN 路由应撤销 host2 的 MAC/IP | stop leaf2，查 leaf1 EVPN 表 |
| leaf1–spine 双链路全断 | leaf1 隔离；host1 无法跨 Leaf 通信 | 在 leaf1 上关闭两个上联 |
| MLAG peer-link down | MLAG 进入故障保护状态，需按设计限制双主转发 | 在 MLAG 小实验中关闭 peer-link，查 `show mlag` |
| 主机网关/ARP 不存在 | 纯 L2 VNI 下主机同网段应通过 VXLAN 泛洪学习，不能依赖三层网关 | host1 ping host2，查 `show vxlan address-table` |

## 9. 安全与运维考虑

本实验拓扑没有实现生产级安全控制，但交付文档要明确后续要求：

- 管理面与业务面分离，管理口放独立 OOB 网络；
- SSH 只允许密钥登录，禁用密码和 Telnet；
- 只给自动化账号读权限，配置推送走独立变更流程；
- 配置备份、日志和告警保留时间；
- 变更前备份、变更后 diff、验收后再关闭变更窗口；
- 链路层安全（BPDU guard、port-security）按接入规范补充。

## 10. 容量与性能说明

- 本设计的容器拓扑只验证控制面和连通性，**不代表**任何吞吐、时延、PFC 或 ECN 性能；
- cEOS 的 CPU/内存资源、宿主机调度都会影响控制面收敛，不能作为硬件转发性能依据；
- 主机容器只有一张 veth，不能替代真实 10G/25G 网卡和 ToR 交换机；
- 真正的无损网络实验必须按 `docs/05-pfc-ecn-simulation.md` 的“硬件验证计划”执行。

## 11. 部署与验收

部署命令见 `lab/containerlab/README.md`；验收步骤和预期输出见 `docs/03-acceptance-checklist.md`。

最小验收顺序：

1. `show ip ospf neighbor` 全 FULL；
2. `show bgp evpn summary` 会话 Established；
3. `show bgp evpn route-type mac-ip` 看到远端 MAC/IP；
4. `show vxlan vni` 看到 VLAN→VNI 映射；
5. `show vxlan address-table` 看到远端 MAC；
6. host1 能 ping host2；
7. MLAG 实验 `show mlag` 为 active。

## 12. 后续扩展

- eBGP underlay 版本：把 OSPF 替换为 leaf-spine eBGP，保留 EVPN 会话设计；
- L3 VNI：增加 VRF、SVI、anycast gateway，验证跨子网 VXLAN 路由；
- ACL/QoS：在 Leaf 上验证管理面保护、流量分类和队列策略；
- 自动化：把 `netops` 的配置备份/差异工具接到 cEOS 或真实交换机，形成“变更前备份 → 变更后 diff → 验收”闭环；
- 硬件替换：把 cEOS 控制面与真实硬件 RoCE 数据面分开验收，避免用模拟数据替代真实数据。

