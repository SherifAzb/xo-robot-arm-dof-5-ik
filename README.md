# X-O Playing Robotic Arm

A 5-DOF robotic arm that plays X-O (tic-tac-toe) against a person. A webcam watches the board, OpenCV reads the red and green cubes, minimax chooses the arm's reply, inverse kinematics turns the chosen square into servo angles, and an Arduino UNO drives six servos through a PCA9685.

Robotics course project, Faculty of Computers & AI, Benha University.

<p align="center">
  <img src="media/arm-holding-cube.jpg" width="45%" alt="The arm holding the green cube">
  <img src="media/setup.jpg" width="45%" alt="The full setup">
</p>

## What it is

The arm stands on a wooden base with a USB camera fixed above a 3×3 board. The person plays red cubes, the arm plays green ones, and the green cubes wait in a stock spot beside the board. After each human move the program reads the board from the camera image, works out its reply with minimax, and places a green cube on the square it chose.

Everything runs on a laptop. Python reads the camera and keeps the game state; the Arduino only receives servo positions over USB serial.

## Gallery

| Camera view | Picking the cube | Top view |
|---|---|---|
| <img src="media/camera-view.jpg" width="260" alt="Camera view with board squares"> | <img src="media/gripper-pick.jpg" width="260" alt="Gripper picking the cube"> | <img src="media/top-view.jpg" width="260" alt="Top view of the board"> |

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
2. When the board stays still for 5 seconds, the move is registered.
3. The program picks its reply with minimax, preferring faster wins and slower losses. Difficulty is the chance of deliberately playing a weaker move: easy 45%, medium 20%, hard 0%.
4. The green cube is placed on spot 10, and the arm picks it and puts it on the chosen square.

- **Vision:** a pixel counts as red or green when that colour channel clearly dominates the other two, so detection survives changing light. The masks are eroded to drop noise, and pixels are counted inside a box around each calibrated square.
- **Inverse kinematics:** the base angle comes from `atan2(y, x)`; shoulder, elbow and wrist are solved as a three-link planar arm with the law of cosines. The gripper points straight down when it can and tilts only as far as it must. Each joint angle maps to a servo value linearly between two reference points.
- **Motion:** pick and place follow straight vertical paths so the arm does not knock the cubes, and the firmware moves one servo count at a time.
- **Window:** `xo_gui.py` shows the camera view, the board, the score and the controls, in Arabic or English.

## Hardware

<img src="media/parts.jpg" width="600" alt="Parts before assembly">

| Part | Qty | Role |
|---|---|---|
| 5-DOF metal arm kit (LampaTronics, 3D-printed body) | 1 | Mechanics |
| MG995 servo | 3 | Base, shoulder, elbow |
| MG90S servo | 3 | Wrist, wrist rotate, gripper |
| Arduino UNO R3 | 1 | Receives serial commands |
| PCA9685 16-channel driver | 1 | Servo PWM signals |
| 5 V 10 A power supply (S-720-5) | 1 | Servo power |
| 1000 µF 16 V capacitor | 1 | Smooths voltage dips |
| Fuse and switch | 1 each | Protection and power cut-off |
| Rapoo C200 USB camera (720p) | 1 | Watches the board |
| Fixed lamp | 1 | Steady lighting for colour detection |
| Jumper wires, breadboard, DC jack | | Connections |
| Laptop, 3×3 board, red cubes, one green cube | | Software and game |

More detail: [docs/HARDWARE.md](docs/HARDWARE.md).

## Wiring

The full diagram is in [docs/wiring-diagram.png](docs/wiring-diagram.png) and [docs/wiring-diagram.pdf](docs/wiring-diagram.pdf).

[<img src="docs/wiring-diagram.png" width="600" alt="Wiring diagram: Arduino, PCA9685, power supply, servos">](docs/wiring-diagram.pdf)

