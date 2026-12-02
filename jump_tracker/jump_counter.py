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

import os                       # add this line with the other imports at the top
import matplotlib.pyplot as plt  # add this line with the other imports at the top


def save_segmentation_figure(videopath, frame_index):
    """
    Saves the sequence of transformations of segment_blue() for one frame
    (figure for the report). The steps are the same as in segment_blue(),
    repeated here to keep each intermediate image.

    Args:
        videopath (str): Path to the video file.
        frame_index (int): Frame to use (one where the shoes are clearly visible).
    """
    cap = cv2.VideoCapture(videopath)
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
    ret, frame = cap.read()
    cap.release()
    if not ret:
        raise RuntimeError(f"Error: the video has no frame {frame_index}")

    # Same steps as segment_blue()
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask_range = cv2.inRange(hsv, config.HSV_LOWER, config.HSV_UPPER)
    mask_band = mask_range.copy()
    mask_band[:int(config.SEARCH_TOP * frame.shape[0]), :] = 0
    mask_open = cv2.morphologyEx(mask_band, cv2.MORPH_OPEN, OPEN_KERNEL)
    mask_final = cv2.morphologyEx(mask_open, cv2.MORPH_CLOSE, CLOSE_KERNEL)

    # One row with the 5 steps (matplotlib shows RGB, OpenCV stores BGR)
    images = [cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), hsv, mask_range, mask_band, mask_final]
    titles = ["Original", "HSV", f"inRange {config.HSV_LOWER}-{config.HSV_UPPER}",
              f"Sin franja superior ({int(config.SEARCH_TOP * 100)} %)", "Apertura + cierre"]
    fig, axs = plt.subplots(1, 5, figsize=(20, 3.5))
    for ax, image, title in zip(axs, images, titles):
        ax.imshow(image, cmap="gray")
        ax.set_title(title, fontsize=10)
        ax.axis("off")
    plt.tight_layout()

    folder = os.path.join(config.PROJECT_ROOT, "pasos", "tracker", "figuras")
    if not os.path.exists(folder):
        os.makedirs(folder)
    name = os.path.splitext(os.path.basename(videopath))[0]
    path = os.path.join(folder, f"segmentacion_{name}_{frame_index}.png")
    plt.savefig(path, dpi=120)
    plt.close(fig)
    print(f"Figure saved in {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Preview of the blue shoe mask (phase 2)")
    parser.add_argument("--video", help="video file (default: live camera)")
    parser.add_argument("--figure", type=int, metavar="FRAME", help="save the segmentation figure of this frame instead of the preview")
    args = parser.parse_args()
    if args.figure is not None:
        save_segmentation_figure(args.video, args.figure)
    else:
        preview_mask(args.video)