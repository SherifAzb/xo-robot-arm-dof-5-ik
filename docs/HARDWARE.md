# Hardware

<img src="../media/parts.jpg" width="600" alt="Parts before assembly">

| Part | Qty | Role |
|---|---|---|
| [LampaTronics 5-DOF arm kit](https://lampatronics.com/product/robotic-arm-5-dof-full-kit-with-motor), 3D-printed body | 1 | Mechanics |
| MG995 servo | 3 | Base, shoulder, elbow |
| MG90S servo | 3 | Wrist, wrist rotate, gripper |
| Arduino UNO R3 | 1 | Receives serial commands |
| PCA9685 16-channel driver | 1 | Servo PWM signals |
| 5 V 10 A power supply | 1 | Servo power |
| 1000 µF 16 V capacitor | 1 | Smooths voltage dips |
| Fuse and switch | 1 each | Protection and power cut-off |
| Rapoo C200 USB camera (720p) | 1 | Watches the board |
| Fixed lamp | 1 | Steady lighting for colour detection |
| Jumper wires, breadboard, DC jack | | Connections |
| Laptop, 3×3 board, red cubes, one green cube | | Software and game |

## Wiring

The full diagram is in [wiring-diagram.png](wiring-diagram.png) and [wiring-diagram.pdf](wiring-diagram.pdf).

[<img src="wiring-diagram.png" width="500" alt="Wiring diagram">](wiring-diagram.pdf)

| From | To |
|---|---|
| Arduino A4 (SDA) / A5 (SCL) | PCA9685 SDA / SCL |
| Arduino 5V | PCA9685 VCC (logic) |
| Arduino GND | PCA9685 GND |
| 5 V supply + / − (through fuse and switch, capacitor across the supply) | PCA9685 V+ / GND |
| Arduino USB | Laptop |

| Arduino side | PCA9685 side |
|---|---|
| <img src="../media/wiring-arduino.jpg" width="300" alt="Arduino pins"> | <img src="../media/wiring-pca9685.jpg" width="300" alt="PCA9685 pins"> |

## Servo channels

Channel 0 is unused.

| Channel | Joint |
|---|---|
| 1 | Base |
| 2 | Shoulder |
| 3 | Elbow |
| 4 | Wrist rotate |
| 5 | Wrist up/down |
| 6 | Gripper |

> Do not power the servos from the Arduino. If the program reports that the Arduino restarted during a move, the servo supply is almost certainly too weak.
