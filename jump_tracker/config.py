"""
Global configuration for the jump counter block.

Every path and "magic number" of jump_tracker lives here, so the rest of
the modules import them instead of hard-coding values. Camera settings are
NOT repeated here: video_source.py uses the defaults of lse_auth's Camera.
"""

import os

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

# Root of the repository (the folder that contains this package).
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Reference videos recorded in step 2 (the .mp4 files are not in git).
VIDEOS_DIR = os.path.join(PROJECT_ROOT, "pasos", "tracker", "videos_referencia")

# Generated plots and CSVs (ignored by git).
RESULTS_DIR = os.path.join(PROJECT_ROOT, "pasos", "tracker", "results")

# ---------------------------------------------------------------------------
# Thresholds (measured on the reference videos, see pasos/tracker/01)
# ---------------------------------------------------------------------------

# Blue shoe segmentation (HSV, as in Lab 1). Tuned with hsv_ranges.py
# (get_hsv_color_ranges of Lab 1) on prueba_06, normal_01, lento_01 and
# pausa_01. The shoes are light blue (low saturation), so S starts at 30:
# with 60 they had holes, and white trousers, wall and floor have S ~0.
HSV_LOWER = (95, 30, 80)
HSV_UPPER = (125, 255, 255)

# The blue jumper also appears in the mask, so the top part of the frame
# is ignored: rows above SEARCH_TOP * height are set to 0.
SEARCH_TOP = 0.45

# Jump counting.
# H_MIN is measured in SHOE HEIGHTS, not in pixels: the number of pixels
# of a jump changes with the distance to the camera, but the jump compared
# with the size of the shoe does not. In pixels, for each frame:
#     h_min_px = H_MIN * height of the shoe box
# Measured on normal_01, lento_01 and pausa_01: fast, low jumps (normal_01)
# rise only 0.7-1.0 shoe heights, the noise of a still foot is 0.1-0.2.
# Tested in phase 4 on lento_01, normal_01 and pausa_01: with 0.6 some
# bounces were counted and some fast jumps were missed; 0.8 counts all of
# them (18/18, 21/21 and 2/2 after selecting the shoe).
H_MIN = 0.8

# Minimum time between two counted jumps (s). A person cannot jump more
# than 3-4 times per second, so a faster "jump" is a bounce or noise.
MIN_INTERVAL = 0.25

# Maximum time the foot can stay "up" (s). A rope jump is in the air for
# less than half a second; if the foot stays up longer, the person moved
# the foot or changed place (pausa_01, 12-13 s) and it is not counted.
MAX_AIR = 0.6

# Background subtraction (MOG2, Lab 5 B)
# Minimum number of moving blue pixels to say the shoe is visible.
# Fewer: the shoe is hidden (trousers) or still (MOG2 made it background)
MIN_PIXELS = 100

# Automatic shoe selection: seconds MOG2 learns the background before looking for the shoe.
# Live: also the time to get into place after starting the program (stand still, then jump)
AUTO_WAIT = 5.0

# Live: seconds of jumping after the shoe is found. Then the count stops by itself,
# so walking to the camera to finish is not counted as jumps
JUMP_TIME = 30.0
