"""
Measures the shoes on a recorded clip (step 1): size, colour, jump height.

Navigation as in Lab 5 (partB-D): frames are shown one by one with
waitKey(0) and a key decides what to do; 's' boxes a shoe with
cv2.selectROI, as in the Kalman part. Every box is printed and appended to
results/measures_<clip>.csv. When quitting, a summary prints the numbers
for config.py and the step 1 notes (sizes, jump heights, time between
jumps and the vertical search band).

Keys:
    n / b : next / previous frame
    f / r : 10 frames forward / back
    s     : box a shoe, then press its label key (1-5)
    q     : quit (and print the summary)

    python -m jump_tracker.measure_tool --video pasos/tracker/videos_referencia/prueba_06.mp4
"""

import argparse
import csv
import os

import cv2
import numpy as np

from jump_tracker import config
from jump_tracker.video_source import VideoSource

# Label keys pressed after a box: foot (R/L) + where it is (suelo/alto)
LABELS = {ord("1"): "R-suelo", ord("2"): "R-alto",
          ord("3"): "L-suelo", ord("4"): "L-alto",
          ord("5"): "juntos-suelo"}

# Navigation keys, how many frames to move
STEPS = {ord("n"): 1, ord("b"): -1, ord("f"): 10, ord("r"): -10}

# Columns of the CSV. The header and every row come from this list, so theycan never get out of sync
COLUMNS = ["label", "frame", "t", "x", "y", "w", "h", "area", "aspect",
           "cx", "bottom", "b", "g", "r"]

WINDOW = "Medir"


def load_frames(videopath):
    """
    Reads every frame of a clip into memory, so it can be stepped
    forwards and backwards.

    Args:
        videopath (str): Path to the video file.

    Returns:
        tuple: A tuple containing:
            - frames (list): BGR frames.
            - times (list): Time of each frame in seconds (real ones if the
              clip has its _timestamps.csv).
    """
    frames, times = [], []
    with VideoSource(videopath) as source:
        while True:
            frame, t = source.read()
            if frame is None:
                break
            frames.append(frame)
            times.append(t)
    return frames, times


def measure_box(frame, box):
    """
    Measures a shoe box.

    Args:
        frame (np.ndarray): BGR frame.
        box (tuple): (x, y, w, h) returned by cv2.selectROI.

    Returns:
        dict: Size, shape, position and colour of the box.
    """
    x, y, w, h = box
    roi = frame[y:y + h, x:x + w]
    # Colour of the shoe: with a tight box most pixels are shoe, so the
    # median of each channel is the shoe's colour (blue, black...)
    b, g, r = np.median(roi.reshape(-1, 3), axis=0)
    return {
        "x": x, "y": y, "w": w, "h": h,
        "area": w * h,
        "aspect": round(w / h, 3),       # > 1: wider than tall
        "cx": x + w / 2,
        "bottom": y + h,                 # sole of the shoe (image y grows downwards)
        "b": int(b), "g": int(g), "r": int(r),
    }


def summary(rows, heights, frame_height):
    """
    Prints the numbers that go to config.py and the step 1 notes.

    Args:
        rows (list): Every measure of this session (dicts with label and t).
        heights (dict): foot -> list of (pixels, shoe heights) of each jump.
        frame_height (int): Height of the frames, to express the band as fractions.
    """
    if not rows:
        return
    print("\n=== Summary ===")

    # Size and shape on the ground -> blob filters of step 4
    for foot in ("R", "L", "juntos"):
        ground = [m for m in rows if m["label"] == f"{foot}-suelo"]
        if ground:
            areas = [m["area"] for m in ground]
            aspects = [m["aspect"] for m in ground]
            print(f"{foot} on the ground ({len(ground)} boxes): area {min(areas)}-{max(areas)} px, "
                  f"aspect {min(aspects):.2f}-{max(aspects):.2f}")

    # Jump heights -> H_MIN of steps 9-10 (the smallest jump you want to count)
    for foot, values in heights.items():
        px, sh = zip(*values)
        print(f"{foot} jump heights ({len(values)} jumps): {min(px)}-{max(px)} px = "
              f"{min(sh):.2f}-{max(sh):.2f} shoe heights")

    # Time between the tops of consecutive jumps -> MIN_INTERVAL
    tops = sorted(m["t"] for m in rows if m["label"] == "R-alto")
    if len(tops) >= 2:
        gaps = np.diff(tops)
        print(f"Time between R tops: min {gaps.min():.2f} s, median {np.median(gaps):.2f} s "
              f"(only valid if you boxed consecutive jumps)")

    # Vertical band where the shoes move -> SEARCH_BAND of step 3
    top = min(m["y"] for m in rows)
    bottom = max(m["bottom"] for m in rows)
    print(f"Band: y {top}-{bottom} px = {top / frame_height:.2f}-{bottom / frame_height:.2f} "
          f"of the height (add some margin above)")


