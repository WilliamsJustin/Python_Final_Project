# -*- coding: utf-8 -*-
"""主程序：串联数据加载 -> 清洗 -> 建模 -> 分析 -> 结论 -> 导出全流程。

本模块只做编排，不写业务细节，每个阶段有 print 分隔，异常统一捕获。
"""

import os
import time

from utils import (
    load_raw_data, clean_data, build_objects,
    analyze_high_traffic_tags, analyze_slot_play,
    analyze_weekday_weekend, analyze_tag_slot_cross,
    generate_conclusion, export_json, export_report, export_csv,
    print_file_info,
)

DATA_PATH = "../源数据集/videos_raw.json"
OUT_DIR = "../输出结果"

HIGH_TRAFFIC_THRESHOLD = 100000


def build_report(results):
    """根据分析结果拼装文字报告。

    Args:
        results (dict): 分析结果汇总字典。

    Returns:
        str: 完整报告文本。
    """
    lines = []
    sep = "=" * 50
    lines.append(sep)
    lines.append("短视频流量特征分析报告")
    lines.append("生成时间：%s" % time.strftime("%Y-%m-%d %H:%M"))
    lines.append(sep)

    # 一、数据概览
    raw = results["raw_count"]
    clean = results["clean_count"]
    dirty = results["dirty_stats"]
    lines.append("一、数据概览")
    lines.append("  原始数据：%d 条" % raw)
    lines.append("  有效数据：%d 条" % clean)
    lines.append("  脏数据：%d 条（标题空 %d、播放异常 %d、时间错误 %d）" % (
        raw - clean, dirty["标题空"], dirty["播放异常"], dirty["时间错误"]))
    lines.append("")

    # 二、高流量视频话题特征
    high = results["high_traffic"]
    lines.append("二、高流量视频话题特征（阈值 >= %d）" % high["threshold"])
    lines.append("  高流量视频：%d 条" % high["high_video_count"])
    for i, t in enumerate(high["top_tags"][:5], 1):
        lines.append("  Top%d %s：高流量 %d 次，全体 %d 次，偏好度 %+.2f%%" % (
            i, t["tag"], t["high_count"], t["all_count"], t["preference_pct"]))
    lines.append("")

    # 三、发布时段与播放量
    lines.append("三、发布时段与播放量")
    for s in results["slot_play"]:
        lines.append("  %s：%d 条，平均 %.0f，中位数 %.0f，最高 %d" % (
            s["slot"], s["count"], s["avg_play"], s["median_play"], s["max_play"]))
    lines.append("")

    # 四、工作日 / 休息日差异
    ww = results["weekday_weekend"]
    lines.append("四、工作日 / 休息日差异")
    lines.append("  工作日：%d 条，平均 %.0f，点赞率 %.2f%%" % (
        ww["weekday"]["count"], ww["weekday"]["avg_play"], ww["weekday"]["like_rate"]))
    lines.append("  休息日：%d 条，平均 %.0f，点赞率 %.2f%%" % (
        ww["weekend"]["count"], ww["weekend"]["avg_play"], ww["weekend"]["like_rate"]))
    lines.append("")

    # 五、标签 × 时段交叉分析
    lines.append("五、标签 × 时段交叉分析（Top 5）")
    for c in results["tag_slot_cross"]:
        lines.append("  %s：平均 %.0f（%d 条）" % (c["combo"], c["avg_play"], c["count"]))
    lines.append("")

    # 六、结论与建议
    lines.append("六、结论与建议")
    for i, c in enumerate(results["conclusions"], 1):
        lines.append("  %d. %s" % (i, c))
    lines.append(sep)
    return "\n".join(lines)


def main():
    """主流程编排函数。"""
    print("=" * 50)
    print("短视频流量特征数据分析 开始")
    print("=" * 50)

    # 1. 加载
    print("\n[阶段 1] 数据加载")
    raw_list = load_raw_data(DATA_PATH)

    # 2. 清洗
    print("\n[阶段 2] 数据清洗")
    clean_list, dirty_stats = clean_data(raw_list)
    print("  清洗前：%d 条" % len(raw_list))
    print("  清洗后：%d 条" % len(clean_list))
    print("  脏数据统计：%s" % dirty_stats)

    # 3. 建模
    print("\n[阶段 3] 数据建模")
    videos = build_objects(clean_list)
    print("  构建实体对象：%d 个" % len(videos))
    hot_count = sum(1 for v in videos if getattr(v, "hot_level", None) == "爆款")
    print("  其中爆款视频（HotVideo 子类）：%d 个" % hot_count)

    # 4. 多维分析
    print("\n[阶段 4] 多维分析")
    high_traffic = analyze_high_traffic_tags(videos, HIGH_TRAFFIC_THRESHOLD)
    slot_play = analyze_slot_play(videos)
    weekday_weekend = analyze_weekday_weekend(videos)
    tag_slot_cross = analyze_tag_slot_cross(videos)

    results = {
        "raw_count": len(raw_list),
        "clean_count": len(clean_list),
        "dirty_stats": dirty_stats,
        "high_traffic": high_traffic,
        "slot_play": slot_play,
        "weekday_weekend": weekday_weekend,
        "tag_slot_cross": tag_slot_cross,
    }

    # 5. 生成结论
    print("\n[阶段 5] 生成结论")
    conclusions = generate_conclusion(results)
    results["conclusions"] = conclusions
    for i, c in enumerate(conclusions, 1):
        print("  %d. %s" % (i, c))

    # 6. 导出
    print("\n[阶段 6] 结果导出")
    clean_path = os.path.join(OUT_DIR, "clean_videos.json")
    analysis_path = os.path.join(OUT_DIR, "analysis_result.json")
    report_path = os.path.join(OUT_DIR, "report.txt")
    csv_path = os.path.join(OUT_DIR, "clean_videos.csv")

    export_json([v.to_dict() for v in videos], clean_path)
    export_json(results, analysis_path)
    report_text = build_report(results)
    export_report(report_text, report_path)
    export_csv(videos, csv_path)

    print_file_info("清洗后数据", clean_path)
    print_file_info("分析结果", analysis_path)
    print_file_info("文字报告", report_path)
    print_file_info("CSV 数据", csv_path)

    # 7. 打印摘要
    print("\n[阶段 7] 流程摘要")
    print("  原始 %d 条 -> 有效 %d 条，产出 4 个结果文件。" % (len(raw_list), len(clean_list)))
    print("\n" + "=" * 50)
    print("分析完成")
    print("=" * 50)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("[严重错误] 程序异常终止：%s" % e)
