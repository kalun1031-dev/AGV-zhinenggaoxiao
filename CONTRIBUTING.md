# 贡献指南

感谢改进本项目。优先接受能够缩小“代码、硬件行为与实验结论”之间距离的贡献。

## 开始之前

1. 先搜索现有 Issue；
2. 涉及协议、机械结构或大模型文件的改动，先开 Issue 描述兼容性影响；
3. 不提交密码、私钥、WiFi 凭据、API key、个人视频或未经授权的数据；
4. 不直接提交 TensorRT `.engine`，应提交生成脚本、源 ONNX 和环境记录。

## 开发流程

```bash
git checkout -b feature/<short-name>
python scripts/repo_quality_check.py
python -m py_compile nano_workspace/nano_agent.py nano_workspace/voice_agent.py nano_workspace/trt_yolo_server.py
```

提交应保持主题单一，说明：

- 改动的系统层级；
- 使用的硬件与软件版本；
- 是否改变串口/API/语音协议；
- 如何验证以及原始日志位置；
- 对真实机器人有什么安全影响。

## 硬件改动证据

涉及底盘、机械臂、跟随或语音的 PR，至少提供：

- commit hash 和环境变量；
- 串口稳定路径，不只写 `/dev/ttyUSB0`；
- 测试步骤和成功/失败次数；
- 急停和速度限制说明；
- 必要时提供脱敏视频或日志。

## 文档与实验

- 性能数字必须链接原始 CSV/日志和实验协议；
- 区分推理 FPS、摄像头 FPS 和 UI 刷新率；
- 区分活跃实现、历史资产和规划功能；
- 模型变更必须更新 `docs/MODEL_AND_DATA_CARD.md` 和文件哈希；
- API/语音帧变更必须更新 `docs/API_PROTOCOL.md`。

## 大文件

GitHub 单文件上限为 100 MB。新增数据集、模型或 CAD 前先说明必要性与许可。优先使用可下载脚本、发布附件或 Git LFS，不要把生成缓存塞进主分支。

## 行为准则

参与者应尊重不同经验水平，聚焦可验证的技术事实，不进行骚扰、歧视或人身攻击。安全问题和潜在危险操作应被优先处理。
