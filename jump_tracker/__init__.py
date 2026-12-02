"""
jump_tracker
============

Proposed system of the project: a rope jump counter that tracks the right
(blue) shoe with a bounding box and counts jumps in real time. It only
starts after the security block (lse_auth) has unlocked the system.

Classical computer vision only (no deep learning), as in Labs 1 and 5:

    frame -> blue mask (HSV, Lab 1) -> meanShift + Kalman (Lab 5)
    -> height of the shoe over the ground -> jump counter -> overlay

Each stage lives in its own module so it can be tested in isolation.
"""

__all__ = ["config"]