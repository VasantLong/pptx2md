# 步骤 6 对照脚手架（docling / MinerU / marker）

样本：`~/tmp/course-docs/bench/manifest.json` 的 234 张唯一图（第一章 + 第二章 网络营销-1），
输入预处理统一 RGBA/LA/P → 白底 PNG（与步骤 4 alpha 修正、步骤 5 VL 臂口径一致）。

## 实际运行配方（2026-12-24 已跑完）

- 统一 CPU 环境（外层 `CUDA_VISIBLE_DEVICES=`；pytorch 走 CPU wheel index，省掉 ~3GB CUDA 依赖，避免顶满 73G 宿主盘）：
  `uv run --index https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match --python 3.11 …`
- docling（2.159.2）：`uv run --with docling --with onnxruntime … run_arm.py docling`
  - 必须补 `onnxruntime`：否则 rapidocr 落到 pytorch engine，`torch.load(weights_only=True)` 在自带旧 .pth 上直接报 `UnpicklingError`，5/5 图全失败。
  - 默认 PDF pipeline 的 OCR 就是 RapidOCR（PP-OCRv4）；模型权重进 `HF_HOME=step6/hf-cache`。
- MinerU（4.4.6，PyPI 最新已是「文档中心」形态：`mineru parse/scan/server` + 本地服务，旧 `mineru -p -o -b pipeline` 参数不存在，也没有 `[core]` extra）。
  - 直接走库 API：`MinerUParser(tier='flash').parse(path).markdown()`（ONNX 后端，CPU 官方档；standard/advanced 才需 torch/VLM）。`run_arm.py` 的 `run_mineru` 已改为该路径。
  - `mineru` 版本号无 `__version__`，meta 里记 unknown。不要在多进程 spawn 的顶层直接调 `MinerUParser`（spawn 会重导主模块 → render worker `ConnectionResetError`），脚本必须 `if __name__ == '__main__'`。
  - 输出 markdown 会把整页图片内嵌为 `![](data:image/webp;base64,...)`（69–200KB/图），分析时需剥掉。
- marker（marker-pdf 最新 2.x）：`run_arm.py marker` 已固定 `--mode fast`（Indra ONNX 内处理）。
  - 默认 `auto` 在这台机子上会尝试 `docker run --gpus device=0 vllm/vllm-openai` 起 Surya VLM server（会卡住/拉 10GB 镜像），CPU 对照必须显式 `--mode fast`。
  - `HF_HUB_DISABLE_XET=1` 避免 xet 下载在代理下卡死（首次 smoke 卡在 2.7KB config 后）。
  - 模型（Indra ONNX）首次加载 ~50s，之后就快了：234 图 65.7s（2 workers，3.56 doc/s）。

## 结果与产物

- 结果：`report_step6.md` / `report_step6.json`（`analyze_step6.py` 汇总 rapidocr_alpha / paddleocr_vl18 / docling / mineru / marker 五臂；新增「无正文图数」「vs qwen 差异率(含空=1)」两行，qwen-text 交集 n=57 图）。
- 原始逐图：`out/{docling,mineru,marker}.json`；marker 原始产物 `raw_marker/<sha>/<sha>.md`。
- 结论摘要见 `report_step6.md` 末尾「结论」节：三臂均不替换 v4 管线，MinerU 4 flash 在课件截图上因 image/chart 块不 OCR 不可用。

## 清理

- `trash-put ~/tmp/course-docs/step6/hf-cache`（616M）可清；`~/.cache/uv` 现有 8G（多为中断的 CUDA torch 轮次 + 三套临时 env），可 `uv cache prune` 回收。