| From | To |
|---|---|
| Arduino A4 (SDA) / A5 (SCL) | PCA9685 SDA / SCL |
| Arduino 5V | PCA9685 VCC (logic) |
| Arduino GND | PCA9685 GND |
| 5 V supply + / − (through fuse and switch, capacitor across the supply) | PCA9685 V+ / GND |
| Arduino USB | Laptop |

| Arduino side | PCA9685 side |
|---|---|
| <img src="media/wiring-arduino.jpg" width="300" alt="Arduino pins"> | <img src="media/wiring-pca9685.jpg" width="300" alt="PCA9685 pins"> |

Channel 0 is unused.

| Channel | Joint |
|---|---|
| 1 | Base |
| 2 | Shoulder |
| 3 | Elbow |
| 4 | Wrist rotate |
| 5 | Wrist up/down |
| 6 | Gripper |

> Do not power the servos from the Arduino. If the program reports that the Arduino restarted during a move, the servo supply is almost certainly too weak. The supply is mains-powered; keep hands away from the 220 V side and never touch it while the arm is on.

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
docs/                        Hardware, wiring, calibration and design notes
media/                       Photos
```

## How to run

You need the assembled arm (see [hardware](docs/HARDWARE.md)), a webcam fixed above the board, Python 3 and the Arduino IDE. The tools are written for Windows.

1. In the Arduino IDE, install **Adafruit PWM Servo Driver Library**, then upload `firmware/arm_firmware_ch1/arm_firmware_ch1.ino`. Close the Serial Monitor afterwards.
2. Install the Python packages:
   ```bash
   pip install -r requirements.txt
   ```
3. Run everything from inside `software/`, because the config files are loaded from the current folder:
   ```bash
   cd software
   python xo_gui.py        # Arabic interface
   python xo_gui.py en     # English interface
   ```

The included JSON files are calibrated for this arm and camera. On another setup, [calibrate](docs/CALIBRATION.md) before playing. Keep your hands away from the arm while it moves.

### Command-line options

```bash
python xo_vision.py level=hard   # easy | medium | hard
python xo_vision.py mistake=30   # exact mistake percentage
python xo_vision.py grip=415     # grip strength
python xo_vision.py noverify     # skip the camera check after placing
python xo_vision.py noik         # use taught poses (teach them first)
```

## Project status

The arm plays: the camera reads the board, minimax chooses the move, inverse kinematics carries the green cube to the square, and a full game runs from the window. Still being tuned: the grip value (a cube can slip in the gripper) and the final servo power line, with the fuse, switch and capacitor, before the setup is used for a full game.

## Documentation

- [Hardware and wiring](docs/HARDWARE.md)
- [Calibration guide](docs/CALIBRATION.md)
- [Design: vision, AI, kinematics and protocol](docs/DESIGN.md)

The source files include detailed comments in Egyptian Arabic.

## Team

Team project, Faculty of Computers & AI, Benha University.

<img src="docs/team.jpg" alt="The X-O Playing Robotic Arm team" width="700">

- تنسيم جمال عبد العليم، سكشن ١
- جني رضا محمد عطية، سكشن ١
- جني هاني عبد اللطيف، سكشن ١
- روان باسم محمد، سكشن ٢
- سلمي محمد حمدان، سكشن ٢
- سيما داود محمد، سكشن ٢
- شريف ايمن السيد، سكشن ٢
- طه اشرف طه، سكشن ٢

## Contact

Sherif Azb, for questions about the project or the code:

- GitHub: [@SherifAzb](https://github.com/SherifAzb)
- LinkedIn: [sherifazb](https://www.linkedin.com/in/sherifazb)
- Email: [sherifaymanazb@gmail.com](mailto:sherifaymanazb@gmail.com)

## بالعربي

دراع روبوت حقيقي بيلعب XO قدامك: الكاميرا بتشوف اللوحة، والبرنامج بيختار الحركة، والـ Inverse Kinematics بيحسب زوايا السيرفوهات، والأردوينو بيحرك الدراع. شرح التشغيل فوق، وتعليق الكود كله بالمصري.
