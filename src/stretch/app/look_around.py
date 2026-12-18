# Copyright (c) Hello Robot, Inc.
# All rights reserved.
#
# This source code is licensed under the license found in the LICENSE file in the root directory
# of this source tree.
#
# Some code may be adapted from other open-source works with their respective licenses. Original
# license information maybe found below, if so.

"""End-to-end smoke test of the perception pipeline that never moves the base.

Connects to the robot, sweeps the head (pan/tilt only), runs detection and feature encoding on
each view, builds the voxel map and instance memory, logs everything to Rerun, and prints the
objects it found. With --llm it also asks the LLM for a pickup plan, which is printed but never
executed. Useful when the robot is tethered or on a stand.
"""

import collections

import click

from stretch.agent.robot_agent import RobotAgent
from stretch.agent.zmq_client import HomeRobotZmqClient
from stretch.core import get_parameters
from stretch.perception import create_semantic_sensor


@click.command()
@click.option("--robot_ip", "--robot-ip", default="", help="IP address of the robot")
@click.option("--parameter_file", default="default_planner.yaml", help="Path to parameter file")
@click.option("--device_id", default=0, help="ID of the GPU to use for perception")
@click.option(
    "--tilt",
    "tilts",
    multiple=True,
    type=float,
    default=(-0.75, -0.35),
    show_default=True,
    help="Head tilt (radians) for each sweep; repeat the option for several sweeps",
)
@click.option("--llm", "use_llm", is_flag=True, help="Ask the LLM for a plan (printed only)")
@click.option("--llm_client", default="openai", help="LLM client to use with --llm")
@click.option("--llm_model", "--llm-model", default="", help="Model name for the LLM client")
def main(
    robot_ip: str,
    parameter_file: str,
    device_id: int,
    tilts: tuple,
    use_llm: bool,
    llm_client: str,
    llm_model: str,
):
    """Sweep the head, map and classify nearby objects, without moving the base."""
    parameters = get_parameters(parameter_file)
    robot = HomeRobotZmqClient(robot_ip=robot_ip, use_remote_computer=True, parameters=parameters)
    semantic_sensor = create_semantic_sensor(parameters=parameters, device_id=device_id)
    agent = RobotAgent(robot, parameters, semantic_sensor)

    try:
        x0, y0, th0 = robot.get_base_pose()
        print(f"[LOOK AROUND] base pose at start: x={x0:.3f} y={y0:.3f} theta={th0:.3f}")

        # Tucks the arm and lift into the navigation posture; does not drive the base.
        robot.switch_to_navigation_mode()
        for tilt in tilts:
            print(f"[LOOK AROUND] head sweep at tilt {tilt}")
            agent.update(move_head=True, tilt=tilt)
        agent.update_rerun()

        instances = agent.get_voxel_map().get_instances()
        names = collections.Counter(
            semantic_sensor.get_class_name_for_id(instance.get_category_id())
            for instance in instances
        )
        print(f"[LOOK AROUND] {len(instances)} object instances in memory:")
        for name, count in names.most_common():
            print(f"[LOOK AROUND]   {count:3d} x {name}")

        x1, y1, th1 = robot.get_base_pose()
        moved = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        print(f"[LOOK AROUND] base moved {moved:.3f} m, {abs(th1 - th0):.3f} rad")

        if use_llm:
            from stretch.llms import PickupPromptBuilder, get_llm_client

            llm_kwargs = {"model": llm_model} if llm_model else {}
            client = get_llm_client(llm_client, prompt=PickupPromptBuilder(), **llm_kwargs)
            seen = ", ".join(name for name, _ in names.most_common(15))
            print("[LOOK AROUND] LLM plan (NOT executed):")
            print(
                client(
                    f"Objects the robot can see nearby: {seen}. "
                    "Pick up one of them and put it on another."
                )
            )

        robot.head_to(0, -0.5, blocking=True)
    finally:
        robot.stop()


if __name__ == "__main__":
    main()
