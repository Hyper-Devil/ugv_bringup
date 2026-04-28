cmake_minimum_required(VERSION 3.0.2)
project(ugv_bringup)

find_package(catkin REQUIRED COMPONENTS
  rospy
  sensor_msgs
  std_msgs
  can_msgs
  message_filters
)

catkin_package()

catkin_install_python(PROGRAMS
  scripts/sensor_check.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)

install(DIRECTORY launch/
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}/launch
)
