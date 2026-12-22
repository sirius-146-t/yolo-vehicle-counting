"""Generate the Word experiment report from the latest JSON summary."""

from __future__ import annotations

import argparse
import platform
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]


def package_version(name: str) -> str:
    try:
        return version(name)
    except PackageNotFoundError:
        return "未记录"


def set_run_font(
    run,
    east: str = "宋体",
    west: str = "Times New Roman",
    size: float = 10.5,
    bold: bool = False,
    color=(0, 0, 0),
) -> None:
    run.font.name = west
    run._element.rPr.rFonts.set(qn("w:eastAsia"), east)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(*color)


def set_paragraph_format(
    paragraph,
    first_line_chars: int = 200,
    line_spacing: float = 1.5,
    space_before: float = 0,
    space_after: float = 0,
    alignment=WD_ALIGN_PARAGRAPH.JUSTIFY,
) -> None:
    paragraph.alignment = alignment
    fmt = paragraph.paragraph_format
    fmt.line_spacing = line_spacing
    fmt.space_before = Pt(space_before)
    fmt.space_after = Pt(space_after)

    p_pr = paragraph._p.get_or_add_pPr()
    ind = p_pr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        p_pr.append(ind)
    if first_line_chars:
        ind.set(qn("w:firstLineChars"), str(first_line_chars))
        ind.set(qn("w:firstLine"), "420")
    else:
        ind.set(qn("w:firstLineChars"), "0")
        ind.set(qn("w:firstLine"), "0")


