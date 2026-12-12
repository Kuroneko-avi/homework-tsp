# TSP PK：异步神经提案与 LKH 深度集成

本目录是可独立迁移的项目。CPU 从初始路线立即开始 LKH 搜索，神经进程在 GPU 上并行生成候选边和路线提案；LKH 在安全的搜索边界接收并合并，无需重启。正式入口已按新示例包改为 **20 题整批总计 600 秒**，先全题保底、再追加改进，包含初始化和写出。每实例独立计时入口仅保留用于实验。

**这次交付完成并行集成和迁移准备，不代表已经取得更小的 PK gap。** 当前使用此前训练的 NeuFACO PPO 权重；现已接入教师的6题示例，并完成35秒整批短跑；尚未进行新的训练、参数选择或目标机器600秒对比。PPO 是现有模型的来源，不再作为课题六的算法限制。

## Windows / RTX 5060 Laptop 8 GB

安装 GitHub CLI、Git 和 Python 3.13 x64 后，在 PowerShell 中克隆并运行：

```powershell
gh repo clone Kuroneko-avi/homework-tsp
cd homework-tsp
powershell -ExecutionPolicy Bypass -File .\setup_windows.ps1
powershell -ExecutionPolicy Bypass -File .\run_windows.ps1 -InputFile .\examples\topic6_sample_input.txt -OutputFile .\results\smoke.jsonl -Seconds 35
```

仓库直接包含源码、模型权重、Windows `.exe` 和教师示例输入；不需要 Git LFS、子模块或单独下载模型。私有仓库需先使用 `gh auth login` 登录有访问权限的账号。已有工作副本更新时执行 `git pull --ff-only`。

正式整批 600 秒运行及格式校验：

```powershell
powershell -ExecutionPolicy Bypass -File .\run_windows.ps1 -InputFile .\examples\topic6_sample_input.txt -OutputFile .\results\topic6_600.jsonl -Seconds 600
.\.venv\Scripts\python.exe scripts\check_submission.py --input .\examples\topic6_sample_input.txt --submission .\results\topic6_600.jsonl --report .\results\topic6_600_check.json
```

上面的执行策略设置只作用于当前启动的 PowerShell 进程。每次运行使用新的输出文件名；`results/`、`.venv/` 和构建缓存由 Git 忽略，`verification/` 保留已完成的测试证据。若使用 ZIP，解压后从安装命令开始即可。

前提是安装 Python 3.13 x64 和可用的 NVIDIA 驱动。安装脚本创建 `.venv`，安装 NumPy、SciPy 和 **PyTorch 2.9.1 + CUDA 12.8**，随后执行真实 GPU 模型算子与原生求解器自检。该版本的 Python 3.13 / Windows x64 CUDA wheel 已核对存在；只检测到显卡并不足以认为环境就绪。安装时需要联网，比赛运行不需要联网，也无需下载权重。

已附 `bin/tsp_lkh.exe`，因此通常不需要在目标机安装编译器。该二进制是在 Linux 上交叉编译的 Windows x64 程序，尚未在 Windows 实机执行。只依赖 KERNEL32.dll、msvcrt.dll；源代码和 CMake 构建入口完整保留。需要重新编译时，安装 CMake 与 Visual Studio C++ Build Tools 或 MinGW，再执行：

```powershell
.\setup_windows.ps1 -RebuildNative
```

CMake 中包含 MSVC 分支，但本次实际完成的是 GCC/Linux 与 MinGW/Windows 交叉编译，MSVC 编译尚未验证。优先使用随包 exe；目标机自检不通过时保留 `environment_check.json` 和日志。

GPU 默认限制 PyTorch allocator 使用约 70% 显存，给系统和其他 CUDA 开销留余量；这不是整个进程的严格显存上限。网络采用 O(nk) 稀疏图，k≤20，不创建全图注意力矩阵。当前只验证了 CPU 运行和一万点接口测试，尚无 RTX 5060 的性能/显存实测。

## 运行与对照

```powershell
# 整批总计 600 秒，GPU 与 LKH 并行
.\run_windows.ps1 -InputFile .\data\examples.txt -OutputFile .\results\hybrid.jsonl

# 同样原生内核的无神经对照
.\run_windows.ps1 -InputFile .\data\examples.txt -OutputFile .\results\lkh_only.jsonl -NoNeural

# 只测学习候选边，或只测路线提案
.\.venv\Scripts\python.exe solve_tsp.py --input .\data\examples.txt --output .\results\edges.jsonl --device cuda --neural-mode candidates
.\.venv\Scripts\python.exe solve_tsp.py --input .\data\examples.txt --output .\results\proposals.jsonl --device cuda --neural-mode proposals
```

正式入口 `solve_tsp.py` 支持 `--time_limit 600`、`--device cpu`、`--checkpoint 新权重路径`、`--seed`；输出为教师格式 JSONL，每条提交立即 flush。输出文件必须不存在，以免混入旧记录。实验入口 `run.py` 仍支持每实例 `--seconds` 和 `--reserve`。工作目录保存每例 `best.json`、`route.txt`、`summary.json`，以及输入、交换文件和原始日志。`native_launches=1`、`native_edges_imported`、`native_proposals_merged` 可检查深度集成确实发生。

Python 源码兼容目标 Python 3.13；当前运行验证使用 Linux Python 3.10，协议/数据单元测试另在 Python 3.12 通过。**Windows + Python 3.13 + CUDA 的完整验证由目标机安装脚本执行，目前不能声称已通过。**

