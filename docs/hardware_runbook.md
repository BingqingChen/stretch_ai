# Hardware Runbook: Stretch + Remote GPU + Self-Hosted LLM

This guide covers running the LLM agent (`stretch.app.ai_pickup`) on a real Stretch, with perception and planning on a separate GPU computer and a self-hosted, OpenAI-compatible LLM (for example vLLM). It was written while bringing up a **Stretch 2 (RE2) without a D405 gripper camera**, and it includes the problems hit along the way and how to fix them.

Several fixes referenced below (transformers v5 SigLIP, `explore(N)`, class matching, `--llm_model`) were made on the `fix/re2-llm-agent` branch and may not be in upstream `main` yet.

Throughout, replace:

| Placeholder | Meaning |
|---|---|
| `<robot-ip>` | IP address of the Stretch |
| `<gpu-host>` | hostname or IP of the GPU computer |
| `<user>` | your login on the GPU computer |
| `<llm-port>` | port of your OpenAI-compatible LLM server |
| `<model-name>` | model name served by that server (see `/v1/models`) |

## How the pieces fit

```
 Stretch (robot)                                GPU computer
 ┌───────────────────────────────┐   ZMQ        ┌──────────────────────────────────────┐
 │ Docker: stretch-ai-ros2-bridge │◄────────────►│ python -m stretch.app.ai_pickup      │
 │  stretch_driver, cameras,      │ 4401-4404   │  perception (YOLOE, SigLIP) on GPU   │
 │  goto_controller, ZMQ server   │             │  voxel map, planner, executor        │
 └───────────────────────────────┘             │        │ HTTP            │ SDK :9876  │
                                                │        ▼                 ▼            │
                                                │  LLM server (vLLM)   Rerun web viewer │
                                                └──────────────────────────────────────┘
```

* Ports **4401–4404** must be open from the GPU computer to the robot.
* The robot side only runs drivers and the ZMQ bridge. Everything heavy runs on the GPU computer.

## 1. Robot: before every session

### Battery

Charge the robot **before** a session and keep the charger nearby. A low battery is the most common cause of runstops that look random:

* The runstop trips when the motors take load (driver start, base rotation, driving). There is no alert while the robot sits idle.
* At about 10.1 V the power board raises `low_voltage_alert` and runstops the robot mid-motion.
* A short top-up does not last. In one session the battery went from 12.15 V to 10.1 V in about 30 minutes of driving.

Start at ≥ 12 V, ideally fully charged. Check from the robot's shell, while the bridge server is **not** running:

```bash
python3 -c "
import stretch_body.pimu as p
m = p.Pimu(); m.startup(); m.pull_status(); s = m.status
print('runstop:', s['runstop_event'], '| voltage:', round(s['voltage'], 2),
      '| low_voltage_alert:', s['low_voltage_alert'], '| charger:', s.get('charger_connected'))
m.stop()"
```

`stretch_system_check.py` also reports battery voltage, comms, actuators and sensors. It does not move the robot.

### Runstop

The runstop is the **lit round button on top of the head**, next to the head camera.

* **Blinking** means the robot is runstopped.
* **To release it, press and hold for about 2 seconds** until it stays solid.
* A single short press runstops the robot. Be careful when adjusting the head camera.

### Homing

Home the robot after it powers up. Homing moves every joint through its range, so clear the area first:

```bash
stretch_robot_home.py
```

## 2. Robot: start the bridge server

The usual entry point is:

```bash
./scripts/run_stretch_ai_ros2_bridge_server.sh            # robots with a D405 gripper camera
./scripts/run_stretch_ai_ros2_bridge_server.sh --no-d405  # robots without one (e.g. RE2)
```

Check for a D405 with `lsusb | grep -i realsense`. A robot with only the head camera lists only the D435i.

### RE2 / robots without the dexterous wrist

At the time of writing, the published `hellorobotinc/stretch-ai-ros2-bridge:latest` image was built from an old version of the bridge. That version assumes a wrist with roll and pitch. On a robot without one, the server's command thread crashes on the first command with

```
KeyError: 'joint_wrist_roll'
```