def measure(videopath):
    """
    Steps through a clip and measures the shoes boxed by the user.

    Args:
        videopath (str): Path to the video file.
    """
    frames, times = load_frames(videopath)
    if not frames:
        raise RuntimeError(f"Error: no frames in {videopath}")
    name = os.path.splitext(os.path.basename(videopath))[0]
    print(f"{name}: {len(frames)} frames, {times[-1]:.1f} s")

    # One CSV per clip; 'a' so that several sessions add rows
    if not os.path.exists(config.RESULTS_DIR):
        os.makedirs(config.RESULTS_DIR)
    csvpath = os.path.join(config.RESULTS_DIR, f"measures_{name}.csv")
    new_file = not os.path.exists(csvpath)
    csv_file = open(csvpath, "a", newline="")
    writer = csv.DictWriter(csv_file, fieldnames=COLUMNS)
    if new_file:
        writer.writeheader()

    ground = {}       # foot -> last measure on the ground, to compute heights
    heights = {}      # foot -> list of (pixels, shoe heights), for the summary
    rows = []         # every measure of this session, for the summary
    i = 0
    while True:
        frame = frames[i]
        view = frame.copy()
        cv2.putText(view, f"frame {i}/{len(frames) - 1}  t = {times[i]:.2f} s",
                    (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        cv2.imshow(WINDOW, view)

        key = cv2.waitKey(0) & 0xFF
        if key in STEPS:
            i = min(max(i + STEPS[key], 0), len(frames) - 1)
        elif key == ord("q"):
            break
        elif key == ord("s"):
            # Enter / space confirms the box, c cancels it
            box = cv2.selectROI(WINDOW, frame, False)
            if box[2] == 0 or box[3] == 0:
                print("Selection cancelled")
                continue

            # Ask for the label on the image itself (no switching to the console)
            x, y, w, h = box
            cv2.rectangle(view, (x, y), (x + w, y + h), (0, 0, 255), 2)
            cv2.putText(view, "1 R-suelo  2 R-alto  3 L-suelo  4 L-alto  5 juntos",
                        (10, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            cv2.imshow(WINDOW, view)
            label = LABELS.get(cv2.waitKey(0) & 0xFF)
            if label is None:
                print("No label, box discarded")
                continue

            m = {"label": label, "frame": i, "t": round(times[i], 4),
                 **measure_box(frame, box)}
            rows.append(m)
            writer.writerow(m)
            csv_file.flush()          # do not lose rows if the program is closed
            print(f"[{label}] frame {i} t={times[i]:.2f}s  {m['w']}x{m['h']} px, "
                  f"area {m['area']}, aspect {m['aspect']:.2f}, "
                  f"BGR ({m['b']}, {m['g']}, {m['r']})")

            # Jump height = how much the sole rose from the ground
            foot, _, where = label.partition("-")
            if where == "suelo":
                ground[foot] = m
            elif where == "alto" and foot in ground:
                g = ground[foot]
                height = g["bottom"] - m["bottom"]
                heights.setdefault(foot, []).append((height, height / g["h"]))
                print(f"    height {foot}: {height} px = "
                      f"{height / g['h']:.2f} shoe heights")

    csv_file.close()
    cv2.destroyAllWindows()
    summary(rows, heights, frame.shape[0])
    print(f"Measures saved in {csvpath}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Measure the shoes on a clip (step 1)")
    parser.add_argument("--video", required=True, help="recorded clip")
    measure(parser.parse_args().video)
