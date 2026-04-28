# ugv_bringup

UGV 全传感器启动包，包含一键启动 launch 文件和话题健康检查节点。

## 包内容

```
ugv_bringup/
├── launch/
│   └── start_all.launch      # 一键启动所有传感器
├── scripts/
│   └── sensor_check.py       # 话题频率 & 时间同步检查（30s 自动退出）
└── instructions.md           # 运行命令速查手册
```

## 传感器与话题

| 传感器 | 话题 | 频率 |
|--------|------|------|
| 海康相机（矫正图） | `/hikrobot_camera/camera_left/rect/camera_info` | 20 Hz |
| 海康相机（矫正图） | `/hikrobot_camera/camera_left/rect/image_rect` | 20 Hz |
| 导远 INS IMU | `/imu/data` | 100 Hz |
| 导远 INS GPS | `/imu/gps` | 100 Hz |
| 大疆 Livox HAP | `/livox/points` | 10 Hz |
| 速腾聚创雷达 | `/rslidar_points` | 10 Hz |
| CAN 总线记录 | `/canbus_record` | — |

## 构建

```bash
cd ~/catkin_ws
catkin_make
source devel/setup.bash
```

## 使用

### 启动所有传感器

```bash
roslaunch ugv_bringup start_all.launch
```

### 话题健康检查

```bash
rosrun ugv_bringup sensor_check.py
```

运行 30 秒后自动退出，每 5 秒打印一次分段统计，最终输出汇总报告。

输出字段说明：

| 字段 | 含义 |
|------|------|
| Hz | 当前统计窗口内的实测频率 |
| 总帧 | 节点启动以来累计接收帧数 |
| 时间戳(s) | 最新一帧的 `header.stamp`（Unix 秒） |
| 管线延迟(ms) | `(now − stamp) − 1/Hz`，即去除帧间隔后的真实采集→发布延迟 |
| 全话题时间同步 | 所有话题纳入同一 `ApproximateTimeSynchronizer`（slop = 60 ms = T_slowest/2 + 10 ms），显示周期内成功对齐次数；若为 0 则标注阻塞话题 |

## 依赖

- ROS Noetic
- `sensor_msgs`, `can_msgs`, `message_filters`
- `asensing_ros_driver`, `hikrobot_camera`, `rslidar_sdk`, `livox_ros_driver2`, `canbus_record`
