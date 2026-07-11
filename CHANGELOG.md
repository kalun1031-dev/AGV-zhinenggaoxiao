# 变更记录

本项目采用面向里程碑的版本记录。日期使用 `YYYY-MM-DD`。

## [Unreleased]

### Added

- 整车、Jetson/机械臂硬件、实时操控台、机械臂预设工具和数字孪生系统的真实项目图片。
- 三个真实演示视频的 GitHub 友好压缩版和封面。

### Planned

- 提交可审计的 Jetson Nano benchmark 原始 CSV；
- 为 REST API 增加认证和命令超时；
- 增加仿真回归测试与硬件在环测试。

## [0.1.0] - 2026-07-11

### Added

- 论文级中英双语 README 和真实运行截图；
- 系统架构、复现、API/协议、模型数据卡和实验协议；
- `CITATION.cff`、贡献指南、安全策略与 Issue/PR 模板；
- 仓库质量检查和 GitHub Actions。

### Corrected

- 明确当前 ONNX 输出为 `[1,25200,85]`，对应 80 类 COCO；
- 移除无法追溯原始日志的性能结论；
- 移除带水印和含错误标签的概念配图。

[Unreleased]: https://github.com/kalun1031-dev/AGV-zhinenggaoxiao/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/kalun1031-dev/AGV-zhinenggaoxiao/releases/tag/v0.1.0
