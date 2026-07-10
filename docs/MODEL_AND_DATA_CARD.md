# 模型与数据卡

## 1. 活跃模型

运行代码默认引用以下历史文件名：

```text
nano_workspace/models/robocom_v2_best.pt
nano_workspace/models/robocom_v2_best.onnx
```

文件名不能代表模型类别。直接读取 ONNX 图得到：

| 属性 | 值 |
|---|---|
| 模型族 | YOLOv5n 风格检测模型 |
| 输入 | `images: float32[1,3,640,640]` |
| 输出 | `output0: float32[1,25200,85]` |
| 类别数 | 80 |
| 类别文件 | `nano_workspace/models/coco.names` |
| ONNX 大小 | 3,981,910 bytes |
| PT 大小 | 4,062,133 bytes |
| ONNX SHA-256 | `04f0e55c26f58d17145b36045780fe1250d5bd2187543e11568e5141d05b3262` |
| PT SHA-256 | `4f180cf23ba0717ada0badd6c685026d73d48f184d00fc159c2641284b2ac0a3` |

输出最后一维 85 = 4 个框参数 + 1 个 objectness + 80 个类别概率。因此旧文档中的“9 类、输出 14”不适用于当前模型文件。

## 2. 预期用途

- 常见家庭/室内物品检测；
- 人员检测框驱动的视觉伺服跟随；
- 非人物品名称到离线语音播报 ID 的映射；
- 机器人 UI 演示和系统集成测试。

不建议用于安全关键避障、人员身份识别、医疗判断或无监督公共空间部署。

## 3. 推理配置

`trt_yolo_server.py` 默认：

| 参数 | 默认值 |
|---|---:|
| 输入尺寸 | 640 |
| 置信度阈值 | 0.25 |
| IoU 阈值 | 0.45 |
| 最大检测数 | 20 |
| NMS | 按类别执行 |
| engine 精度 | 目标平台支持时 FP16 |

TensorRT engine 不进入仓库。必须在目标 Jetson 上由 `build_robocom_trt.py` 从 ONNX 构建，并记录 TensorRT 版本和 engine 哈希。

## 4. 输出语义

检测结果包含英文名、中文显示名、粗粒度分组、置信度、边界框和中心点。`voice_agent.py` 排除 `person` 后，把物品名映射到 CI1302 被动播报 ID。

粗粒度分组 `家电/水果/日用品` 是应用层启发式映射，不是模型训练标签，也不是学术分类体系。

## 5. 仓库内数据资产

仓库包含多个历史目录：

- `dataset_openimages_ruikang/`：OpenImages 派生的 YOLO 格式数据；
- `dataset_ruikang/`：历史训练数据；
- `yolo_dataset_raw/`：原始/中间数据；
- `.cache/openimages/`：类别和标注缓存；
- `runs/`：训练或检测输出。

这些目录用于追溯开发过程，不代表全部用于当前 COCO 模型训练。没有训练清单、随机种子、数据划分哈希和完整训练日志时，不能据此声称模型 mAP 或训练可复现。

## 6. 数据许可与隐私

- OpenImages 数据可能带有逐图像许可和署名要求；使用者需按原始元数据核验。
- 仓库顶层 Unlicense 只覆盖维护者有权授权的原创内容，不自动覆盖数据图片、预训练权重或厂商资料。
- 摄像头测试数据若包含人脸、家庭环境或个人物品，应在公开前匿名化并取得同意。

## 7. 已知限制

- 单目人员距离使用检测框高度做代理，受身高、姿态、遮挡和镜头焦距影响；
- COCO 标签不覆盖项目特定物品和精细类别；
- 小目标、逆光、运动模糊和遮挡会降低稳定性；
- 当前检测缓存是最新状态文件，不提供跨帧 ID 跟踪；
- UI 显示 FPS 可能是摄像头/刷新率，不等同于 TensorRT 纯推理 FPS。

## 8. 论文报告要求

报告性能时至少附上：commit、ONNX/engine 哈希、JetPack/TensorRT/CUDA 版本、功耗模式、时钟状态、输入来源、预热次数、样本量、置信度阈值和原始 CSV。建议遵循 [实验协议](EXPERIMENT_PROTOCOL.md)。
