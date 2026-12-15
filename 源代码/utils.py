# -*- coding: utf-8 -*-
"""工具函数模块：封装数据加载、清洗、多维分析、结论生成与导出函数。

本模块依赖 models 模块，反向不依赖，避免循环导入。
"""

import json
import os
import time
from collections import Counter, defaultdict
from datetime import datetime

from models import ShortVideo, HotVideo


# ============================================================
# 一、数据加载
# ============================================================

def load_raw_data(path):
    """读取 JSON 原始数据，返回字典列表。

    对文件不存在、JSON 格式错误进行友好提示，并返回空列表。

    Args:
        path (str): JSON 文件路径。

    Returns:
        list[dict]: 原始数据字典列表，失败时返回空列表。
    """
    if not os.path.exists(path):
        print("[警告] 数据文件不存在：%s" % path)
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        videos = data.get("videos", [])
        print("[加载] 成功读取原始数据 %d 条" % len(videos))
        return videos
    except json.JSONDecodeError as e:
        print("[错误] JSON 格式错误：%s" % e)
        return []
    except Exception as e:
        print("[错误] 读取文件失败：%s" % e)
        return []


def parse_time(s):
    """将时间字符串解析为 datetime 对象。

    支持 "YYYY-MM-DD HH:MM" 主格式，失败返回 None。

    Args:
        s (str): 时间字符串。

    Returns:
        datetime or None: 解析成功返回 datetime，失败返回 None。
    """
    if not isinstance(s, str):
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M"):
        try:
            return datetime.strptime(s.strip(), fmt)
        except ValueError:
            continue
    return None


# ============================================================
# 二、数据清洗
# ============================================================

def clean_data(raw_list):
    """清洗脏数据，返回 (有效字典列表, 脏数据统计字典)。

    清洗规则：
        - 标题为空或纯空白 -> 剔除
        - play_count 缺失 / 非整数 / <0 / =0 -> 剔除
        - play_count > 1_000_000_000 -> 视为异常，剔除并计数
        - publish_time 无法解析 -> 剔除
        - tags 缺失 -> 补空列表，不剔除

    Args:
        raw_list (list[dict]): 原始数据列表。

    Returns:
        tuple: (clean_list, dirty_stats)，其中 dirty_stats 记录各类脏数据数量。
    """
    clean_list = []
    dirty_stats = {
        "标题空": 0,
        "播放异常": 0,   # 缺失/非整数/负/零/超大
        "时间错误": 0,
    }
    for item in raw_list:
        # 1. 标题为空或纯空白
        title = item.get("title", "")
        if not isinstance(title, str) or title.strip() == "":
            dirty_stats["标题空"] += 1
            continue

        # 2. play_count 校验
        play = item.get("play_count")
        if (play is None or not isinstance(play, int)
                or play < 0 or play == 0 or play > 1_000_000_000):
            dirty_stats["播放异常"] += 1
            continue

        # 3. publish_time 解析
        publish_time = parse_time(item.get("publish_time"))
        if publish_time is None:
            dirty_stats["时间错误"] += 1
            continue

        # 4. tags 缺失补空列表（不剔除）
        tags = item.get("tags")
        if tags is None:
            tags = []

        clean_list.append({
            "video_id": item.get("video_id", ""),
            "title": title.strip(),
            "tags": tags,
            "play_count": play,
            "like_count": item.get("like_count"),
            "publish_time": publish_time,
            "duration": item.get("duration"),
            "author": item.get("author"),
        })

    return clean_list, dirty_stats


def build_objects(clean_list):
    """将清洗后的字典列表转换为 ShortVideo 对象列表。

    播放量达到爆款阈值(500万)的构建为 HotVideo 子类，体现多态。

    Args:
        clean_list (list[dict]): 清洗后的字典列表。

    Returns:
        list[ShortVideo]: 实体对象列表。
    """
    objects = []
    for item in clean_list:
        play = item["play_count"]
        publish_time = item["publish_time"]
        if play >= 1_000_000:
            obj = HotVideo(
                item["video_id"], item["title"], item["tags"], play,
                item["like_count"], publish_time, item["duration"],
                item["author"], hot_level="爆款")
        else:
            obj = ShortVideo(
                item["video_id"], item["title"], item["tags"], play,
                item["like_count"], publish_time, item["duration"],
                item["author"])
        objects.append(obj)
    return objects


# ============================================================
# 三、多维分析
# ============================================================

