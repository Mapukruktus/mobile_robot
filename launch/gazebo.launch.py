from pathlib import Path
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    RegisterEventHandler,
)
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import (
    Command,
    FindExecutable,
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    use_sim_time = LaunchConfiguration("use_sim_time", default="true")

    robot_description_content = Command(
        [
            PathJoinSubstitution([FindExecutable(name="xacro")]),
            " ",
            PathJoinSubstitution(
                [FindPackageShare("mobile_robot"), "urdf", "mobile_robot.urdf.xacro"]
            ),
            " ",
            "namespace:=r1",
        ]
    )

    robot_description = {"robot_description": robot_description_content}

    # Path to your parameter bridge file containing your LiDAR configurations
    bridge_config_path = PathJoinSubstitution(
        [FindPackageShare("mobile_robot"), "config", "bridge_config.yaml"]
    )

    robot_controller = PathJoinSubstitution(
        [FindPackageShare("mobile_robot"), "config", "my_controller.yaml"]
    )

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="robot_state_publisher",
        namespace="r1",
        parameters=[robot_description],
    )

    gz_spawn_entity = Node(
        package="ros_gz_sim",
        executable="create",
        namespace="r1",
        arguments=[
            "-topic",
            "robot_description",
            "-name",
            "diff_drive",
            "-allow-renaming",
            "true",  # FIXED: Corrected syntax and added spacing split
        ],
        output="screen",
    )

    joint_state_broadcaster_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            "joint_state_broadcaster",
            "-c",
            "/r1/controller_manager",
            "--controller-ros-args",
            "-r /r1/diff_drive_controller/cmd_vel:=/r1/cmd_vel",
        ],
    )

    diff_drive_base_controller_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            "diff_drive_base_controller",
            "--param-file",
            robot_controller,
            "-c",
            "r1/controller_manager",
        ],
    )

    bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        parameters=[{"config_file": bridge_config_path}],
        output="screen",
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument("use_sim_time", default_value=use_sim_time),
            bridge,
            robot_state_publisher,
            gz_spawn_entity,
            # Start Gazebo Sim
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    [
                        PathJoinSubstitution(
                            [
                                FindPackageShare("ros_gz_sim"),
                                "launch",
                                "gz_sim.launch.py",
                            ]
                        )
                    ]
                ),
                launch_arguments=[("gz_args", [" -r -v 1 empty.sdf"])],
            ),
            # Sequence Spawners sequentially
            RegisterEventHandler(
                event_handler=OnProcessExit(
                    target_action=gz_spawn_entity,
                    on_exit=[joint_state_broadcaster_spawner],
                )
            ),
            RegisterEventHandler(
                event_handler=OnProcessExit(
                    target_action=joint_state_broadcaster_spawner,
                    on_exit=[diff_drive_base_controller_spawner],
                )
            ),
        ]
    )
