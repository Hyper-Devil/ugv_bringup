#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
订阅所有传感器话题，利用 ApproximateTimeSynchronizer 进行全话题时间同步检查，
统计各话题频率与管线延迟，30 秒后自动退出并输出汇总报告。

管线延迟 = (当前时刻 − 最新帧 header.stamp) − (1 / 实测频率)
         即去除"等待下一帧"的固有间隔后，真正的采集→发布延迟。

时间同步：将所有话题放入同一个 ApproximateTimeSynchronizer，
         只要有任意一个话题无数据，同步次数就会为 0，可直接定位阻塞点。
"""

import threading
from collections import defaultdict

import rospy
import message_filters

from sensor_msgs.msg import Image, CameraInfo, Imu, NavSatFix, PointCloud2
from can_msgs.msg import Frame

# ── 可调参数 ─────────────────────────────────────────────
DURATION     = 30.0   # 总检测时长（秒）
PRINT_PERIOD = 5.0    # 分段统计打印间隔（秒）
# 全话题时间同步容差（秒）
# 理论下界 = T_slowest / 2 = 1 / (2 × f_min)
# 本系统最慢话题 10Hz → T/2 = 50ms，加 10ms 系统 jitter 余量 → 60ms
# 若各传感器时钟源不一致（如雷达用 GPS 时间、相机用系统时间），需适当增大
SYNC_SLOP    = 0.06
# ─────────────────────────────────────────────────────────

# (话题, 消息类型, 订阅队列大小)
TOPIC_TYPES = [
    ("/hikrobot_camera/camera_left/rect/camera_info", CameraInfo,  5),
    ("/hikrobot_camera/camera_left/rect/image_rect",  Image,       5),
    ("/imu/data",                                     Imu,        50),
    ("/imu/gps",                                      NavSatFix,  20),
    ("/livox/points",                                 PointCloud2, 10),
    ("/rslidar_points",                               PointCloud2, 10),
    ("/canbus_record",                                Frame,       20),
]


class SensorChecker:
    def __init__(self):
        self._lock = threading.Lock()
        self._interval_count: dict[str, int] = defaultdict(int)
        self._total_count:    dict[str, int] = defaultdict(int)
        self._last_stamp:     dict[str, float] = {}
        self._sync_count = 0   # 全话题同步成功次数（周期内）

    # ── 计数回调 ──────────────────────────────────────────
    def _make_cb(self, topic: str):
        def cb(msg):
            with self._lock:
                self._interval_count[topic] += 1
                self._total_count[topic]    += 1
                if hasattr(msg, "header"):
                    self._last_stamp[topic] = msg.header.stamp.to_sec()
        return cb

    # ── 全话题时间同步回调 ────────────────────────────────
    def _sync_cb(self, *msgs):
        with self._lock:
            self._sync_count += 1

    # ── 打印分段统计 ──────────────────────────────────────
    def _print_interval(self, elapsed: float, idx: int):
        now_ros = rospy.Time.now().to_sec()
        sep = "=" * 80

        print(f"\n{sep}")
        print(f"  [第 {idx:2d} 次统计]  已运行: {elapsed:.1f}s / {DURATION:.0f}s"
              f"  (统计窗口 {PRINT_PERIOD:.0f}s)")
        print(sep)
        hdr = f"  {'':2} {'话题':<50} {'Hz':>6}  {'总帧':>5}  {'时间戳(s)':>13}  {'管线延迟(ms)':>12}"
        print(hdr)
        print(f"  {'-'*2} {'-'*50} {'-'*6}  {'-'*5}  {'-'*13}  {'-'*12}")

        with self._lock:
            ic  = dict(self._interval_count)
            tc  = dict(self._total_count)
            ls  = dict(self._last_stamp)
            sc  = self._sync_count
            self._interval_count.clear()
            self._sync_count = 0

        for topic, _, _ in TOPIC_TYPES:
            cnt   = ic.get(topic, 0)
            freq  = cnt / PRINT_PERIOD
            total = tc.get(topic, 0)
            flag  = "OK" if cnt > 0 else "!!"

            if topic in ls and cnt > 0:
                stamp_str  = f"{ls[topic]:.3f}"
                raw_ms     = (now_ros - ls[topic]) * 1e3
                period_ms  = 1000.0 / freq
                pipeline_ms = raw_ms - period_ms
                pl_str     = f"{max(0.0, pipeline_ms):.1f}"
            elif topic in ls:
                stamp_str = f"{ls[topic]:.3f}"
                pl_str    = "---"
            else:
                stamp_str = "无数据"
                pl_str    = "---"

            print(f"  {flag} {topic:<50} {freq:>6.2f}  {total:>5}  "
                  f"{stamp_str:>13}  {pl_str:>12}")

        # 全话题时间同步结果
        all_ok = all(ic.get(t, 0) > 0 for t, _, _ in TOPIC_TYPES)
        blocking = [t for t, _, _ in TOPIC_TYPES if ic.get(t, 0) == 0]
        print(f"\n  全话题时间同步（slop={SYNC_SLOP*1000:.0f}ms，本周期对齐次数）: {sc} 次", end="")
        if sc == 0 and blocking:
            print(f"  ← 阻塞话题: {', '.join(blocking)}", end="")
        print()

    # ── 打印最终汇总 ──────────────────────────────────────
    def _print_summary(self):
        sep = "#" * 80
        print(f"\n{sep}")
        print(f"  30 秒检测完毕，汇总报告")
        print(sep)
        print(f"  {'':2} {'话题':<50} {'总帧':>5}  {'平均Hz':>8}  {'管线延迟':>10}")
        print(f"  {'-'*2} {'-'*50} {'-'*5}  {'-'*8}  {'-'*10}")
        with self._lock:
            tc = dict(self._total_count)
            ls = dict(self._last_stamp)
        end_time = rospy.Time.now().to_sec()
        for topic, _, _ in TOPIC_TYPES:
            total = tc.get(topic, 0)
            avg   = total / DURATION
            flag  = "OK" if total > 0 else "!!"
            if topic in ls and avg > 0:
                raw_ms      = (end_time - ls[topic]) * 1e3
                pipeline_ms = max(0.0, raw_ms - 1000.0 / avg)
                pl_str      = f"{pipeline_ms:.1f}ms"
            else:
                pl_str = "---"
            print(f"  {flag} {topic:<50} {total:>5}  {avg:>8.2f}  {pl_str:>10}")
        print()

    # ── 主流程 ────────────────────────────────────────────
    def run(self):
        rospy.init_node("sensor_checker", anonymous=True)
        rospy.loginfo("sensor_checker 启动，检测时长 %.0fs，统计间隔 %.0fs",
                      DURATION, PRINT_PERIOD)

        # 每个话题只创建一个 message_filters.Subscriber
        mf_subs: dict[str, message_filters.Subscriber] = {}
        for topic, msg_type, qsize in TOPIC_TYPES:
            sub = message_filters.Subscriber(topic, msg_type, queue_size=qsize)
            sub.registerCallback(self._make_cb(topic))
            mf_subs[topic] = sub

        # 全话题放入同一个 ApproximateTimeSynchronizer
        all_subs = [mf_subs[t] for t, _, _ in TOPIC_TYPES]
        sync = message_filters.ApproximateTimeSynchronizer(
            all_subs,
            queue_size=20,
            slop=SYNC_SLOP,
        )
        sync.registerCallback(self._sync_cb)

        # 主循环
        start      = rospy.Time.now().to_sec()
        last_print = start
        idx        = 0
        rate       = rospy.Rate(20)

        while not rospy.is_shutdown():
            now     = rospy.Time.now().to_sec()
            elapsed = now - start

            if now - last_print >= PRINT_PERIOD:
                idx += 1
                self._print_interval(elapsed, idx)
                last_print = now

            if elapsed >= DURATION:
                self._print_summary()
                rospy.loginfo("sensor_checker 正常退出。")
                rospy.signal_shutdown("检测完毕")
                break

            rate.sleep()


if __name__ == "__main__":
    try:
        SensorChecker().run()
    except rospy.ROSInterruptException:
        pass
