# 依赖选择依据

核对日期：2026-12-11。

- [PyTorch 官方安装说明](https://pytorch.org/get-started/locally/)：Windows 与 CUDA 安装入口。
- [PyTorch 2.7 官方公告](https://pytorch.org/blog/pytorch-2-7/)：Blackwell 支持与 CUDA 12.8 wheel。实际迁移固定使用 2.9.1+cu128，不声称它是最新版本。
- [PyTorch 官方 CUDA 12.8 wheel 索引](https://download.pytorch.org/whl/cu128/torch/)：已核对 `torch-2.9.1+cu128-cp313-cp313-win_amd64.whl` 存在。
- [NVIDIA GPU 计算能力表](https://developer.nvidia.com/cuda/gpus)：RTX 5060 系列列于 Blackwell 设备。目标笔记本的具体设备和算子支持仍由环境自检实测。

本地没有 NVIDIA GPU，也没有 Windows 运行环境。不能用交叉编译或官方 wheel 存在代替目标机执行验证。
