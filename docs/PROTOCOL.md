# 进程与交换协议

调度器为每个实例建立新工作目录和随机 job ID；LKH 与神经进程均以此目录为工作目录。原生程序只读取相对 ASCII 文件名，所以项目和输出目录可以包含中文及空格。每个文件先完整写入临时文件，再原子替换：Python 使用 `os.replace`；Windows 原生程序使用 `MoveFileExA`，Linux 使用 `rename`。

协议文本：

```text
TSPPK1 TOUR <n> <seq> <count=n> <job_id>
<0-based permutation of n cities>
END
```

`EDGES` 的 count 是边数，后续每行两个 0-based 城市编号。边数不超过 4n。接收端核对协议版本、类型、实例 ID、节点数、递增序号、条目数、范围、完整结尾；路线还必须为完整排列。旧版本、不同实例、半文件和非法排列被忽略。

| 文件 | 写入方 | 读取方 | 内容 |
|---|---|---|---|
| `candidates.msg` | 神经进程 | LKH | PPO GNN 评分最高的稀疏候选边 |
| `proposal.msg` | 神经进程 | LKH、调度器 | 基于当前路线提出的完整候选路线 |
| `native_best.msg` | LKH | 调度器 | 原生搜索当前找到的浮点较好路线 |
| `incumbent.msg` | 调度器 | 神经进程 | 按原始坐标精确重算后的全局最好路线 |
| `stop.flag` | 调度器 | 两个工作进程 | 停止请求 |

这些是“最新完整消息”单槽信箱，而非无界队列。LKH 忙于一轮搜索时，过时提案会被新提案替换；不让 CPU 排队处理陈旧路线。序号跳跃是正常行为。

LKH 在 `ChooseInitialTour` 后、`LinKernighan` 前接收候选边；保留传统候选，每个节点最多新增 4 条学习候选。完整提案在一轮 LK 结束且路线结构已归一化之后，交由原生 IPT 合并函数处理。不会在 k-opt 修改指针的中途改写节点关系。全程保留同一个 LKH PID 和搜索上下文。

神经进程先用已有 NeuFACO PPO GNN 计算一次固定坐标图的启发分数。后续不重复计算同一个 GNN：根据调度器最新路线，在 GPU 上按学习分数采样边，计算路线相关的 2-opt 收益并生成完整路线。每 20 个循环允许一个非改善但合法的多样性提案，由 LKH 合并筛选；调度器只接受原始浮点目标严格改善的路线。这是工程组合，不宣称为 NeuFACO 原论文算法或已验证更强的方法。

可以通过 `--neural-mode candidates` / `proposals` / `both` 做消融。`--no-neural` 保留同样原生内核和计时，作为传统对照。

`native_events.jsonl` 记录开始、候选导入、提案合并和发布。结合主事件中的 PID、`native_launches=1`，可以检验“深度集成”是否发生，而不只看到两个进程同时存在。
