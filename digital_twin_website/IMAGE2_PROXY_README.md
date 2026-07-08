# image2 中转站调用

本项目里的 `image2_proxy_generate.ps1` 会继续调用你本地安装的 `image2` / `gpt-image-2` CLI，但把请求改为走中转站。

用法示例：

```powershell
cd C:\Users\kalun\Desktop\AGV_Digital_Twin_Website
.\image2_proxy_generate.ps1 `
  -ApiKey "你的中转站key" `
  -BaseUrl "https://你的中转站域名/v1" `
  -Prompt "AGV 数字孪生系统，橙黑色小车底盘和机械臂，俯视工厂地图，工业控制大屏风格，无水印，无文字" `
  -Out "C:\Users\kalun\Desktop\AGV_Digital_Twin_Website\assets\agv-command-visual.png" `
  -Quality high
```

注意：

- `BaseUrl` 通常要带 `/v1`，例如 `https://example.com/v1`。
- 不要把 key 写进代码仓库或长期保存到文件里。
- 如果中转站不支持 `gpt-image-2`，需要在中转站后台确认模型映射名称。
