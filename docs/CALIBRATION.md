# Calibration

Run all commands from `software/`. Redo these steps if the arm, board or camera moves.

| Step | Command | Result |
|---|---|---|
| 1. Mark squares 1–9 and spot 10 on the camera image | `python grid_points.py` (press `s` to save) | `xo_points.json` |
| 2. Enter measurements and pose the arm in 4 reference shapes | `python ik_setup.py` | `ik_config.json` |
| 3. Fine-tune each position | `python ik_setup.py tune` (or `tune 5`, `tune pick`) | `ik_config.json` |
| 4. Find a grip that holds without straining the servo | `python grip_test.py 410` (lower = tighter) | Use as `grip=NNN` |

The grip value in `xo_vision.py` defaults to 420.

## Without inverse kinematics

Poses can be taught by hand instead:

```bash
python xo_vision.py teachpick
python xo_vision.py teachcells          # or: teachcells cell=5
python xo_vision.py noik
```
