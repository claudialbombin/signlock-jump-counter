"""
Jump counter of the proposed system: segments the blue shoes,
tracks the right shoe (meanShift + Kalman) and counts the jumps.

Phase 2: segment_blue() + a preview to check the mask on the videos.

    python -m jump_tracker.jump_counter --video pasos/tracker/videos_referencia/lento_01.mp4
"""

import argparse

import cv2
import numpy as np

from jump_tracker import config
from jump_tracker.video_source import VideoSource

# opening removes the small
# loose dots, closing fills the small holes inside the shoe
OPEN_KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
CLOSE_KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))


def segment_blue(frame):
    """
    Segments the blue shoes of a frame.

    Args:
        frame (np.ndarray): BGR frame.

    Returns:
        np.ndarray: Binary mask (0 / 255), 255 where the shoes are.
    """
    # Change to HSV and keep the blue range
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, config.HSV_LOWER, config.HSV_UPPER)

    # The blue jumper is also in the range: ignore the top part of the frame
    top = int(config.SEARCH_TOP * mask.shape[0])
    mask[:top, :] = 0

    # Opening (erode + dilate) and closing (dilate + erode)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, OPEN_KERNEL)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, CLOSE_KERNEL)
    return mask


def preview_mask(videopath=None):
    """
    Shows each frame next to its mask.

    Args:
        videopath (str): Path to the video file. None -> live camera.
    """
    with VideoSource(videopath) as source:
        wait_time = 1 if source.is_live else int(1000 / source.frame_rate)
        while True:
            frame, t = source.read()
            if frame is None:
                break
            mask = segment_blue(frame)

            # Original frame and mask side by side, at half size to fit the screen
            mask_bgr = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
            # Line where the search band starts (everything above it is ignored)
            top = int(config.SEARCH_TOP * frame.shape[0])
            cv2.line(mask_bgr, (0, top), (frame.shape[1], top), (0, 0, 255), 2)
            comparison = cv2.resize(np.hstack([frame, mask_bgr]), None, fx=0.5, fy=0.5)
            cv2.putText(comparison, f"t = {t:.2f} s", (10, 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.imshow("Mascara azul", comparison)

            key = cv2.waitKey(wait_time)
            if key == ord("q"):
                break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Preview of the blue shoe mask (phase 2)")
    parser.add_argument("--video", help="video file (default: live camera)")
    preview_mask(parser.parse_args().video)