# Stretch AI

> Note: This demo repo is for Stretch RE1, RE2 and SE3. If you are looking for AI capabilities for Stretch 4, please visit https://github.com/hello-robot/stretch4_ai/.


> Security notice: It has been reported that there is a known remote execution vulnerability when running the code in this repository. The vulnerability arises from the use of pyzmq's `recv_pyobj()` to deserialize incoming messages on port 4402 with `pickle`. If you are using the transport capabilities in this repository, it is recommended to locally patch this bug, or limit access to the client machine and robot on your network.

[![Python 3.10](https://img.shields.io/badge/python-3.10-blue.svg)](https://www.python.org/downloads/release/python-3100/)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit&logoColor=white)](https://github.com/pre-commit/pre-commit)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![Imports: isort](https://img.shields.io/badge/%20imports-isort-%231674b1?style=flat)](https://timothycrosley.github.io/isort/)

![PickPlaceFullTask](https://github.com/user-attachments/assets/a1db635c-03b5-48e8-9167-45f09bc8a9b2)

**Stretch AI** is designed to help researchers and developers build intelligent behaviors for the [Stretch 3](https://hello-robot.com/stretch-3-product) mobile manipulator from [Hello Robot](https://hello-robot.com/). It contains code for:

- grasping
- manipulation
- mapping
- navigation
- LLM agents
- text to speech and speech to text
- visualization and debugging
- embodied question answering

Much of the code is licensed under the Apache 2.0 license. See the [LICENSE](LICENSE) file for more information. Parts of it are derived from the Meta [HomeRobot](https://github.com/facebookresearch/home-robot) project and are licensed under the [MIT license](META_LICENSE).

## Hardware Requirements

We recommend the following hardware to run Stretch AI. Other GPUs and other versions of Stretch may support some of the capabilities found in this repository, but our development and testing have focused on the following hardware.

- **[Stretch 3](https://hello-robot.com/stretch-3-product) from [Hello Robot](https://hello-robot.com/)**
  - When *Checking Hardware*, `stretch_system_check.py` should report that all hardware passes.
- **Computer with an NVIDIA GPU**
  - The computer should be running Ubuntu 22.04. Later versions might work, but have not been tested.
  - Most of our testing has used a high-end CPU with an NVIDIA GeForce RTX 4090.
- **Microphone connected to the GPU computer**
  - Required when using voice-enabled features such as:
    ```bash
    python -m stretch.app.ai_pickup --use_llm --use_voice
    ```
- **Dedicated WiFi access point**
  - Performance depends on high-bandwidth, low-latency wireless communication between the robot and the GPU computer.
  - The official [Stretch WiFi Access Point](https://hello-robot.com/stretch-access-point) provides a tested example.
- (Optional) [Stretch Dexterous Teleop Kit](https://hello-robot.com/stretch-dex-teleop-kit).
  - To use the learning-from-demonstration (LfD) code you'll need the Stretch Dexterous Teleop Kit.

## Quick-start Guide

Artificial intelligence (AI) for robots often has complex dependencies, including the need for trained models. Consequently, installing *stretch-ai* from source can be challenging.

First, you will need to install software on your Stretch robot and another computer with a GPU (*GPU computer*). Use the following link to go to the installation instructions: [Instructions for Installing Stretch AI](./docs/start_with_docker_plus_virtenv.md)

Once you've completed this installation, you can start the server on your Stretch robot.  Prior to running the script, you need to have homed your robot with `stretch_robot_home.py`. Then, run the following command:

```bash
./scripts/run_stretch_ai_ros2_bridge_server.sh
```

After this, we recommend trying the [Language-Directed Pick and Place](#language-directed-pick-and-place) demo.

#### Experimental support for Older Robots

The older model of Stretch, the Stretch RE2, did not have an camera on the gripper. If you want to use this codebase with an older robot, you can purchase a [Stretch 2 Upgrade Kit](https://hello-robot.com/stretch-2-upgrade) to give your Stretch 2 the capabilities of a Stretch 3. Alternatively, you can run a version of the server with no d405 camera support on your robot.

Note that many demos will not work with this script (including the [Language-Directed Pick and Place](#language-directed-pick-and-place) demo) and [learning from demonstration](docs/learning_from_demonstration.md). However, you can still run the [simple motions demo](examples/simple_motions.py) and [view images](#visualization-and-streaming-video) with this script.

```bash
./scripts/run_stretch_ai_ros2_bridge_server.sh --no-d405
```

#### Optional: Docker Quickstart

To help you get started more quickly, we provide two pre-built [Docker](<https://en.wikipedia.org/wiki/Docker_(software)>) images that you can download and use with two shell scripts.

On your remote machine, you can install docker as normal, then, you can start the client on your GPU computer:

```bash
./scripts/run_stretch_ai_gpu_client.sh
```

This script will download the Docker image and start the container. You will be able to run Stretch AI applications from within the container.

### Language-Directed Pick and Place

![orangecupinbox](https://github.com/user-attachments/assets/f6659e40-8ed2-410a-889e-84f8bf8d38ad)

Now that you have the server running on Stretch, we recommend you try a demonstration of language-directed pick and place.

For this application, Stretch will attempt to pick up an object from the floor and place it inside a nearby receptacle on the floor. You will use words to describe the object and the receptacle that you'd like Stretch to use.

While attempting to perform this task, Stretch will speak to tell you what it is doing. So, it is a good idea to make sure that you have the speaker volume up on your robot. Both the physical knob on Stretch's head and the volume settings on Stretch's computer should be set so that you can hear what Stretch says.

Now, on your GPU computer, run the following commands in the Docker container that you started with the script above.

You need to let the GPU computer know the IP address (#.#.#.#) for your Stretch robot.

```bash
./scripts/set_robot_ip.sh #.#.#.#
```

*Please note that it's important that your GPU computer and your Stretch robot be able to communicate via the following ports 4401, 4402, 4403, and 4404. If you're using a firewall, you'll need to open these ports.*

Next, run the application on your GPU computer:

```bash
python -m stretch.app.ai_pickup
```

It will first spend time downloading various models that it depends on. Once the program starts, you will be able to bring up a [Rerun-based GUI](https://rerun.io/) in your web browser.

![Rerun-based GUI for the ai_pickup app.](docs/images/rerun_example.png)

Then, in the terminal, it will ask you to specify an object and a receptacle. For example, in the example pictured below, the user provided the following descriptions for the object and the receptacle.

```
Enter the target object: plush rabbit toy
Enter the target receptacle: yellow chair 
```

![RabbitChair](https://github.com/user-attachments/assets/dc7c19d2-49bd-45af-95ef-42abf22be5aa)

At Hello Robot, people have successfully commanded the robot to pick up a variety of objects from the floor and place them in nearby containers, such as baskets and boxes.

Find out more about the LLM-based AI agent in its [documentation](docs/llm_agent.md). And once you're ready to learn more about Stretch AI, you can try out the [variety of applications (apps)](docs/apps.md) that demonstrate various capabilities.

## Next Steps

Check out additional documentation for ways to use Stretch AI:

- [LLM Agent](docs/llm_agent.md) -- How to use the LLM agent for language-directed pick and place
- [Add a New LLM Task](docs/adding_a_new_task.md) -- How to add a new task that can be called by an LLM
- [DynaMem](docs/dynamem.md) -- Run the LLM agent in dynamic scenes, meaning you can walk around and place objects as the robot explores
- [Data Collection for Learning from Demonstration](docs/data_collection.md) -- How to collect data for learning from demonstration
- [Embodied Question Answering](docs/eqa.md) -- Allow the robot to explore the environment and answer questions from the users about the environment.
- [Learning from Demonstration](docs/learning_from_demonstration.md)  -- How to train and evaluate policies with LfD
- [Open-Vocabulary Mobile Manipulation](docs/ovmm.md) -- Experimental code which can handle more complex language commands
- [Apps](docs/apps.md) -- List of many different apps that you can run
- [Hardware Runbook](docs/hardware_runbook.md) -- Running the LLM agent on a real robot with a remote GPU computer and a self-hosted LLM, plus troubleshooting
- [Simple API](docs/simple_api.md) -- How to use the simple API to control the robot over wireless

## Lab Setup: Running the Robot Stack on `friday`

In our lab, all robot work runs from **`friday`**: the GPU client (`ai_pickup`, perception, mapping, planning) and any SSH sessions. **`boba` is not used as a login machine any more.** We only call the LLM it serves over HTTP.

| Machine | LAN address | Role |
|---|---|---|
| `friday` | `10.1.10.77` | GPU computer: runs the Stretch AI client. SSH here. |
| Stretch RE2 (`stretch-re2-2064`) | `10.1.10.202` | Robot: runs the ROS 2 bridge server (ports 4401–4404). |
| `boba` | `10.1.10.12` | LLM server only (vLLM, model `qwen4`, HTTPS on port 443). Do not SSH here. |

### SSH to `friday`

From any machine on the lab network, including the robot, connect directly. No jump host is needed:

```bash
ssh <user>@10.1.10.77
```

To shorten this to `ssh friday`, add the following to `~/.ssh/config` on your machine:

```
Host friday
    HostName 10.1.10.77
    User <user>
```

On a new machine, copy your key once with `ssh-copy-id friday`. From outside the lab network, use your own remote-access SSH entry for `friday`; public endpoints are deliberately not listed here.

### Environment on `friday`

The `stretch_ai` conda env (Python 3.10) lives in `~/miniforge3`. It was built with the no-sudo steps in [section 3 of the hardware runbook](docs/hardware_runbook.md#3-gpu-computer-one-time-install-no-sudo), pinned to a known-good package set: torch 2.14.1 (CUDA 13.0, supports the RTX 5090), transformers 5.20.2, ultralytics 8.3.161, rerun-sdk 0.18.0. Activate it with:

```bash
source ~/miniforge3/etc/profile.d/conda.sh && conda activate stretch_ai
cd ~/stretch_ai/src
```

Keep the LLM key in `~/stretch_ai/.env` as `VLLM_API_KEY=...`, readable only by you (`chmod 600`). Git ignores `.env`.

`friday` has one RTX 5090 (32 GB). The client uses about 6–8 GB. Check `nvidia-smi` before a run, because other people's jobs can take the GPU.

### Using `boba`'s LLM from `friday`

`boba` serves its vLLM model (`qwen4`) over HTTPS behind the lab's public address, with a Let's Encrypt certificate for `<llm-host>`. The hostname is kept out of this public README; ask a lab member for it. Requests need the API key.

**Inside the lab network**, the router does not loop traffic for its own public address back in, so connections to `<llm-host>` time out. Map the name to `boba`'s LAN address instead, once per machine (needs sudo). `friday` already has this entry:

```bash
echo "10.1.10.12 <llm-host>" | sudo tee -a /etc/hosts
```

The certificate still matches, because the hostname is unchanged. Outside the lab network, no mapping is needed. A plain `https://10.1.10.12` does **not** work: the HTTPS front end chooses its certificate by hostname and drops connections that don't send one.

Load the key and point the OpenAI client at the endpoint:

```bash
set -a; source ~/stretch_ai/.env; set +a
export OPENAI_BASE_URL=https://<llm-host>/v1
export OPENAI_API_KEY=$VLLM_API_KEY
curl https://<llm-host>/v1/models -H "Authorization: Bearer $OPENAI_API_KEY"   # should list qwen4
```

### Robot bring-up

On the robot (`ssh <user>@10.1.10.202`), as described in [sections 1–2 of the hardware runbook](docs/hardware_runbook.md):

1. **Battery and runstop.** Charge the robot and release the runstop: the lit button on the head, held for about 2 s. The runbook has a one-line battery check.
2. **Home** after every power-up: `stretch_robot_home.py`. This moves the lift, arm, wrist and gripper, so make sure the lift clamp is off and the area is clear. Without homing, the bridge server exits with `Robot is not homed`.
3. **Start the bridge server** with the runbook's `docker run -d --name stretch_ai_server ...` command for robots without a D405. It takes 30–60 s before ports 4401–4404 start streaming.
4. **Stop it after every session or aborted run:** `docker rm -f stretch_ai_server`. The robot's `goto_controller` keeps driving to its last goal after a client dies. To restart, remove and re-create the whole container. Don't kill only the server node inside it.

On the lab LAN the robot's full image stream (about 40 Mbit/s) reaches `friday` with about 10 ms of lag. If the client is ever on a slow link, such as across the internet, add `-e STRETCH_MAX_IMAGE_RATE_HZ=4` to the `docker run` command. This caps both image streams at 4 frames/s (about 11 Mbit/s), so frames don't queue up and arrive seconds late.

### Rerun visualizer

The client logs to a Rerun viewer on `friday`. `friday` has no display, so run Rerun's web viewer there once per boot and leave it running. It keeps logged data in memory, up to the 4 GB limit, so you can connect after a run and still see it:

```bash
# on friday, in the stretch_ai env
nohup rerun --web-viewer --bind 127.0.0.1 --port 9876 \
      --web-viewer-port 9091 --ws-server-port 9878 --server-memory-limit 4GB \
      > ~/rerun_viewer.log 2>&1 &
```

To view it from your laptop, forward the two web ports:

```bash
ssh -N -L 9091:localhost:9091 -L 9878:localhost:9878 friday
```

then open:

```
http://localhost:9091/?url=ws://localhost:9878&renderer=webgl
```

* **Use the full URL.** Without `?url=ws://...`, the viewer has no data source and stays on "loading". Without `&renderer=webgl`, newer Chrome fails with a WebGPU `maxInterStageShaderComponents` error.
* **VS Code port forwarding works too**, but its "Open in Browser" drops the query string. Also check the PORTS tab: if 9091 or 9878 was taken on your laptop, VS Code picks another local port, and the URL must use those ports.
* Restart the viewer to clear old runs, or use the viewer's own controls.

### Smoke test without moving the base

`stretch.app.look_around` exercises the whole pipeline while the base stays still, which is useful when the robot is tethered. It sweeps the head, runs detection and SigLIP features on every view, builds the 3D map, logs to Rerun, and prints the objects it found and how far the base moved (should be 0). With `--llm` it also prints an LLM plan without executing it:

```bash
python -m stretch.app.look_around --robot_ip 10.1.10.202 --llm --llm_model qwen4
```

A typical run takes about 35 s per sweep and finds around 95 objects in the lab. The first run on a new machine also downloads YOLOE and SigLIP, a few GB.

### Running the agent

```bash
python -m stretch.app.ai_pickup --robot_ip 10.1.10.202 --use_llm --llm openai \
    --llm_model qwen4 --match_method class --open_loop
```

* `--open_loop` is required: this RE2 has no gripper camera.
* `--match_method class` avoids grabbing lookalikes, such as a cabinet for a chair.
* The map only covers about 2 m (`max_depth: 2.0`). For farther targets, say "Explore for 3 steps, then find X".
* While the robot is tethered by a cable, keep motion short with `--radius 1.5`, or stick to the smoke test above.

## Development

Clone this repo on your Stretch and PC, and install it locally using pip with the "editable" flag:

```
cd stretch_ai/src
pip install -e .[dev]
pre-commit install
```

Then follow the quickstart section. See [CONTRIBUTING.md](CONTRIBUTING.md) for more information. There is some information on how to [debug](docs/debug.md) and [update](docs/update.md) the codebase.

You can test out most code in the [simulation](docs/simulation.md) environment, which is a good way to test code without needing a robot.

### Updating Code on the Robot

See the [update guide](docs/update.md) for more information. Code installed from git must be updated manually, including code from this repository.

You can also pull the latest docker image on the robot with the following command:

```bash
./scripts/run_stretch_ai_ros2_bridge_server.sh --update
```

### Building Docker Images

Docker build and other instructions are located in the [docker guide](docs/docker.md). Generally speaking, from the root of the project, you can run the docker build process with:

```
docker build -t stretch-ai_cuda-11.8:latest .
```

See the [docker guide](docs/docker.md) for more information and troubleshooting advice.

## Acknowledgements

Parts of this codebase were derived from the Meta [HomeRobot](https://github.com/facebookresearch/home-robot) project, and is licensed under the [MIT license](META_LICENSE). We thank the Meta team for their contributions.

The [stretch_ros2_bridge](src/stretch_ros2_bridge) package is based on the [OK robot](https://github.com/ok-robot/ok-robot) project's [Robot Controller](https://github.com/NYU-robot-learning/robot-controller/), and is licensed under the [Apache 2.0 license](src/stretch_ros2_bridge/LICENSE).

We use [LeRobot from HuggingFace](https://github.com/huggingface/lerobot) for imitation learning, though we use [our own fork](https://github.com/hello-robot/lerobot).

## License

This code is licensed under the Apache 2.0 license. See the [LICENSE](LICENSE) file for more information.