def analyze_high_traffic_tags(videos, threshold=100000):
    """分析 1：高流量视频话题特征。

    统计高流量视频标签频次 Top 10，并对比全体标签频次，
    计算偏好度（高流量占比 - 全体占比）。

    Args:
        videos (list[ShortVideo]): 视频对象列表。
        threshold (int): 高流量阈值，默认 100000。

    Returns:
        dict: 含 top_tags 与 preference 两个列表。
    """
    high = [v for v in videos if v.play_count >= threshold]

    high_counter = Counter()
    all_counter = Counter()
    for v in high:
        high_counter.update(v.tags)
    for v in videos:
        all_counter.update(v.tags)

    total_high_tags = sum(high_counter.values())
    total_all_tags = sum(all_counter.values())

    top_tags = []
    for tag, cnt in high_counter.most_common(10):
        all_cnt = all_counter.get(tag, 0)
        high_ratio = cnt / total_high_tags if total_high_tags else 0
        all_ratio = all_cnt / total_all_tags if total_all_tags else 0
        preference = round((high_ratio - all_ratio) * 100, 2)
        top_tags.append({
            "tag": tag,
            "high_count": cnt,
            "all_count": all_cnt,
            "preference_pct": preference,
        })

    # 按偏好度排序，找出高流量偏好标签
    sorted_by_pref = sorted(top_tags, key=lambda x: x["preference_pct"], reverse=True)
    return {
        "threshold": threshold,
        "high_video_count": len(high),
        "top_tags": top_tags,
        "most_preferred": sorted_by_pref[:3],
    }


