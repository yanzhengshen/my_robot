import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, TimerAction, RegisterEventHandler
from launch.event_handlers import OnProcessStart
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command
from launch_ros.actions import Node

def generate_launch_description():

    # 1. SET YOUR EXACT PACKAGE NAME
    package_name = 'my_robot' 

    # 2. INCLUDE ROBOT STATE PUBLISHER
    rsp = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([os.path.join(
            get_package_share_directory(package_name), 'launch', 'rsp.launch.py'
        )]), launch_arguments={'use_sim_time': 'false', 'use_ros2_control': 'true'}.items()
    )
    
    # 3. GENERATE ROBOT DESCRIPTION FOR CONTROLLER MANAGER (CRITICAL FOR JAZZY)
    xacro_file = os.path.join(get_package_share_directory(package_name), 'description', 'robot.urdf.xacro')
    robot_description_config = Command(['xacro ', xacro_file, ' use_ros2_control:=true'])

    # 4. START CONTROLLER MANAGER
    controller_params_file = os.path.join(get_package_share_directory(package_name), 'config', 'my_controllers.yaml')

    controller_manager = Node(
        package='controller_manager',
        executable='ros2_control_node',
        # Jazzy requires BOTH the yaml file and the robot_description parameter
        parameters=[{'robot_description': robot_description_config}, controller_params_file],
        output='screen'
    )

    delayed_controller_manager = TimerAction(period=3.0, actions=[controller_manager])

    # 5. SPAWN DIFF DRIVE CONTROLLER (Cleaned up: Remapping removed)
    diff_drive_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=["diff_cont"],
    )

    delayed_diff_drive_spawner = RegisterEventHandler(
        event_handler=OnProcessStart(
            target_action=controller_manager,
            on_start=[diff_drive_spawner],
        )
    )

    # 6. SPAWN JOINT STATE BROADCASTER
    joint_broad_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=["joint_broad"],
    )

    delayed_joint_broad_spawner = RegisterEventHandler(
        event_handler=OnProcessStart(
            target_action=controller_manager,
            on_start=[joint_broad_spawner],
        )
    )

    # 7. START TWIST MUX (Pipes output directly to motor controller channel)
    twist_mux_config = os.path.join(get_package_share_directory(package_name), 'config', 'twist_mux.yaml')
    twist_mux = Node(
        package='twist_mux',
        executable='twist_mux',
        output='screen',
        remappings=[('/cmd_vel_out', '/diff_cont/cmd_vel_unstamped')],
        parameters=[{'use_sim_time': False}, twist_mux_config]
    )

    # Launch them all!
    return LaunchDescription([
        rsp,
        delayed_controller_manager,
        delayed_diff_drive_spawner,
        delayed_joint_broad_spawner,
        twist_mux,
    ])