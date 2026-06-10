# Windows 显示器刷新率定时切换工具

`refresh_rate_switcher.py` 可按指定次数和时间间隔给指定显示器切换刷新率。脚本使用 Windows `EnumDisplaySettingsW` / `ChangeDisplaySettingsExW` API，因此只支持 Windows。

## 使用方法

```powershell
# 1. 列出显示器
python .\refresh_rate_switcher.py --list-displays

# 2. 查看某个显示器支持的模式
python .\refresh_rate_switcher.py --display 1 --list-modes

# 3. 每 10 秒在 60Hz 和 144Hz 之间切换，共切换 6 次
python .\refresh_rate_switcher.py --display 1 --rates 60,144 --interval 10 --count 6

# 4. 只验证与打印计划，不真正切换
python .\refresh_rate_switcher.py --display 1 --rates 60,144 --interval 10 --count 6 --dry-run

# 5. 写入系统显示设置
python .\refresh_rate_switcher.py --display 1 --rates 60,144 --interval 10 --count 6 --persist
```

## 参数说明

- `--display`：显示器序号或设备名，例如 `1` 或 `\\.\DISPLAY2`。
- `--rates`：刷新率序列，逗号分隔，例如 `60,144,60`。
- `--interval`：每次切换后的等待秒数，默认 `5`。
- `--count`：总切换次数，默认 `2`。
- `--dry-run`：验证显示模式并打印计划，不执行切换。
- `--persist`：写入系统显示设置；默认只对当前会话生效。

## 注意事项

- 目标刷新率必须被当前分辨率和色深支持。可先运行 `--list-modes` 查看。
- 切换失败时通常是显示器、线材、显卡驱动或当前分辨率不支持该刷新率。
- 多显示器环境中建议先用 `--list-displays` 确认目标显示器。
