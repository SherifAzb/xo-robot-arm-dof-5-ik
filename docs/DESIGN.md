# Design

## Vision
Each frame is split into colour channels. A pixel is red or green when that channel clearly dominates the other two. The masks are eroded to remove noise, and pixels are counted inside a box around each calibrated point. The green cube must sit still for 10 frames before the arm picks it.

## Game AI
Minimax searches the whole game tree, preferring faster wins and slower losses. Difficulty is the chance of deliberately playing a weaker move: easy 45%, medium 20%, hard 0%.

## Inverse kinematics
- The base angle is `atan2(y, x)`.
- Shoulder, elbow and wrist form a three-link planar arm, solved with the law of cosines.
- The gripper points straight down when possible and tilts only as much as needed.
- Each joint maps angle to servo value linearly, from two reference points.
- Pick and place follow straight vertical paths to avoid knocking cubes.

| Parameter | Value (cm) |
|---|---|
| Shoulder height | 6.5 |
| Upper arm | 13 |
| Forearm | 13 |
| Wrist to grip point | 10 |

## Serial protocol (9600 baud)

| Message | Direction | Meaning |
|---|---|---|
| `M v1 v2 v3 v4 v5 v6` | PC → Arduino | Move all six servos |
| `done` | Arduino → PC | Move finished |
| `ready` | Arduino → PC | Board started or restarted |
| `q a w s e d r f t g y h` | PC → Arduino | Nudge one servo by 5 |
| `p` | PC → Arduino | Print current positions |

The firmware limits every value to 60–620 and moves one count at a time.
