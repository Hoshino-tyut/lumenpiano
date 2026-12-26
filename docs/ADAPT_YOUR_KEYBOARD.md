# 为拾光琴适配 RGB 键盘

先在「设置 → 音频与硬件 → 灯光与提示」切换到「OpenRGB 通用」。如果 OpenRGB 已能逐键点亮你的键盘，可以直接用它练习。

## 复制适配提示词

1. 连接键盘，点击同一分组中的「适配我的键盘（复制 AI 提示词）」。
2. 提示会显示检测到的 USB HID 设备数。展开「预览或手动复制提示词」检查内容。如果剪贴板不可用，文本会自动选中，按 Ctrl+C 复制。
3. 用 Claude Code、Cursor、Codex 或 Antigravity 打开 [LumenPiano 仓库](https://github.com/Hoshino-tyut/lumenpiano)的本地副本，粘贴提示词。若有多个候选设备，补充键盘型号和连接方式。

枚举在本地完成，只读取设备描述，不写入设备，也不会自动发送给 AI。清单保留厂商、产品、VID、PID、用途页和接口号，排除序列号与设备路径。按 VID、PID 和用途页去重后，同一键盘可能仍有多行，也可能包含鼠标等外设。计数为 0 时仍可复制提示词并手动补充型号。

## 灯光后端契约

参考 [lights.py](../lights.py) 的 `Lights`、[openrgb_lights.py](../openrgb_lights.py) 的 `OpenRgbLights` 及 [app_web.py](../app_web.py) 的 `WebBridge`。在根目录创建 `brand_lights.py`，把 brand 换成品牌名。

| 接口 | 行为 |
| --- | --- |
| 无参构造、`status` | 构造后即可读取中文状态字符串。连接失败、设备占用或依赖缺失时，钢琴仍可演奏。 |
| `start()` | 启动后台工作线程，将设备 I/O 留在线程内。 |
| `target` | 可读写属性。更新通过赋值完成，桥接层不调用 `update()`。线程安全地保存最新帧，首次赋值发生在启动前。 |
| `animate(key, *, wrong=False)` | 触发按键动画，支持错键闪烁。 |
| `clear_animations()` | 重置曲目或切换常亮时清除动画。 |
| `stop()`、`join(timeout=0.8)` | 通知线程退出并唤醒等待，在线程退出时释放设备。支持限时等待。 |

`WebBridge._sync()` 会写入两种元组。

```python
backend.target = (now, upcoming, wrong, default, held, left, right, palette)
backend.target = ("", "", "", (85, 95, 115))  # 日常常亮
```

`now`、`upcoming`、`wrong` 是当前、预告和错键的大写字母串，空串表示无键。自由演奏时 `now` 是按住的键。`held` 是本步已按中的键元组。`left`、`right` 是按物理键区划分的字母串，使用 `palette` 中的左右手 RGB 三元组。`default` 是背景 RGB，各通道范围为 0–255。

在 `app_web.py` 中向 `LIGHT_BACKEND_LABELS` 添加标识和显示名，更新 `_connect()` 的实例选择、`set_light_backend()` 的校验提示及 `cycle_light_backend()` 的轮换顺序。保留 T88 和 OpenRGB，验证开灯切换时旧线程退出且常亮状态保留。

## GitHub PR 清单

- [ ] 注明型号、连接方式、协议来源、可选依赖和 MIT 许可兼容性。只对已确认的灯控接口发送临时灯效，不写固件或持久配置。
- [ ] 在 `test_brand_lights.py` 模拟 HID 或 SDK，验证 A–Z 映射、配色、常亮、动画、断连和资源释放。在 `test_web_bridge.py` 覆盖后端切换。
- [ ] 运行 `python -m unittest`，确保自动测试不访问真实键盘。单独记录真机测试结果和未验证项。
- [ ] 从独立分支向上游提交 PR，附使用步骤和测试结果，移除本机设备清单及私有数据。