## 当前实现

- **CPU 搜索持续运行**：保留原版 LKH 候选和搜索机制，周期性加入学习候选；在 LK 轮次结束后调用原生 IPT 合并神经提案。
- **神经工作进程独立运行**：纯 PyTorch 网络保留原 checkpoint 权重，不依赖 PyG、torch-scatter 或自定义 CUDA 扩展。静态启发只计算一次，后续按当前最好路线持续产生 2-opt 提案。
- **结果由调度器统一裁决**：检查完整哈密顿回路，按原始坐标浮点欧氏距离重新计分，原子写出更好结果。参考路线 `output ...` 从输入中剔除。
- **硬时限与故障退化**：正式批处理默认保留最多5秒总余量；每例内部也保留短暂清理时间。GPU 初始化、模型或工作进程失败时，LKH 继续搜索，已有合法结果保留，并显式记录错误、返回非零状态。
- **Windows 兼容**：无 taskset/fork/绝对路径依赖，子进程使用相对工作文件；Linux 与 Windows 原生计时都采用单调墙钟。

LKH 内部仍使用放大后的整数边权近似浮点目标；提交路线则始终按原始浮点距离比较。取整误差上界和限制见 [计分与计时说明](docs/METRIC_AND_TIMING.md)。不要将该近似描述为完全等价的浮点搜索。

## 验证与复现

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests\integration_check.py --device cuda --output .\results\integration
.\.venv\Scripts\python.exe tests\failure_check.py --output .\results\failure
.\.venv\Scripts\python.exe tests\bruteforce_check.py
```

本地验证记录见 [verification](verification/README.md)。短时测试用于证明接口、合法性、原生持续进程和截止行为，不作为 PK 性能结论。

教师示例已确认 6 题，节点数为30、80、200、600、1500、3000，坐标位于[0,1]。35秒联调的6题输出均合法，原始浮点长度不劣于包内参考路线；参考路线并非均为最优，不能据此宣称最优性。正式评测脚本在示例说明中被引用，但实际提供目录内未找到该文件，因此当前校验器是本地实现。

下一步在目标 Windows GPU 机器上比较：纯 LKH、只注入学习候选、只合并神经提案、两者同时启用，使用相同整批600秒预算。当前批调度是按规模平方根分配剩余时间、小题先行的初版启发式，尚未调优；每例的LKH保持单进程，实例切换时仍会重新加载神经工作进程。训练/验证/测试分离，参考路线仅用于事后核对。

[进程协议](docs/PROTOCOL.md) · [距离与计时](docs/METRIC_AND_TIMING.md) · [模型来源](models/provenance.json) · [原生源码来源](native/UPSTREAM.json)

LKH 来自 c4v4/LKH3，学术和非商业用途限制及原作者权利声明保留于 `native/LKH3/UPSTREAM_README.md`。本项目用于课程实验，不能据此认定第三方代码可任意商用。

教师样例联调命令：

```powershell
.\run_windows.ps1 -InputFile .\examples\topic6_sample_input.txt -OutputFile .\results\topic6.jsonl -Seconds 600
.\.venv\Scripts\python.exe scripts\check_submission.py --input .\examples\topic6_sample_input.txt --submission .\results\topic6.jsonl --report .\results\topic6_check.json
```

[教师课题六示例说明原文](docs/TEACHER_TOPIC6_README.md) · [示例数据检查](verification/sample_data_inspection.json) · [35秒联调检查](verification/course_sample_smoke.json)

## 课程报告初稿

[Word 初稿](report/draft_v1/课题六课程报告_初稿_v1.docx)与[Markdown 正文](report/draft_v1/report.md)已整理，正文约1.13万汉字，含6张图、5张表、原生公式和12条脚注。内容覆盖相关论文、数据预处理、PPO训练、异步LKH集成、Windows迁移、已有实测与后续消融计划。

图表由已保存实验记录生成。历史每实例600秒整数距离实验与正式整批600秒浮点评测单独说明；目标Windows GPU成绩、成员信息与贡献仍待补齐。[报告说明及重建方式](report/draft_v1/README.md)列出了图表来源和修改入口。

## LKH-3 延长运行验证（2026-12-12）

[完整对比报告](report/lkh_extended_20261212/report.md)已对照用户提供的RTX 5060截图：1500、3000点各两个种子、每次1800秒预算，其余四题每次600秒。Linux CPU纯LKH-3的六题最终长度与截图在六位小数上全部一致；四次大题长跑在600秒之后均无改善，两位小数成绩未变。实际搜索预留5秒退出，83条保存路线独立校验通过。该结果只说明当前配置在这些样例上没有额外时间收益，不是全局最优证明，也不能用于跨机器速度比较。初稿v1保留原版本，新增证据单列于本报告。

复现实验（每个大题两次30分钟，`--workers`控制并发；不代表正式批处理入口）：

```powershell
python scripts/benchmark_lkh_extended.py --input examples/topic6_sample_input.txt --output results/lkh_extended_new --seconds 1800 --small-seconds 600 --workers 2
```

实验保存逐次改进的完整路线和时间。分析脚本`analyze_lkh_extended.py`按原始坐标重算长度；报告中的`analysis.json`、`evidence/`、截图及转录一并保存。本机使用`--cpus 4,6,8,10,0,2`将独立搜索绑定不同P核，仍共享缓存和整机功耗。
