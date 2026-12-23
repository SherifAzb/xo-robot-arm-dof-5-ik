# XO Robot Arm 🤖❌⭕

A real 5-DOF robotic arm that plays Tic-Tac-Toe against a person. A camera reads the board, a minimax algorithm chooses the reply, inverse kinematics turns board positions into servo values, and an Arduino moves the arm.

Robotics course project, Computer Science & AI, Benha University.

<p align="center">
  <img src="media/arm-holding-cube.jpg" width="45%" alt="The arm holding the green cube">
  <img src="media/setup.jpg" width="45%" alt="The full setup">
</p>

## Gallery

| Camera view | Picking the cube | Top view |
|---|---|---|
| <img src="media/camera-view.jpg" width="260" alt="Camera view with board squares"> | <img src="media/gripper-pick.jpg" width="260" alt="Gripper picking the cube"> | <img src="media/top-view.jpg" width="260" alt="Top view of the board"> |

## Features

- **Computer vision:** detects the player’s red cubes and the arm’s green cube with OpenCV.
- **Game AI:** minimax with three difficulty levels (easy, medium, hard).
- **Inverse kinematics:** reaches each square from (x, y, z) coordinates, with safe servo limits.
- **Self-checking:** verifies that the cube was picked up and that it reached its square, and retries if not.
- **Desktop GUI:** live camera view, board, score and controls, in Arabic or English.
- **Calibration tools:** camera points, kinematics setup, per-square tuning and grip strength.

## How it works

```mermaid
flowchart LR
    CAM[Camera] --> VIS[Vision<br>xo_vision.py]
    VIS --> AI[Minimax]
    AI --> IK[Inverse kinematics<br>arm_ik.py]
    IK -- "USB serial, 9600 baud" --> ARD[Arduino]
    ARD -- I2C --> PCA[PCA9685]
    PCA -- PWM --> ARM[6 servos]
    GUI[xo_gui.py] <--> VIS
```

1. The player puts a red cube on a square.
2. After the board stays still for 5 seconds, the move is registered.
3. The program picks its reply.
4. The player puts the green cube on spot 10, and the arm places it in the chosen square.

## Repository structure

```
firmware/arm_firmware_ch1/   Arduino sketch
software/
  xo_gui.py                  Game with a window (start here)
  xo_vision.py               Vision, game logic and arm moves (terminal version)
  arm_ik.py                  Inverse and forward kinematics, serial helpers
  ik_setup.py                Kinematics setup and fine-tuning
  grid_points.py             Mark the board squares on the camera image
  grip_test.py               Find a safe grip value
  ik_config.json             Arm measurements and calibration
  xo_points.json             Square positions in camera pixels
docs/                        Hardware, calibration and design notes
media/                       Photos
```

## Quick start

**You need:** the assembled arm (see [hardware](docs/HARDWARE.md)), a webcam fixed above the board, Python 3 and the Arduino IDE. The tools are designed for Windows.

1. In the Arduino IDE, install **Adafruit PWM Servo Driver Library**, then upload `firmware/arm_firmware_ch1/arm_firmware_ch1.ino`. Close the Serial Monitor afterwards.
2. Install the Python packages:
   ```bash
   pip install -r requirements.txt
   ```
3. Run everything **from inside `software/`**, because the config files are loaded from the current folder:
   ```bash
   cd software
   python xo_gui.py        # Arabic interface
   python xo_gui.py en     # English interface
   ```

> ⚠️ The included JSON files are calibrated for our arm and camera. On another setup, [calibrate](docs/CALIBRATION.md) before playing. Keep your hands away from the arm while it moves.

## Command-line options

```bash
python xo_vision.py level=hard   # easy | medium | hard
python xo_vision.py mistake=30   # exact mistake percentage
python xo_vision.py grip=415     # grip strength
python xo_vision.py noverify     # skip the camera check after placing
python xo_vision.py noik         # use taught poses (teach them first)
```

## Documentation

- [Hardware and wiring](docs/HARDWARE.md)
- [Calibration guide](docs/CALIBRATION.md)
- [Design: vision, AI, kinematics and protocol](docs/DESIGN.md)

The source files include detailed comments in Egyptian Arabic.

## بالعربي

دراع روبوت حقيقي بيلعب XO قدامك: الكاميرا بتشوف اللوحة، والبرنامج بيختار الحركة، والـ Inverse Kinematics بيحسب زوايا السيرفوهات، والأردوينو بيحرك الدراع. شرح التشغيل فوق، وتعليقات الكود كلها بالمصري.
