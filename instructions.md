# 时间同步
sudo /home/ugv/start_ptp.sh

# ROS1
docker start b5a946e751a0 && docker exec -it b5a946e751a0 bash
roscore

## 启动传感器
docker exec -it b5a946e751a0 bash
source /opt/ros/noetic/setup.bash && source /home/ugv/catkin_ws/devel/setup.bash && roslaunch ugv_bringup start_all.launch

## 测试时间同步结果
docker exec -it b5a946e751a0 bash
source /opt/ros/noetic/setup.bash && source /home/ugv/catkin_ws/devel/setup.bash && rosrun ugv_bringup sensor_check.py

## SLAM
docker exec -it b5a946e751a0 bash
source /home/ugv/catkin_ws/devel/setup.bash && roslaunch fast_lio_sam mapping_rs.launch use_sim_time:=false rviz:=false

## ROSBag录制
source /opt/ros/noetic/setup.bash && source /home/ugv/catkin_ws/devel/setup.bash && rosbag record --buffsize=8192 --lz4 /hikrobot_camera/camera_left/camera_info /hikrobot_camera/camera_left/image_raw /imu/data /imu/gps /imu/ins_data /livox/lidar /rslidar_points /canbus_record

# EMCUPY高程建图

docker start 4eb523647d18 && docker exec -it 4eb523647d18 bash
source /home/ugv/emcupy_ws/devel/setup.bash && roslaunch elevation_mapping_cupy bit-bunker.launch use_sim_time:=false rviz:=false

# ROS2

## UGV底盘驱动
bash /home/ugv/colcon_ws/src/ugv_sdk/scripts/bringup_can2usb_500k.bash
docker exec -it ea8b173702f0 bash
ros2 launch bunker_base bunker_base.launch.py

## 键盘控制
docker exec -it ea8b173702f0 bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard

## Wayfaster
docker start ea8b173702f0 && docker exec -it ea8b173702f0 bash
source /home/ugv/wayfaster/scripts/ros2_workspace/install/setup.bash && ros2 run ros2_interface deploy --cfg_file configs/test_model_4070tis_optimized.yaml

## NAV2
docker exec -it ea8b173702f0 bash
source /home/ugv/colcon_ws/install/setup.bash && ros2 launch /home/ugv/colcon_ws/src/offline_nav2/launch/offline_nav2.launch.py params_file:=/home/ugv/colcon_ws/src/offline_nav2/config/nav2_params_offline_sim_livox.yaml use_sim_time:=false