The client then hangs, for example at `Timeout waiting for gripper to open` / `Sending arm to home...`. Current `main` handles this. Until the image is rebuilt, run the image with your checkout's code mounted over it (read-only):

```bash
R=$HOME/stretch_ai/src
SP=/home/hello-robot/ament_ws/install/stretch_ros2_bridge/lib/python3.10/site-packages/stretch_ros2_bridge

docker run -d --name stretch_ai_server \
    --net=host --privileged=true -v /dev:/dev --device /dev/snd \
    -e DISPLAY=$DISPLAY -v /tmp/.X11-unix:/tmp/.X11-unix -v /run/dbus/:/run/dbus/:rw -v /dev/shm:/dev/shm \
    --group-add=audio \
    -v $HOME/stretch_user:/home/hello-robot/stretch_user_copy \
    -v $R/stretch:/home/hello-robot/stretch_ai/src/stretch:ro \
    -v $R/stretch_ros2_bridge/stretch_ros2_bridge:$SP:ro \
    -e HELLO_FLEET_ID=$HELLO_FLEET_ID \
    hellorobotinc/stretch-ai-ros2-bridge:latest \
    bash -c "source /home/hello-robot/.bashrc; cp -rf /home/hello-robot/stretch_user_copy/* /home/hello-robot/stretch_user; export HELLO_FLEET_ID=$HELLO_FLEET_ID; ros2 launch stretch_ros2_bridge server_no_d405.launch.py"
```

Notes:

* This runs detached (`-d`). The stock script uses `docker run -it`, which needs an interactive terminal.
* There is no `--rm`, so the logs survive if the container exits: `docker logs stretch_ai_server`. Remove it before the next start with `docker rm -f stretch_ai_server`.
* The stock script also mounts a calibrated URDF from `~/ament_ws/...`. That path does not exist on robots still running ROS 1 (Noetic). It is left out above, so the image's built-in URDF is used.

### Check that the server is healthy

```bash
docker logs stretch_ai_server 2>&1 | grep -E "Using robot model|\.\.done|SEND MINIMAL STATE|RuntimeError|Runstop activated"
docker exec stretch_ai_server bash -lc 'source ~/.bashrc >/dev/null 2>&1; ros2 topic echo --once /is_runstopped'
```

