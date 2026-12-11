# 课题六课程报告初稿 v1

主文件：[可编辑 Word](课题六课程报告_初稿_v1.docx)。文字源文件：[report.md](report.md)。方法代码基线：`1562cc9f6fae95e6b224342fb84194c3c99f647e`。

正文约11,303个汉字，满足5,000—20,000字范围；包括6张图、5张表、2个原生Word公式、12条原生脚注。统计定义见[word_count.json](word_count.json)，Word的“字数”统计规则可能略有不同。本地渲染共27页，已逐页检查。Word可以用导航窗格按章节定位。

## 内容与证据

报告包含问题建模、相关工作、数据预处理、PPO训练、神经启发与LKH异步集成、Windows部署、实验结果、局限与后续计划。实测数据取自本项目已有记录，本次写作未新跑训练或性能测试。

| 图表 | 数据或说明来源 |
|---|---|
| 图1 系统结构 | 当前Python调度器、神经工作进程、原生LKH桥接实现 |
| 图2 示例分布 | 仓库 `examples/topic6_sample_input.txt` |
| 图3 训练验证曲线 | `data/training_validation.json`；64条采样路线最短值的16例均值 |
| 图4 历史算法比较 | `data/historical_analysis.json`、`historical_runs.json` |
| 图5 路线对比 | 仓库 `verification/course_output.jsonl` 中的实际提交 |
| 图6 提交过程 | `data/course_batch_summary.json` 中的事件时间与长度 |
| 表1—4 | `data/`快照及仓库`verification/`记录 |
| 表5 | 待本人确认的成员贡献模板 |

`data/evidence_manifest.json`记录证据快照的SHA-256。`data/training_script.py`是训练调用方式的存档，依赖此前的NeuFACO研究环境，并非可直接在当前部署环境运行的独立训练入口。图表有PNG和SVG两个版本，便于报告和答辩使用。

## 当前边界

- 以教师样例说明为接口依据：20题共享600秒总预算。历史实验的每实例600秒、整数EUC_2D计分独立呈现，不能与正式批量浮点结果混算。
- 教师六题35秒联调与一万点压力测试均来自Linux CPU。Windows可执行文件已经交叉编译，RTX 5060 Laptop 8GB上的实测与正式600秒消融尚待补齐。
- 给定参考路线不是全部已证明最优；负参考差距未改写为最优性证明或PK排名。
- 封面的课程信息、姓名学号及末尾成员贡献留空待填。现阶段保留局限性，后续以真实日志更新。

## 修改和重建

优先修改`report.md`再重建DOCX；直接在Word中修改不会反向更新Markdown。生成器仅处理本稿使用的Markdown子集，两条数学公式由脚本中的OMML函数生成；更改公式时需同步修改该函数。

在独立的报告环境中安装生成依赖，避免改动求解器环境：

```powershell
py -3.13 -m venv .venv-report
.\.venv-report\Scripts\python.exe -m pip install -r report\draft_v1\requirements-report.txt
.\.venv-report\Scripts\python.exe report\draft_v1\scripts\build_docx.py
```

重新绘图时运行：

```powershell
.\.venv-report\Scripts\python.exe report\draft_v1\scripts\make_figures.py
.\.venv-report\Scripts\python.exe report\draft_v1\scripts\build_docx.py
```

绘图依赖中文字体，自动选择Noto Sans CJK SC、微软雅黑、黑体或宋体；也可设置`TSP_REPORT_FONT`为字体文件完整路径。DOCX正文使用Times New Roman与Noto Serif CJK SC，缺失时Word会替换字体，分页可能改变。重新生成或修改后需再次检查公式、分页、图表与脚注。

报告依赖只用于文档生成，运行求解器不需要安装。仓库已保存完整DOCX与图表，可以直接打开。PDF仅作为内部渲染检查文件，未纳入交付仓库。