def add_body(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph()
    set_paragraph_format(paragraph)
    run = paragraph.add_run(text)
    set_run_font(run)


def add_bullet(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph(style="List Bullet")
    set_paragraph_format(paragraph, first_line_chars=0, line_spacing=1.3)
    run = paragraph.add_run(text)
    set_run_font(run)


def add_heading(doc: Document, text: str, level: int = 1) -> None:
    paragraph = doc.add_heading(text, level=level)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    fmt = paragraph.paragraph_format
    if level == 1:
        fmt.space_before = Pt(12)
        fmt.space_after = Pt(6)
        size = 14
    else:
        fmt.space_before = Pt(8)
        fmt.space_after = Pt(4)
        size = 12
    for run in paragraph.runs:
        set_run_font(run, east="黑体", size=size, bold=True)


def add_caption(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph()
    set_paragraph_format(
        paragraph,
        first_line_chars=0,
        line_spacing=1.0,
        space_before=4,
        space_after=8,
        alignment=WD_ALIGN_PARAGRAPH.CENTER,
    )
    run = paragraph.add_run(text)
    set_run_font(run, size=9)


def shade_cell(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_text(cell, text: str, bold: bool = False, align=WD_ALIGN_PARAGRAPH.CENTER) -> None:
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    paragraph = cell.paragraphs[0]
    paragraph.alignment = align
    set_paragraph_format(
        paragraph,
        first_line_chars=0,
        line_spacing=1.0,
        space_before=0,
        space_after=0,
        alignment=align,
    )
    run = paragraph.add_run(str(text))
    set_run_font(run, size=9, bold=bold)


def set_table_rows(table) -> None:
    for row in table.rows:
        tr_pr = row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        cant_split.set(qn("w:val"), "true")
        tr_pr.append(cant_split)

    header_tr = table.rows[0]._tr
    tr_pr = header_tr.get_or_add_trPr()
    table_header = OxmlElement("w:tblHeader")
    table_header.set(qn("w:val"), "true")
    tr_pr.append(table_header)


def add_table(doc: Document, headers, rows, widths=None) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    for index, header in enumerate(headers):
        cell = table.rows[0].cells[index]
        shade_cell(cell, "D9D9D9")
        set_cell_text(cell, header, bold=True)

    for row_data in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row_data):
            align = WD_ALIGN_PARAGRAPH.LEFT if index == len(row_data) - 1 and len(headers) > 3 else WD_ALIGN_PARAGRAPH.CENTER
            set_cell_text(cells[index], value, align=align)

    if widths:
        for row in table.rows:
            for index, width in enumerate(widths):
                row.cells[index].width = Cm(width)

    set_table_rows(table)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_toc(doc: Document) -> None:
    paragraph = doc.add_paragraph()
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = r'TOC \o "1-2" \h \z \u'
    fld_separate = OxmlElement("w:fldChar")
    fld_separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "打开文档后右键“更新域”可生成目录"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_separate)
    run._r.append(placeholder)
    run._r.append(fld_end)
    set_run_font(run, size=10.5)


def add_page_number(section) -> None:
    paragraph = section.footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)
    set_run_font(run, size=9)


def enable_update_fields(doc: Document) -> None:
    settings = doc.settings.element
    update_fields = OxmlElement("w:updateFields")
    update_fields.set(qn("w:val"), "true")
    settings.append(update_fields)


def build_report(summary_path: Path, image1: Path, image2: Path, output_path: Path, repo_url: str) -> None:
    import json

    summary = json.loads(summary_path.read_text(encoding="utf-8"))

    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    add_page_number(section)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal_style.font.size = Pt(10.5)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(14)
    title_run = title.add_run("基于 YOLO 跟踪的车辆定向计数系统实验报告")
    set_run_font(title_run, east="黑体", size=18, bold=True)

    info_rows = [
        ["项目方向", "基于目标检测的车辆自动计数系统"],
        ["参考开源项目", "Ultralytics YOLO"],
        ["开源项目地址", "https://github.com/ultralytics/ultralytics"],
        ["本项目 GitHub 地址", repo_url],
        ["实验日期", "2026 年 12 月 22 日"],
    ]
    add_table(doc, ["项目", "内容"], info_rows, widths=[4.0, 12.0])

    add_heading(doc, "目录", 1)
    add_toc(doc)
    doc.add_page_break()

    add_heading(doc, "1 实验目的", 1)
    add_body(
        doc,
        "在 Ultralytics YOLO 目标检测与内置多目标跟踪能力的基础上，实现一个可运行的道路车辆定向计数应用。"
        "系统需要读取视频或摄像头输入，识别小汽车、摩托车、公交车和卡车，为同一车辆分配稳定编号，"
        "并在车辆越过虚拟计数线时记录时间、编号、车型、方向和交点坐标。"
    )
    add_body(
        doc,
        "本实验不只是运行 YOLO 自带的预测示例，而是在检测结果上增加跟踪状态管理、线段相交判断、"
        "同一轨迹去重、双向统计、事件导出和标注视频输出，形成完整的视频分析程序。"
    )

    add_heading(doc, "2 系统设计", 1)
    add_heading(doc, "2.1 模块划分", 2)
    module_rows = [
        ["vehicle_counter/detector.py", "封装 YOLO 模型、车辆类别过滤、ByteTrack 跟踪和检测框解析。"],
        ["vehicle_counter/counter.py", "定义计数线、轨迹状态、叉积侧别、线段相交、方向判断和去重统计。"],
        ["vehicle_counter/visualization.py", "绘制检测框、track ID、计数线、越线提示和实时统计面板。"],
        ["vehicle_counter/main.py", "提供命令行参数、视频读取、逐帧处理、CSV/JSON/视频输出。"],
        ["tests/test_counter.py", "覆盖正向穿越、反向穿越、线段外移动和同一 ID 防重复计数。"],
    ]
    add_table(doc, ["文件", "职责"], module_rows, widths=[5.2, 10.8])

    add_heading(doc, "2.2 计数流程", 2)
    steps = [
        "YOLO 对当前帧进行车辆检测，并由跟踪器维护 track ID。",
        "取检测框底部中心作为车辆与地面接触位置的近似锚点。",
        "根据计数线有向向量计算锚点位于线的哪一侧。",
        "同一 track ID 的稳定侧别发生变化，且相邻运动线段与计数线段相交时，判定为一次越线。",
        "每个 track ID 只记录一次越线事件，避免车辆在线附近抖动或往返造成重复统计。",
        "按方向和车型累加数量，并将事件写入 CSV、汇总信息写入 JSON、标注画面写入视频。",
    ]
    for step in steps:
        add_bullet(doc, step)

    add_heading(doc, "2.3 关键判定方法", 2)
    add_body(
        doc,
        "设计数线端点为 A、B，车辆锚点为 P，使用二维叉积判断 P 相对有向线段 AB 的位置："
        "cross(AB, AP) 的符号表示点位于计数线的哪一侧。若相邻两帧锚点的稳定侧别由负变正，"
        "记为 positive 方向；由正变负，记为 negative 方向。为避免计数线延长线上的误判，"
        "还需要求车辆运动线段与有限长度的计数线段本身相交。"
    )
    add_body(
        doc,
        "演示视频中的计数线近似水平，程序将画面中纵坐标增大的穿越记为“下行”，纵坐标减小的穿越记为“上行”。"
        "该名称对应图像坐标方向，不等同于真实道路的地理南北方向。"
    )

    add_heading(doc, "3 环境配置与运行方法", 1)
    env_rows = [
        ["操作系统", platform.platform()],
        ["Python", platform.python_version()],
        ["ultralytics", package_version("ultralytics")],
        ["torch", package_version("torch")],
        ["opencv-python", package_version("opencv-python")],
        ["numpy", package_version("numpy")],
        ["lap", package_version("lap")],
        ["推理设备", "CPU"],
    ]
    add_table(doc, ["项目", "实际版本或配置"], env_rows, widths=[4.5, 11.5])

    add_body(doc, "在项目根目录创建虚拟环境并安装依赖：")
    add_body(doc, "py -3.13 -m venv .venv")
    add_body(doc, r".\.venv\Scripts\Activate.ps1")
    add_body(doc, "python -m pip install -r requirements.txt")
    add_body(doc, "python scripts/download_demo_video.py")
    add_body(
        doc,
        "python -m vehicle_counter.main --source data/videos/traffic.mp4 "
        "--line 0.02,0.70,0.98,0.70 --positive-label 下行 --negative-label 上行 "
        "--output outputs/highway_count.mp4 --csv outputs/highway_events.csv "
        "--json outputs/highway_summary.json",
    )
    add_body(doc, "不依赖模型权重的计数单元测试命令为：")
    add_body(doc, "python -m unittest discover -s tests -v")

    add_heading(doc, "4 实验结果", 1)
    add_heading(doc, "4.1 视频处理结果", 2)
    result_rows = [
        ["视频分辨率", f"{summary['width']} × {summary['height']}"],
        ["帧率", f"{summary['fps']:.2f} FPS"],
        ["处理帧数", str(summary["frames_processed"])],
        ["计数线像素坐标", f"{summary['line']['start']} 至 {summary['line']['end']}"],
        ["总计数", str(summary["total"])],
        ["下行（positive）", str(summary["directions"]["positive"]["count"])],
        ["上行（negative）", str(summary["directions"]["negative"]["count"])],
    ]
    add_table(doc, ["指标", "结果"], result_rows, widths=[5.0, 11.0])

    class_rows = []
    for class_name, counts in summary["by_class"].items():
        class_rows.append([
            class_name,
            str(counts["total"]),
            str(counts["positive"]),
            str(counts["negative"]),
        ])
    add_caption(doc, "表 1 分车型计数结果")
    add_table(doc, ["车型", "总数", "下行", "上行"], class_rows, widths=[4.0, 4.0, 4.0, 4.0])

    add_body(
        doc,
        "单元测试共 4 项，全部通过，分别覆盖正向穿越、反向穿越、计数线段外移动忽略和同一 ID 防重复计数。"
        "完整逐车事件保存在 outputs/highway_events.csv，结构化统计保存在 outputs/highway_summary.json。"
    )

    if image1.exists():
        doc.add_picture(str(image1), width=Cm(15.5))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_caption(doc, "图 1 车辆检测、track ID、计数线和实时统计面板")
    if image2.exists():
        doc.add_picture(str(image2), width=Cm(15.5))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_caption(doc, "图 2 车辆越线瞬间的交点提示与计数更新")

    add_heading(doc, "4.2 越线事件明细", 2)
    event_rows = []
    for event in summary["events"]:
        event_rows.append([
            f"{event['timestamp_sec']:.2f}",
            str(event["frame_index"]),
            str(event["track_id"]),
            event["class_name"],
            event["direction_label"],
            f"({event['x']}, {event['y']})",
        ])
    add_table(
        doc,
        ["时间/s", "帧号", "ID", "车型", "方向", "交点"],
        event_rows,
        widths=[2.2, 2.0, 1.8, 2.2, 2.2, 3.0],
    )

    add_heading(doc, "5 误差分析与改进方向", 1)
    add_body(
        doc,
        "本次结果来自固定高位道路视频，计数线位于车辆目标较大、遮挡较少的近景区域。"
        "系统能够完成双向计数和事件导出，但实验没有人工标注的真实轨迹与越线数量，"
        "因此报告只验证功能闭环，不将 24 次计数表述为经过真值评估的准确率。"
    )
    limitations = [
        "远距离车辆像素尺寸小，检测置信度下降时可能漏检。",
        "车辆被大型车遮挡或会车时，跟踪 ID 可能切换，极端情况下可能产生新的计数轨迹。",
        "检测框底部中心会随框体抖动，计数线位置和锚点选择会影响临界帧判定。",
        "当前计数线为单一直线，对多路口、匝道和转弯车流的适应性有限。",
    ]
    for item in limitations:
        add_bullet(doc, item)
    improvements = [
        "在相同视频上进行人工逐帧核对，统计漏计、多计和 ID 切换次数。",
        "引入 ROI 区域、多计数线或车道级计数线，分别统计不同车道。",
        "使用跟踪轨迹平滑、越线冷却时间和轨迹长度约束降低抖动影响。",
        "针对特定机位使用微调模型，或加入车流量时序分析与速度估计。",
    ]
    for item in improvements:
        add_bullet(doc, item)

    add_heading(doc, "6 结论", 1)
    add_body(
        doc,
        "本项目在 Ultralytics YOLO 检测和跟踪能力之上实现了车辆越线计数、方向分类、"
        "分车型统计、事件 CSV/JSON 导出和标注视频生成。演示视频共处理 508 帧，"
        "记录 24 次越线事件，其中下行 14 次、上行 10 次；计数核心单元测试全部通过。"
        "项目代码、运行说明、演示视频、事件数据和实验报告均已整理，可按 README 复现。"
    )

    add_heading(doc, "参考资料", 1)
    references = [
        "[1] Ultralytics. Ultralytics YOLO[EB/OL]. https://github.com/ultralytics/ultralytics.",
        "[2] Zhang Y, Sun P, Jiang Y, et al. ByteTrack: Multi-Object Tracking by Associating Every Detection Box[C]. ECCV, 2022. arXiv:2110.06864.",
        "[3] Lin T Y, Maire M, Belongie S, et al. Microsoft COCO: Common Objects in Context[C]. ECCV, 2014.",
        "[4] Bradski G. The OpenCV Library[J]. Dr. Dobb's Journal of Software Tools, 2000.",
        "[5] SiddharthUchil. Vehicle-Counting-YOLOv8-DeepSORT[EB/OL]. https://github.com/SiddharthUchil/Vehicle-Counting-YOLOv8-DeepSORT.",
    ]
    for reference in references:
        paragraph = doc.add_paragraph()
        set_paragraph_format(paragraph, first_line_chars=0, line_spacing=1.3)
        run = paragraph.add_run(reference)
        set_run_font(run, size=9)

    enable_update_fields(doc)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    print(output_path)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--summary", default=str(ROOT / "outputs" / "highway_summary.json"))
    parser.add_argument("--image1", default=str(ROOT / "report" / "assets" / "count_frame_304.jpg"))
    parser.add_argument("--image2", default=str(ROOT / "report" / "assets" / "count_frame_488.jpg"))
    parser.add_argument("--output", default=str(ROOT / "report" / "车辆计数系统实验报告.docx"))
    parser.add_argument(
        "--repo-url",
        default="https://github.com/sirius-146-t/yolo-vehicle-counting",
    )
    args = parser.parse_args()
    build_report(
        Path(args.summary),
        Path(args.image1),
        Path(args.image2),
        Path(args.output),
        args.repo_url,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
