# 课题六：不限方法求解全规模 TSP —— 测试数据示例说明

## 1. 本目录文件清单
- `topic6_sample_input.txt`：**正式测试输入样式示例**（6 个小中大规模实例：`n = 30, 80, 200, 600, 1500, 3000`；正式 PK 共 **20 题**，完整覆盖小规模 `<100`、中规模 `100–1000` 与大规模 `1000–10000`！）
- `topic6_sample_output.txt`：标准批量行输出示例（`.txt` 格式）
- `topic6_sample_output.jsonl`：**强烈推荐**的流式防超时输出示例（`.jsonl` 格式）
- `topic6_sample_with_answer.txt`：含 `output ...` 的参考最优解文件（仅用于赛前对照 Gap）

## 2. 输入与输出格式预览

**教师测试输入（`topic6_sample_input.txt`，每行 1 个实例，无 `output` 字段）**：
```text
0.582914 0.173490 0.904112 0.662308 ... (共 2n 个 [0,1] 浮点坐标，单行最多可达 20000 个浮点数即 n=10000)
```
> **大规模工程提醒**：
> - 正式 PK 含最高 `n = 10000` 的大规模实例且总时限为 **600 秒**（包含启动、加载、读取、求解、写出）；
> - 强烈建议使用 **`.jsonl` 流式写入**策略：先对全部 20 题快速输出高质量可行解保底并 `flush()`，再利用剩余时间对大中规模题目迭代优化并不断追加更短解，防止超时前无输出。

**程序批量输出（二选一）**：
- **格式 A（`.txt`）**：每行 `p1 p2 ... pn p1`（1-based 编号，首尾闭合，共 $n+1$ 个整数）；
- **格式 B（`.jsonl`，强烈推荐）**：每行 `{"instance_id": 1, "tour": [1, ..., 1]}`，写入后立即 `flush()`，评测自动取每个实例超时前**最优合法路径**。

## 3. 统一命令行与赛前自检命令（在示例包根目录运行）
```bash
# 1. 限时运行本组程序并对照参考最优解计算分规模 Gap
python3 评测脚本与代码模板/eval_tsp_pk.py \
    --run-cmd "python3 solve_tsp.py --input {input} --output {output} --time_limit 600" \
    --input 课题6_TSP不限方法求解/topic6_sample_input.txt \
    --reference 课题6_TSP不限方法求解/topic6_sample_with_answer.txt \
    --run-output my_t6_out.jsonl --timeout 600

# 2. 单独检查输出路径合法性
python3 评测脚本与代码模板/eval_tsp_pk.py --check-only \
    --input 课题6_TSP不限方法求解/topic6_sample_input.txt \
    --submissions my_team=my_t6_out.jsonl
```
