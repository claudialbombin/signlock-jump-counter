"""
Paths and tuning thresholds of the jump counter block.
Camera settings are not repeated here: video_source.py uses lse_auth's Camera.
"""

import os

# Paths
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIDEOS_DIR = os.path.join(PROJECT_ROOT, "pasos", "tracker", "videos_referencia")   # reference clips (not in git)
RESULTS_DIR = os.path.join(PROJECT_ROOT, "pasos", "tracker", "results")            # plots and videos (not in git)

# Light-blue shoe in HSV (Lab 1). S starts at 30 because the shoes are pale;
# white trousers, wall and floor have S ~0
HSV_LOWER = (95, 30, 80)
HSV_UPPER = (125, 255, 255)

# Rows above SEARCH_TOP * height are ignored (the blue jumper is there)
SEARCH_TOP = 0.45

# Minimum rise and fall of a jump, in shoe heights (not pixels, so it does not
# depend on the distance to the camera): h_min_px = H_MIN * shoe box height
H_MIN = 0.8

# Minimum seconds between two jumps: faster is a bounce or noise
MIN_INTERVAL = 0.25

# Maximum seconds the foot can stay up: longer is a step, not a jump
MAX_AIR = 0.6

# Minimum moving blue pixels (MOG2, Lab 5) to say the shoe is visible
MIN_PIXELS = 100

# Seconds MOG2 learns the background before looking for the shoe
# (live: time to get into place and stand still)
AUTO_WAIT = 10.0

# Live: seconds of counting after the shoe is found (walking to the camera to stop is not counted)
JUMP_TIME = 30.0