You want `Using robot model: re2` (or your model), `..done.` after the camera wait, `SEND MINIMAL STATE`, and `/is_runstopped` = `false`. If the server exits with `RuntimeError: Robot is runstopped`, see [Troubleshooting](#troubleshooting).

### Stopping safely

The robot-side `goto_controller` **keeps driving toward the last base goal** even after the GPU-side client exits. If the robot is runstopped with a goal pending, releasing the runstop makes it drive there on its own. So whenever a run is aborted (crash, runstop, kill), stop the client first and then the server:

```bash
docker stop stretch_ai_server
```

## 3. GPU computer: one-time install (no sudo)

`install.sh` begins with `sudo apt-get install` for audio packages. Without sudo, take PortAudio and ffmpeg from conda-forge instead:

```bash
# Miniforge in your home directory
wget -O /tmp/miniforge.sh https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh
bash /tmp/miniforge.sh -b -p ~/miniforge3
source ~/miniforge3/etc/profile.d/conda.sh

mamba create -y -n stretch_ai -c conda-forge python=3.10 portaudio ffmpeg libsndfile
conda activate stretch_ai

git clone --recursive https://github.com/hello-robot/stretch_ai.git ~/stretch_ai
cd ~/stretch_ai
python -m pip install setuptools==69.5.1
CFLAGS="-I$CONDA_PREFIX/include" LDFLAGS="-L$CONDA_PREFIX/lib" python -m pip install -e ./src[dev]
(cd third_party/segment-anything-2 && SAM2_BUILD_CUDA=0 python -m pip install -e . --no-build-isolation)
python -m pip uninstall -y av
```

Notes:

* **Recent GPUs (e.g. RTX 50-series / Blackwell, `sm_120`)** need a recent PyTorch CUDA build. The `torch>=2.6` requirement resolves to one from PyPI. Check with `python -c "import torch; print(torch.cuda.get_arch_list())"`.
* **Sharing the GPU computer:** pin stretch_ai to a free GPU with `CUDA_VISIBLE_DEVICES=<n>` on every command, including quick tests. Inside the process that GPU appears as `cuda:0`.
* **transformers v5:** the SigLIP encoders need the `as_embedding_tensor` fix (in `stretch/perception/encoders/base_encoder.py`). Without it, mapping crashes with `'BaseModelOutputWithPooling' object has no attribute 'norm'`.
* The first run downloads YOLOE, MobileCLIP, SigLIP (a few GB) and the Piper voice. Later runs use the cache.

Point the GPU computer at the robot:

```bash
./scripts/set_robot_ip.sh <robot-ip>
```

## 4. LLM: a self-hosted OpenAI-compatible server

`--llm openai` uses the OpenAI Python SDK. The SDK reads its endpoint and key from the environment, so it works with vLLM and similar servers. Put these in `~/.bashrc` on the GPU computer:

```bash
export OPENAI_BASE_URL=http://127.0.0.1:<llm-port>/v1
export OPENAI_API_KEY=<the server's --api-key>
```

`~/.bashrc` is usually not read by non-interactive shells, such as commands run over `ssh host '...'`. Use `bash -ic '...'` there.

Find the served model name:

```bash
curl -s -H "Authorization: Bearer $OPENAI_API_KEY" $OPENAI_BASE_URL/models
```

Pass the name with `--llm_model <model-name>`. Reasoning models served without a reasoning parser (e.g. Qwen3) return `<think>…</think>`; the OpenAI client strips it before parsing.

Dry-run the language part without the robot:

```bash
python - <<'EOF'
from stretch.llms import PickupPromptBuilder, get_llm_client
p = PickupPromptBuilder()
c = get_llm_client("openai", prompt=p, model="<model-name>")
print(p.parse_response(c("Go to the green chair.")))
EOF
```

## 5. Rerun viewer on a headless GPU computer

`ai_pickup` tries to open a desktop Rerun window, which fails without a display (`winit ... neither WAYLAND_DISPLAY nor ... DISPLAY is set`). Instead, start a standalone web viewer first. `ai_pickup` connects to whatever is listening on the SDK port 9876 instead of spawning its own:

```bash
rerun --web-viewer --bind 127.0.0.1 --port 9876 \
      --web-viewer-port 9091 --ws-server-port 9878 --server-memory-limit 4GB
```

(Pick other ports if 9091/9878 are taken. The default web-viewer port 9090 is often used by Prometheus.)

It is bound to `127.0.0.1` because Rerun has no authentication. From the computer with your browser, forward both ports:

```bash
ssh -N -L 9091:localhost:9091 -L 9878:localhost:9878 <user>@<gpu-host>
```

then open `http://localhost:9091/?url=ws://localhost:9878`.

## 6. Running the agent

```bash
CUDA_VISIBLE_DEVICES=<n> python -m stretch.app.ai_pickup \
    --robot_ip <robot-ip> --use_llm \
    --llm openai --llm_model <model-name> \
    --match_method class --debug_llm
```

Type instructions at the `You:` prompt. To drive it headless (e.g. under `nohup`), feed stdin from a named pipe that stays open:

```bash
mkfifo /tmp/pickup_in
nohup sleep 86400 > /tmp/pickup_in &                   # keeps the pipe open
nohup python -m stretch.app.ai_pickup ... < /tmp/pickup_in > ~/pickup_run.log 2>&1 &

echo "Go to the green chair." > /tmp/pickup_in
echo quit > /tmp/pickup_in                             # exits cleanly and stops the robot
```

`quit` is also passed through the LLM. It sometimes adds a `wave()` before exiting.

### Choosing the matching method

`find(X)` ranks every mapped object by SigLIP similarity to the text `X`, then accepts the first candidate that matches and is reachable.

* `--match_method feature` (the default) accepts any object whose similarity is above `feature_match_threshold` (0.08 in `default_planner.yaml`). That bar is low. In practice it accepted a cabinet and a sink as "door", and a green floor patch as "green chair", and the robot "succeeded" by staying next to them.
* `--match_method class` (recommended) only accepts objects whose **detector label** matches, e.g. `chair` / `office_chair` for "green chair". Candidates are still tried in order of similarity to the full text, so a description like "green chair" still prefers the green one. If nothing matches, the robot explores frontiers instead of settling.

### Writing instructions

* The pickup prompt's actions are `pickup`, `place`, `find`, `explore`, `say`, `go_home`, `hand_over`, `wave`, `nod_head`, `shake_head`, `avert_gaze`, `take_picture`, `take_ee_picture` and `quit`. "Go to X" becomes `find(X)`.
* **Only objects within 2 m of the camera are mapped** (`max_depth: 2.0`). From the middle of a room a target is often too far. Either start the robot near the target, or explore first. The LLM only emits `explore` if you ask for it explicitly:

  > Explore for 3 steps, then find the door.

  which plans `explore(3)`, then `find(door)`.
* Each launch starts a fresh map from wherever the robot is, and `--radius` (default 3 m) is measured from there.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Server log `KeyError: 'joint_wrist_roll'`; client hangs at `Timeout waiting for gripper to open` / `Sending arm to home...` | Old bridge in the Docker image, robot has no wrist roll/pitch | Mount current code over the image ([section 2](#re2--robots-without-the-dexterous-wrist)) |
| Server exits `RuntimeError: Robot is runstopped`; head button blinking again seconds after release; driver logs `Runstop activated` | Low battery: the runstop trips when the motors take load | Charge to ≥ 12 V. Check `low_voltage_alert` and the voltage ([section 1](#battery)) |
| Robot stops mid-task, client prints `Timeout waiting for block with step id = N`, task still reports success | Runstop (often battery) during a motion step | Stop client and server, check battery and runstop. `go_to_object` reports success even after a timed-out step |
| `'BaseModelOutputWithPooling' object has no attribute 'norm'` during the first scan | transformers v5 changed SigLIP's `get_*_features` return type | Use the `as_embedding_tensor` fix |
| `explore(3)` missing from the parsed plan, or `AttributeError: ... has no attribute 'explore'` | Parser only accepted `explore()`, and the executor called a method that doesn't exist | Fixed in `pickup_prompt.py` / `pickup_executor.py` |
| After `explore`, log loops on `Could not recover from invalid start state` and the robot never moves | Exploring with an empty map | Executor now does a 360° scan first if the map is empty |
| Robot reports success but barely moves; log shows `Already within reach of object!` | Feature matching accepted a nearby lookalike | Use `--match_method class`. Check the ranked candidates in the log |
| Class matching says `No green chair found` although a chair is mapped | Old early break at the first wrong-class candidate, or the target text not contained in the detector label | Fixed in `search_for_object.py` |
| Target object never appears in the candidates | Out of range (>2 m) or out of view during the scan | Start closer, or "Explore for N steps, then find X" |
| `winit ... DISPLAY is set` / `Failed to connect to Rerun server at 127.0.0.1:9876` | No display on the GPU computer | Start the standalone web viewer ([section 5](#5-rerun-viewer-on-a-headless-gpu-computer)). The run continues without it |
| RealSense `Depth stream start failure` at server start | Camera or cable disturbed | Usually recovers (`..done.` after `Waiting for depth camera images`). Otherwise reseat the USB cable |
| `Your GPT model: <model-name> ... recommended GPT models` | Informational | Harmless with a self-hosted model |
| `Found a toy on the floor at tensor(...)` | Hard-coded debug text. The tensor is the camera pose of the instance's best view, not the object position | Ignore |

## Safety checklist

* Clear about 1 m around the robot for scans and 3 m (the exploration radius) for `find`/`explore`.
* Keep the head runstop button in reach, and don't lean on the head while the robot is moving.
* After any aborted run, stop the client **and** `docker stop stretch_ai_server` before releasing a runstop.
* Watch the battery. Several "random" runstops in a row usually mean it is time to charge.
