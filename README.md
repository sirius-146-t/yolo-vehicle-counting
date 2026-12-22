# 基于 YOLO 的车辆定向计数系统

在 Ultralytics YOLO 目标检测与跟踪能力基础上扩展的道路车辆计数应用。系统可以读取本地视频、摄像头或视频流，对 `car`、`motorcycle`、`bus`、`truck` 进行检测和 ByteTrack 跟踪，并通过虚拟计数线统计两个行驶方向的车流量，同时输出标注视频、事件 CSV 和汇总 JSON。

## 功能特性

- 基于 YOLOv8 的车辆目标检测，支持置信度、IoU、设备和权重参数配置。
- 基于 ByteTrack 的多目标跟踪，使用 track ID 防止同一辆车重复计数。
- 支持任意两点组成的虚拟计数线，可配置归一化坐标或像素坐标。
- 使用目标底部中心点和相邻帧轨迹进行线段相交判断，支持双向计数。
- 实时绘制检测框、track ID、计数线、越线闪烁提示和统计面板。
- 输出带时间戳的越线事件 CSV、最终统计 JSON 和标注视频。
- 计数核心与 YOLO 模型解耦，包含无需下载模型即可运行的单元测试。

## 项目结构

```text
vehicle-counting-yolo/
├── vehicle_counter/
│   ├── __init__.py
│   ├── main.py            # 命令行入口和视频处理循环
│   ├── detector.py        # YOLO 检测与跟踪封装
│   ├── counter.py         # 虚拟线、轨迹判断和计数统计
│   └── visualization.py   # OpenCV 可视化
├── scripts/
│   └── download_demo_video.py
├── tests/
│   └── test_counter.py
├── data/videos/           # 演示视频目录
├── outputs/               # 标注视频、CSV、JSON 输出目录
├── requirements.txt
└── README.md
```

## 环境配置

建议使用 Python 3.10–3.13。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -r requirements.txt
```

如果需要运行测试或生成实验报告：

```powershell
pip install -r requirements-dev.txt
```

首次运行时，Ultralytics 会自动下载 `yolov8n.pt` 权重。也可以通过 `--weights` 指定自己的模型权重。

## 快速运行

下载公开演示视频：

```powershell
python scripts\download_demo_video.py
```

运行车辆计数：

```powershell
python -m vehicle_counter.main `
  --source data\videos\traffic.mp4 `
  --line 0.02,0.70,0.98,0.70 `
  --positive-label 下行 `
  --negative-label 上行 `
  --output outputs\highway_count.mp4 `
  --csv outputs\highway_events.csv `
  --json outputs\highway_summary.json
```

只处理前 300 帧，便于快速验证：

```powershell
python -m vehicle_counter.main `
  --source data\videos\traffic.mp4 `
  --line 0.02,0.70,0.98,0.70 `
  --max-frames 300 `
  --output outputs\demo_300.mp4
```

使用摄像头：

```powershell
python -m vehicle_counter.main --source 0 --display
```

## 计数线坐标

默认 `--line x1,y1,x2,y2` 使用相对于画面宽高的归一化坐标，取值范围为 `[0, 1]`。例如 `0.02,0.70,0.98,0.70` 表示一条位于画面高度 70% 处、横跨大部分道路的水平线。

如果使用像素坐标，添加 `--pixel-coordinates`：

```powershell
python -m vehicle_counter.main `
  --source data\videos\car-detection.mp4 `
  --line 26,504,1254,504 `
  --pixel-coordinates
```

计数点默认使用检测框底部中心（`bottom_center`），更接近车辆与地面的接触位置；也可以切换为检测框中心：

```powershell
--anchor center
```

## 本次演示结果

演示视频为 1280×720、30 FPS、共 508 帧。使用 `yolov8n.pt` 在 CPU 上运行，计数线位于归一化坐标 `0.02,0.70` 至 `0.98,0.70`，共记录 24 次越线：下行 14 次、上行 10 次；其中小汽车 21 辆、卡车 3 辆。4 项计数单元测试全部通过。

完整结果位于：

- `demo/highway_count.mp4`：标注演示视频
- `demo/highway_events.csv`：越线事件
- `demo/highway_summary.json`：汇总统计
- `report/车辆计数系统实验报告.docx`：实验报告

## 输出文件

运行结束后默认生成：

- `outputs/count_result.mp4`：带检测框、track ID、计数线和统计面板的结果视频。
- `outputs/events.csv`：每次越线事件，包括时间、帧号、track ID、车型、方向和交点坐标。
- `outputs/summary.json`：总计数、双向计数、分车型计数、视频信息和全部事件。

CSV 字段示例：

```csv
time_sec,frame_index,track_id,class_name,direction,direction_label,x,y
2.0,50,3,car,positive,down,412,372
```

## 核心判定逻辑

1. YOLO 对当前帧进行车辆检测，并由 ByteTrack 分配稳定的 track ID。
2. 每辆车取检测框底部中心作为计数锚点。
3. 根据计数线的有向叉积判断锚点位于线的哪一侧。
4. 当同一 track ID 的相邻稳定位置从线的一侧移动到另一侧，并且运动线段与计数线段相交时，判定为一次越线。
5. 每个 track ID 只计数一次，避免车辆在线附近抖动或重复往返造成重复统计。
6. 根据穿越前后的侧别变化区分 `positive` 和 `negative` 两个方向。

## 单元测试

计数几何逻辑不依赖模型权重，可直接运行：

```powershell
python -m unittest discover -s tests -v
```

测试覆盖正向穿越、反向穿越、计数线段外移动、同一 ID 防重复和统计摘要输出。

## 常见参数

| 参数 | 说明 |
| --- | --- |
| `--source` | 视频文件、摄像头编号、RTSP/HTTP 流地址 |
| `--weights` | YOLO 权重，默认 `yolov8n.pt` |
| `--line` | 计数线两个端点 |
| `--pixel-coordinates` | 使用像素坐标而非归一化坐标 |
| `--classes` | 计数类别，默认 `car,motorcycle,bus,truck` |
| `--conf` | 检测置信度阈值 |
| `--iou` | NMS IoU 阈值 |
| `--device` | `cpu`、`0` 等推理设备 |
| `--tracker` | 跟踪器配置，默认 `bytetrack.yaml` |
| `--max-frames` | 仅处理前 N 帧 |
| `--display` | 实时显示结果窗口 |
| `--no-video` | 不保存标注视频 |

## 与原开源项目的关系

本项目不是直接运行 Ultralytics 自带的 detect/predict 示例，而是在其 Python API 上完成了面向交通车流统计的应用层扩展：

- 将检测结果接入多目标跟踪状态；
- 增加可配置虚拟计数线和方向判定；
- 增加 track ID 去重、分车型统计和事件持久化；
- 增加面向演示的可视化面板、CSV/JSON 输出和命令行工具；
- 为计数几何模块补充单元测试。

原项目地址：<https://github.com/ultralytics/ultralytics>

演示视频来自公开 GitHub 仓库 `SiddharthUchil/Vehicle-Counting-YOLOv8-DeepSORT` 中的 `test.mp4`，仅用于课程学习和功能演示：

<https://github.com/SiddharthUchil/Vehicle-Counting-YOLOv8-DeepSORT>

## 说明

计数准确率受拍摄角度、遮挡、车辆速度、检测置信度、跟踪 ID 切换和计数线位置影响。计数线应尽量放置在车辆无明显遮挡、目标框稳定且车辆横向位移较小的区域。