def _median(nums):
    """计算中位数，避免除零。

    Args:
        nums (list[int]): 数值列表。

    Returns:
        float: 中位数。
    """
    if not nums:
        return 0.0
    nums = sorted(nums)
    n = len(nums)
    if n % 2 == 1:
        return nums[n // 2]
    return (nums[n // 2 - 1] + nums[n // 2]) / 2


def analyze_slot_play(videos):
    """分析 2：发布时段与播放量关系。

    按 get_slot() 分组，统计每组视频数、平均播放量、中位数播放量、最高播放量。

    Args:
        videos (list[ShortVideo]): 视频对象列表。

    Returns:
        list[dict]: 各时段统计结果，按平均播放量降序排列。
    """
    groups = defaultdict(list)
    for v in videos:
        groups[v.get_slot()].append(v.play_count)

    result = []
    for slot, plays in groups.items():
        result.append({
            "slot": slot,
            "count": len(plays),
            "avg_play": round(sum(plays) / len(plays), 1) if plays else 0,
            "median_play": _median(plays),
            "max_play": max(plays) if plays else 0,
        })
    result.sort(key=lambda x: x["avg_play"], reverse=True)
    return result


def analyze_weekday_weekend(videos):
    """分析 3：工作日 / 休息日流量差异。

    用 is_weekend() 分两组，对比视频数、平均播放量、平均点赞数、平均点赞率。

    Args:
        videos (list[ShortVideo]): 视频对象列表。

    Returns:
        dict: 工作日与休息日两组对比结果。
    """
    weekday = [v for v in videos if not v.is_weekend()]
    weekend = [v for v in videos if v.is_weekend()]

    def _stat(group):
        if not group:
            return {"count": 0, "avg_play": 0, "avg_like": 0, "like_rate": 0}
        total_play = sum(v.play_count for v in group)
        total_like = sum(v.like_count for v in group)
        return {
            "count": len(group),
            "avg_play": round(total_play / len(group), 1),
            "avg_like": round(total_like / len(group), 1),
            "like_rate": round(total_like / total_play * 100, 2) if total_play else 0,
        }

    return {
        "weekday": _stat(weekday),
        "weekend": _stat(weekend),
    }


def analyze_tag_slot_cross(videos):
    """分析 4（加分）：标签 × 时段交叉分析。

    找出"时段 + 标签"组合的平均播放量，输出 Top 5。

    Args:
        videos (list[ShortVideo]): 视频对象列表。

    Returns:
        list[dict]: Top 5 组合，含组合名、平均播放量、样本数。
    """
    combos = defaultdict(list)
    for v in videos:
        slot = v.get_slot()
        for tag in v.tags:
            combos[(slot, tag)].append(v.play_count)

    result = []
    for (slot, tag), plays in combos.items():
        result.append({
            "combo": "%s + %s" % (slot, tag),
            "avg_play": round(sum(plays) / len(plays), 1),
            "count": len(plays),
        })
    result.sort(key=lambda x: x["avg_play"], reverse=True)
    return result[:5]


# ============================================================
# 四、结论生成
# ============================================================

def generate_conclusion(results):
    """根据分析结果动态生成文字结论，不硬编码数值。

    Args:
        results (dict): 各分析结果汇总字典。

    Returns:
        list[str]: 结论列表（5 条以内）。
    """
    conclusions = []

    # 数据质量
    raw_count = results["raw_count"]
    clean_count = results["clean_count"]
    dirty_count = raw_count - clean_count
    dirty_pct = round(dirty_count / raw_count * 100, 1) if raw_count else 0
    conclusions.append(
        "数据质量：共 %d 条原始数据，清洗后保留 %d 条，剔除脏数据 %d 条，占比 %.1f%%。" % (
            raw_count, clean_count, dirty_count, dirty_pct))

    # 高流量特征
    high_result = results["high_traffic"]
    if high_result["top_tags"]:
        tags = [t["tag"] for t in high_result["top_tags"][:3]]
        # 偏好度最高的标签（而非单纯频次最高）
        best_pref = high_result["most_preferred"][0]
        conclusions.append(
            "高流量特征：高流量视频最常出现的标签是 %s；其中「%s」偏好度最高，在高流量中的占比比全体高 %.2f 个百分点。" % (
                "、".join(tags), best_pref["tag"], best_pref["preference_pct"]))

    # 时段规律
    slot_result = results["slot_play"]
    if slot_result:
        best = slot_result[0]
        worst = slot_result[-1]
        conclusions.append(
            "时段规律：平均播放量最高的时段是%s（%.0f），最低是%s（%.0f）。" % (
                best["slot"], best["avg_play"], worst["slot"], worst["avg_play"]))

    # 工作日 / 休息日
    ww = results["weekday_weekend"]
    weekday = ww["weekday"]
    weekend = ww["weekend"]
    if weekday["avg_play"] and weekend["avg_play"]:
        diff_pct = round((weekend["avg_play"] - weekday["avg_play"]) / weekday["avg_play"] * 100, 1)
        direction = "高" if diff_pct >= 0 else "低"
        conclusions.append(
            "工作日/休息日：休息日平均播放量比工作日%s %.1f%%，休息日点赞率 %.2f%%、工作日点赞率 %.2f%%。" % (
                direction, abs(diff_pct), weekend["like_rate"], weekday["like_rate"]))

    # 综合建议
    best_slot = slot_result[0]["slot"] if slot_result else "晚间"
    conclusions.append(
        "综合建议：内容发布应优先安排在%s时段，并聚焦高流量偏好话题标签，以提升整体曝光与互动。" % best_slot)

    return conclusions


# ============================================================
# 五、结果导出
# ============================================================

def _ensure_dir(path):
    """确保目标目录存在。

    Args:
        path (str): 文件路径。
    """
    d = os.path.dirname(path)
    if d and not os.path.exists(d):
        os.makedirs(d, exist_ok=True)


def export_json(data, path):
    """通用 JSON 导出，中文不乱码。

    Args:
        data: 待导出的数据。
        path (str): 目标文件路径。

    Returns:
        str: 导出文件的绝对路径。
    """
    _ensure_dir(path)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return os.path.abspath(path)


def export_report(text, path):
    """文本报告导出。

    Args:
        text (str): 报告文本内容。
        path (str): 目标文件路径。

    Returns:
        str: 导出文件的绝对路径。
    """
    _ensure_dir(path)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return os.path.abspath(path)


def export_csv(videos, path):
    """可选 CSV 导出。

    Args:
        videos (list[ShortVideo]): 视频对象列表。
        path (str): 目标文件路径。

    Returns:
        str: 导出文件的绝对路径。
    """
    _ensure_dir(path)
    header = "video_id,title,tags,play_count,like_count,publish_time,duration,author\n"
    lines = [header]
    for v in videos:
        lines.append("%s,%s,%s,%d,%d,%s,%d,%s\n" % (
            v.video_id, v.title, "|".join(v.tags), v.play_count,
            v.like_count,
            v.publish_time.strftime("%Y-%m-%d %H:%M") if v.publish_time else "",
            v.duration, v.author))
    with open(path, "w", encoding="utf-8-sig") as f:
        f.writelines(lines)
    return os.path.abspath(path)


def print_file_info(label, path):
    """打印导出文件路径与大小。

    Args:
        label (str): 文件说明。
        path (str): 文件路径。
    """
    size = os.path.getsize(path)
    print("[导出] %s -> %s（%.2f KB）" % (label, path, size / 1024))
