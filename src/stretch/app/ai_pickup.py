#!/usr/bin/env python3

# Copyright (c) Hello Robot, Inc.
# All rights reserved.
#
# This source code is licensed under the license found in the LICENSE file in the root directory
# of this source tree.
#
# Some code may be adapted from other open-source works with their respective licenses. Original
# license information maybe found below, if so.

from typing import Optional

import click

# import stretch.utils.logger as logger
from stretch.agent.robot_agent import RobotAgent
from stretch.agent.task.pickup import PickupExecutor
from stretch.agent.zmq_client import HomeRobotZmqClient
from stretch.core import get_parameters
from stretch.llms import LLMChatWrapper, PickupPromptBuilder, get_llm_choices, get_llm_client
from stretch.perception import create_semantic_sensor
from stretch.utils.logger import Logger

logger = Logger(__name__)


@click.command()
@click.option("--robot_ip", default="", help="IP address of the robot")
@click.option("--reset", is_flag=True, help="Reset the robot to origin before starting")
@click.option(
    "--local",
    is_flag=True,
    help="Set if we are executing on the robot and not on a remote computer",
)
@click.option("--parameter_file", default="default_planner.yaml", help="Path to parameter file")
@click.option(
    "--match_method",
    "--match-method",
    type=click.Choice(["class", "feature"]),
    default="feature",
    help="Method to match objects to pick up. Options: class, feature.",
    show_default=True,
)
@click.option(
    "--llm",
    default="qwen25-3B-Instruct",
    help="Client to use for language model. Recommended: gemma, openai",
    type=click.Choice(get_llm_choices()),
)
@click.option(
    "--llm_model",
    "--llm-model",
    default="",
    help="Model name for the LLM client, e.g. a model served by an OpenAI-compatible server "
    "(set OPENAI_BASE_URL and OPENAI_API_KEY). Leave empty for the client's default.",
)
@click.option(
    "--realtime",
    "--real-time",
    "--enable-realtime-updates",
    "--enable_realtime_updates",
    is_flag=True,
    help="Enable real-time updates so that the robot will dynamically update its map",
)
@click.option(
    "--device_id",
    default=0,
    help="ID of the device to use for perception",
)
@click.option(
    "--verbose",
    is_flag=True,
    help="Set to print debug information",
)
@click.option(
    "--show_intermediate_maps",
    "--show-intermediate-maps",
    is_flag=True,
    help="Set to visualize intermediate maps",
)
@click.option(
    "--target_object",
    "--target-object",
    default="",
    help="Name of the object to pick up",
)
@click.option(
    "--receptacle",
    default="",
    help="Name of the receptacle to place the object in",
)
@click.option(
    "--input-path",
    "-i",
    "--input_file",
    "--input-file",
    "--input",
    "--input_path",
    type=click.Path(),
    default="",
    help="Path to a saved datafile from a previous exploration of the world.",
)
@click.option(
    "--use_llm",
    "--use-llm",
    is_flag=True,
    help="Set to use the language model",
)
@click.option(
    "--use_voice",
    "--use-voice",
    is_flag=True,
    help="Set to use voice input",
)
@click.option(
    "--radius",
    default=3.0,
    type=float,
    help="Radius of the circle around initial position where the robot is allowed to go.",
)
@click.option("--open_loop", "--open-loop", is_flag=True, help="Use open loop grasping")
@click.option(
    "--no_rotate",
    "--no-rotate",
    is_flag=True,
    help="Don't spin in place at the start of tasks; pickup and find pan the head to scan instead.",
)
@click.option(
    "--grasp_vertical_alignment",
    "--grasp-vertical-alignment",
    type=click.Choice(["pitch", "lift"]),
    default=None,
    help="For closed-loop grasping: fix vertical misalignment with the wrist pitch (Stretch 3) or "
    "the lift (wrists without pitch, e.g. a Stretch 2 with an add-on D405). Overrides the "
    "parameter file.",
)
@click.option(
    "--debug_llm",
    "--debug-llm",
    is_flag=True,
    help="Set to print LLM responses to the console, to debug issues when parsing them when trying new LLMs.",
)
def main(
    robot_ip: str = "192.168.1.15",
    local: bool = False,
    parameter_file: str = "config/default_planner.yaml",
    device_id: int = 0,
    verbose: bool = False,
    show_intermediate_maps: bool = False,
    reset: bool = False,
    target_object: str = "",
    receptacle: str = "",
    match_method: str = "feature",
    llm: str = "gemma",
    llm_model: str = "",
    use_llm: bool = False,
    use_voice: bool = False,
    open_loop: bool = False,
    grasp_vertical_alignment: Optional[str] = None,
    no_rotate: bool = False,
    debug_llm: bool = False,
    realtime: bool = False,
    radius: float = 3.0,
    input_path: str = "",
):
    """Set up the robot, create a task plan, and execute it."""
    # Create robot
    parameters = get_parameters(parameter_file)
    if grasp_vertical_alignment is not None:
        parameters["grasp_vertical_alignment"] = grasp_vertical_alignment
    robot = HomeRobotZmqClient(
        robot_ip=robot_ip,
        use_remote_computer=(not local),
        parameters=parameters,
    )
    semantic_sensor = create_semantic_sensor(
        parameters=parameters,
        device_id=device_id,
        verbose=verbose,
    )

    if use_voice and not use_llm:
        logger.warning("Voice input is only supported with a language model.")
        logger.warning(
            "Please set --use-llm to use voice input. For now, we will disable voice input."
        )
        use_voice = False

    # Agents wrap the robot high level planning interface for now
    agent = RobotAgent(robot, parameters, semantic_sensor, enable_realtime_updates=realtime)
    print("Starting robot agent: initializing...")
    agent.start(visualize_map_at_start=show_intermediate_maps)
    if reset:
        print("Reset: moving robot to origin")
        agent.move_closed_loop([0, 0, 0], max_time=60.0)

    if radius is not None and radius > 0:
        print("Setting allowed radius to:", radius)
        agent.set_allowed_radius(radius)

    # Load a PKL file from a previous run and process it
    # This will use ICP to match current observations to the previous ones
    # ANd then update the map with the new observations
    if input_path is not None and len(input_path) > 0:
        print("Loading map from:", input_path)
        agent.load_map(input_path)

    # Create the prompt we will use to control the robot
    prompt = PickupPromptBuilder()

    # Executor handles outputs from the LLM client and converts them into executable actions
    executor = PickupExecutor(
        robot,
        agent,
        available_actions=prompt.get_available_actions(),
        match_method=match_method,
        open_loop=open_loop,
        rotate_in_place=not no_rotate,
        dry_run=False,
    )

    # Get the LLM client
    llm_client = None
    if use_llm:
        llm_kwargs = {"model": llm_model} if llm_model else {}
        llm_client = get_llm_client(llm, prompt=prompt, **llm_kwargs)
        chat_wrapper = LLMChatWrapper(llm_client, prompt=prompt, voice=use_voice)

    # Parse things and listen to the user
    ok = True
    while robot.running and ok:
        # agent.reset()

        say_this = None
        if llm_client is None:
            # Call the LLM client and parse
            if len(target_object) == 0:
                target_object = input("Enter the target object: ")
            if len(receptacle) == 0:
                receptacle = input("Enter the target receptacle: ")
            llm_response = [("pickup", target_object), ("place", receptacle)]
        else:
            # Call the LLM client and parse
            llm_response = chat_wrapper.query(verbose=debug_llm)
            if debug_llm:
                print("Parsed LLM Response:", llm_response)

        ok = executor(llm_response)

        if llm_client is None:
            break

    # At the end, disable everything
    robot.stop()


if __name__ == "__main__":
    main()
