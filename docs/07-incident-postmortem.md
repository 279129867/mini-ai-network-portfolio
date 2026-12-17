# 07 · 故障复盘：EVPN VXLAN 主机互访失败

> **演练案例说明**：本复盘基于本仓库的 EVPN/VXLAN 参考拓扑构造，用于展示“现象 → 定位路径 → 根因 → 预防”的写法。它不是生产事故记录，数字和变更窗口均为演练场景，不应作为真实故障声明。

## 背景

- 环境：2 Spine + 2 Leaf，OSPF underlay + iBGP EVPN，VLAN 10/VNI 10010；
- 变更：leaf2 因实验需要重新加载配置；
- 影响：host1（leaf1 下）无法 ping 通 host2（leaf2 下）；
- 观察：leaf1 与 leaf2 的 BGP EVPN 会话仍然 Established，underlay Loopback 互达。

## 现象

变更后执行：

```text
host1# ping 10.10.10.12
```

结果：100% packet loss。  
同时：

```text
leaf1# show bgp evpn summary
```

显示两个 EVPN 邻居仍为 Established；leaf1 到远端 VTEP 的 OSPF 路由存在；host1 的 `Ethernet3` 为 connected，host2 侧链路也正常。

现象可以概括为：**“控制面邻居是通的，但业务二层不通；不是 underlay 全挂，也不是主机网卡 down。”**

## 定位路径

按“从下往上、每次只验证一层”的顺序排查：

### 1. 主机与接入层

```text
show interfaces status
```

- host1 在 leaf1 的 Ethernet3 上，状态 connected，VLAN 10；
- host2 在 leaf2 的 Ethernet3 上，状态 connected，VLAN 10；
- host 容器 `ip -br addr` 地址正确。

结论：物理/接入层不是首要嫌疑。

### 2. Underlay

```text
show ip ospf neighbor
show ip route 10.255.0.2
```

- leaf1 有两个 OSPF FULL 邻居；
- 到 leaf2 VTEP 10.255.0.2 有两条等价路径；
- 远端 Loopback0 可达。

结论：underlay 正常。

### 3. BGP EVPN 会话

```text
show bgp evpn summary
```

- leaf1 两个 EVPN 邻居 Established；
- leaf2 两个 EVPN 邻居 Established；
- 没有明显的 session flap。

结论：BGP 传输层正常，问题更可能在 EVPN 路由的导入/导出。

### 4. EVPN 路由与 MAC 学习

```text
show bgp evpn route-type mac-ip
show vxlan address-table
```

观察：

- leaf1 只有本地 host1 的 MAC/IP 路由；
- 没有 host2 的远端 MAC/IP 路由；
- `show vxlan address-table` 也没有远端 MAC；
- leaf2 同样看不到 host1 的远端路由。

这说明问题不是“VXLAN 封装丢包”，而是**远端 EVPN 路由没有被导入**。

### 5. 配置比对

```text
show running-config
```

重点看 leaf2 的 `router bgp 65000` 下的 VLAN 10 配置。发现：

```text
vlan 10
   rd 65000:10
   redistribute learned
```

对比 leaf1 和 golden 配置，缺少：

```text
   route-target both 65000:10
```

同时用配置备份/差异工具对比 leaf2 的变更前基线，也显示该行被删除。

## 根因

leaf2 在重新加载配置时，VLAN 10 的 EVPN 路由目标被遗漏。结果：

- BGP EVPN 会话仍然建立，但对端发来的 MAC/IP 路由无法按正确的 route-target 导入；
- leaf1 和 leaf2 都学不到对端主机的 MAC/IP；
- 即使 VXLAN 的 flood vtep 存在，也缺少 EVPN 的远端 MAC/IP 路由和对应的转发信息；
- 主机同网段互访失败，但 underlay/BGP 会话状态看起来“正常”。

**直接原因**：leaf2 配置缺失 `route-target both 65000:10`。  
**根本原因**：重建配置时依赖人工复制，缺少“模板化配置 + 变更前备份 + 变更后差异/验收”的闭环；复核只看了 BGP 会话是否 Established，没有检查 EVPN 路由是否真正导入。

## 修复

在 leaf2 的 VLAN 10 EVPN 配置中补回 route-target：

```text
router bgp 65000
   vlan 10
      rd 65000:10
      route-target both 65000:10
      redistribute learned
```

验证：

```text
show bgp evpn route-type mac-ip
show vxlan address-table
```

确认 leaf1/leaf2 都能看到远端 MAC/IP 后，再从 host1 执行：

```text
ping 10.10.10.12
```

恢复后保存命令输出，作为本次演练的证据。

## 预防

### 1. 配置模板化

- Leaf 的 EVPN VLAN 配置使用统一模板；
- route-target 必须由 VLAN/业务参数生成，不允许手工漏行；
- 模板变更要像代码一样评审和测试。

### 2. 变更前备份、变更后差异

```bash
python -m netops backup --config config/netops.json
```

- 变更前先抓一份 running-config；
- 变更后再抓一份，自动输出 unified diff；
- 重点检查 RD/RT、VNI、VLAN、BGP 邻居和 VXLAN 配置行；
- 配置备份报告要归档到本次变更单。

### 3. 验收从“会话 Established”升级为“路由已导入”

把这些检查加入验收清单：

```text
show bgp evpn summary
show bgp evpn route-type mac-ip
show vxlan vni
show vxlan address-table
```

会话 Established 只说明 BGP TCP/能力协商正常，不说明 EVPN 路由可用。

### 4. 自动化预检

- 用配置差异工具检查关键行是否存在；
- 用 golden config/unit test 验证模板生成的 route-target；
- 条件允许时，在实验环境先做主机 ping + EVPN 路由检查，再进生产窗口。

### 5. 监控与告警

- 监控 BGP EVPN 会话状态；
- 监控 EVPN MAC/IP 路由数量异常下降；
- 监控 VXLAN 远端 MAC 数量；
- 监控 leaf 的配置变更事件，和变更单关联。

### 6. 人员与流程

- 变更必须双人复核，复核清单包含“业务路由表检查”；
- 不在故障窗口内做无关配置清理；
- 变更后保留 10-15 分钟观察窗口；
- 故障复盘聚焦“为什么会漏过检查”，而不是只写“配置漏了一行”。

## 复盘结论

这次演练的教训不是“记得配 route-target”，而是：

> **BGP 会话 Up 不等于 EVPN 业务可用。验收必须检查路由是否导入、MAC 是否学习、主机是否真正互通。**

把配置备份/差异、EVPN 路由检查和主机互通验证连成闭环，才能把类似的“单行配置缺失”挡在变更窗口内。

## 行动项

| 行动项 | 负责人 | 截止时间 | 状态 |
|---|---|---|---|
| 把 EVPN VLAN 配置加入 golden template | 网络负责人 | 下次实验前 | 待办 |
| 配置备份/差异纳入每次配置变更 | 运维 | 立即 | 待办 |
| 验收清单增加 EVPN MAC/IP 路由检查 | 网络负责人 | 下次实验前 | 待办 |
| 增加 EVPN 路由数量监控 | 运维 | 后续 | 待办 |
| 复盘案例脱敏后归档 | 本人 | 已归档 | 完成 |

