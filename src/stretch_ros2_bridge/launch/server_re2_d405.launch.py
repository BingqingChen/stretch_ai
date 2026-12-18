# Copyright (c) Hello Robot, Inc.
# All rights reserved.
#
# This source code is licensed under the license found in the LICENSE file in the root directory
# of this source tree.
#
# Some code may be adapted from other open-source works with their respective licenses. Original
# license information maybe found below, if so.

"""Server launch for a Stretch 2 (RE2) with an add-on D405 gripper camera.

Same as server.launch.py, plus a static transform that places the D405 on the gripper. Stretch 3
URDFs already contain the gripper camera links; the RE2 URDF does not, so without this transform
the bridge cannot look up `gripper_camera_color_optical_frame` and every servo message waits on a
TF timeout.

The default mount pose was measured on stretch-re2-2064 (2026-12-18) from the camera itself:
the camera is tilted down 36.8 degrees relative to the (level) gripper, and the fingertips sit
0.13 m in front of it, 2 cm below the image centre. That puts the camera about 9 cm behind and
9 cm above `link_grasp_center`. Override with launch arguments if the mount changes, e.g.
`ros2 launch stretch_ros2_bridge server_re2_d405.launch.py cam_pitch:=0.6`.
"""

import os

from ament_index_python import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

# Mount pose of gripper_camera_link relative to link_grasp_center
# (link_grasp_center: x out along the fingers, y toward the base's front, z up).
DEFAULT_MOUNT = {
    "cam_x": "-0.092",
    "cam_y": "0.002",
    "cam_z": "0.094",
    "cam_roll": "0.0",
    "cam_pitch": "0.642",  # 36.8 degrees, positive = looking down
    "cam_yaw": "0.0",
}


def generate_launch_description():
    args = [
        DeclareLaunchArgument(name, default_value=value) for name, value in DEFAULT_MOUNT.items()
    ]

    gripper_camera_tf = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        name="gripper_camera_mount_tf",
        arguments=[
            "--x",
            LaunchConfiguration("cam_x"),
            "--y",
            LaunchConfiguration("cam_y"),
            "--z",
            LaunchConfiguration("cam_z"),
            "--roll",
            LaunchConfiguration("cam_roll"),
            "--pitch",
            LaunchConfiguration("cam_pitch"),
            "--yaw",
            LaunchConfiguration("cam_yaw"),
            "--frame-id",
            "link_grasp_center",
            "--child-frame-id",
            "gripper_camera_link",
        ],
    )

    server_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory("stretch_ros2_bridge"),
                "launch/server.launch.py",
            )
        )
    )

    return LaunchDescription([*args, gripper_camera_tf, server_launch])
