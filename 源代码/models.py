# -*- coding: utf-8 -*-
"""实体类模块：定义短视频数据模型 ShortVideo 及其子类 HotVideo。

本模块只负责数据的封装与领域行为，不依赖 utils 模块，避免循环导入。
"""

from datetime import datetime


class ShortVideo:
    """短视频实体类。

    封装一条短视频的核心属性，并提供与流量分析相关的领域方法。

    Attributes:
        video_id (str): 唯一标识。
        title (str): 标题。
        tags (list[str]): 标签列表。
        play_count (int): 播放量。
        like_count (int): 点赞数。
        publish_time (datetime): 发布时间。
        duration (int): 时长（秒）。
        author (str): 作者。
    """

    def __init__(self, video_id, title, tags, play_count,
                 like_count, publish_time, duration, author):
        """初始化短视频对象。

        Args:
            video_id (str): 唯一标识。
            title (str): 标题。
            tags (list[str]): 标签列表。
            play_count (int): 播放量。
            like_count (int): 点赞数。
            publish_time (datetime): 发布时间（datetime 对象）。
            duration (int): 时长（秒）。
            author (str): 作者。
        """
        self.video_id = video_id
        self.title = title
        self.tags = tags if tags else []
        self.play_count = play_count
        self.like_count = like_count if like_count is not None else 0
        self.publish_time = publish_time
        self.duration = duration if duration is not None else 0
        self.author = author if author else "未知作者"

    def get_intro(self):
        """返回简介字符串。

        Returns:
            str: 形如 "[v001] 夏日穿搭分享（播放 12000）" 的简介。
        """
        return "[%s] %s（播放 %d）" % (self.video_id, self.title, self.play_count)

    def is_weekend(self):
        """判断是否为休息日（周六/周日）发布。

        Returns:
            bool: 是休息日返回 True，否则返回 False。
        """
        if self.publish_time is None:
            return False
        return self.publish_time.weekday() >= 5

    def get_slot(self):
        """返回发布时段名称。

        时段划分：凌晨(0-5)、上午(6-11)、下午(12-17)、晚间(18-23)。

        Returns:
            str: 时段名称，时间缺失时返回 "未知"。
        """
        if self.publish_time is None:
            return "未知"
        hour = self.publish_time.hour
        if 0 <= hour < 6:
            return "凌晨"
        if 6 <= hour < 12:
            return "上午"
        if 12 <= hour < 18:
            return "下午"
        return "晚间"

    def get_play_level(self):
        """返回流量档位。

        档位划分：低(<1000)、中(1000~100000)、高(>100000)。

        Returns:
            str: "低" / "中" / "高"。
        """
        if self.play_count < 1000:
            return "低"
        if self.play_count <= 100000:
            return "中"
        return "高"

    def to_dict(self):
        """转换为字典，用于导出。

        Returns:
            dict: 包含全部字段的字典，publish_time 转为字符串。
        """
        return {
            "video_id": self.video_id,
            "title": self.title,
            "tags": self.tags,
            "play_count": self.play_count,
            "like_count": self.like_count,
            "publish_time": self.publish_time.strftime("%Y-%m-%d %H:%M")
                           if self.publish_time else "",
            "duration": self.duration,
            "author": self.author,
        }


class HotVideo(ShortVideo):
    """热门视频子类，在 ShortVideo 基础上增加热度等级属性。

    Attributes:
        hot_level (str): 热度等级，取值 "爆款" 或 "热门"。
    """

    def __init__(self, video_id, title, tags, play_count,
                 like_count, publish_time, duration, author, hot_level="热门"):
        """初始化热门视频对象。

        参数与 ShortVideo 一致，额外增加 hot_level 表示热度等级。
        """
        super().__init__(video_id, title, tags, play_count,
                         like_count, publish_time, duration, author)
        self.hot_level = hot_level

    def get_intro(self):
        """重写简介方法，增加热度前缀。

        Returns:
            str: 带热度前缀的简介字符串。
        """
        return "[%s] %s（播放 %d）" % (self.hot_level, self.title, self.play_count)
