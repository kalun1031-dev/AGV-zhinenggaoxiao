# 实验协议

本文定义可用于论文、答辩和回归测试的最小实验规范。仓库不把缺少原始记录的历史数值当作已验证结果。

## 1. 通用元数据

每次实验创建独立目录，至少保存：

```text
experiments/<date>-<name>/
  environment.txt
  config.json
  raw.csv
  summary.md
  logs/
```

`environment.txt` 应包含：

```bash
git rev-parse HEAD
uname -a
cat /etc/nv_tegra_release
python3 --version
sha256sum models/robocom_v2_best.onnx models/robocom_v2_best.engine
```

同时人工记录 Jetson 功耗模式、时钟、散热、摄像头、分辨率、供电、串口映射和环境光照。

## 2. TensorRT 推理基准

### 目标

区分纯 engine 延迟、预处理、传输、后处理和端到端更新率。

### 方法

1. 固定输入源和 640x640 配置；
2. 预热至少 50 次；
3. 正式采样至少 500 次；
4. 使用单调时钟记录各阶段；
5. 同时记录温度、功耗模式和是否发生降频；
6. 报告 P50/P90/P99、均值、标准差和失败次数。

CSV 建议字段：

```text
sample_id,preprocess_ms,h2d_ms,infer_ms,d2h_ms,nms_ms,total_ms,detection_count,error
```

FPS 必须注明定义：`1000 / mean(total_ms)` 是串行理论吞吐，不等同 UI 刷新率。

## 3. 检测质量

若报告 mAP：

1. 固定且公开验证集清单；
2. 记录类别映射、阈值和 NMS 参数；
3. 报告 mAP@0.5 与 mAP@0.5:0.95；
4. 同时报告每类 AP、precision、recall；
5. 区分 COCO 预训练评估与项目场景评估。

没有验证集清单和预测原始文件时，不应只给单个 mAP 数字。

## 4. HTTP API 延迟

测试只读 `/api/status` 与无运动副作用的测试端点；运动接口必须在架空轮组条件下测试。

```bash
for i in $(seq 1 200); do
  curl -s -o /dev/null -w '%{time_total}\n' http://127.0.0.1:9090/api/status
done > api_status_seconds.csv
```

分别从 Nano 本机和 WiFi 主机测量，报告网络路径、P50/P90/P99 和超时率。

## 5. 语音命令评估

### 指标

- 唤醒成功率；
- 命令识别成功率；
- 误触发率；
- 从命令结束到 `last_action` 更新的延迟；
- 从命令结束到电机/播报实际响应的端到端延迟。

### 条件

至少覆盖安静、风扇噪声和电机运行三种场景；每个命令、每种场景不少于 20 次。记录说话距离、方向和说话人数量。

## 6. 人员跟随评估

单目跟随不宣称公制 3-5 米精度，除非完成标定。建议指标：

- 归一化中心误差：`abs(x_person - image_center) / image_width`；
- 检测框高度误差；
- 首次锁定时间；
- 失锁恢复时间；
- 方向反转/振荡次数；
- 急停触发次数。

测试轨迹至少包含静止、左右横移、靠近、远离、短时遮挡和离开画面。

## 7. 抓取流程评估

每个物品至少 20 次，记录：

```text
trial_id,object,initial_pose,detected,approach_ok,grasp_ok,lift_ok,deliver_ok,failure_mode,duration_s
```

成功率必须给出分母。失败类型建议分为检测、定位、碰撞、夹持、掉落、串口和超时。

## 8. 数字孪生一致性

数字孪生不是自动等价于物理真值。比较同一命令在虚拟状态和 `/api/status` 中的：

- 命令顺序；
- 目标关节/舵机值；
- 完成标志；
- 超时和错误传播；
- 示教程序步骤一致性。

## 9. 结果发布检查表

- [ ] commit hash 已记录；
- [ ] 模型与 engine 哈希已记录；
- [ ] 环境、阈值和硬件状态已记录；
- [ ] 原始 CSV 和日志可获得；
- [ ] 图表可由脚本从原始数据重新生成；
- [ ] 均值之外还报告分布与失败率；
- [ ] 未把 UI FPS 当成纯推理 FPS；
- [ ] 未把历史目录名当成模型类别定义；
- [ ] 人员与家庭场景数据已完成隐私处理。
