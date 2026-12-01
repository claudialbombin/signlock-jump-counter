"""
Records the reference videos of the jump counter
Frames come from VideoSource in live mode, i.e. from lse_auth's Camera:
already undistorted and mirrored, exactly what the tracker will see live.
The video is written as in Lab 5 (partB-D): cv2.VideoWriter with the
'mp4v' codec and the size of the frames.

Webcams do not keep a constant frame rate, so the fps stored in the video
is only used to play it back. The real time of every frame is saved in
<video>_timestamps.csv (index,t) and VideoSource reads it back.

Pressing r starts a countdown (time to walk to your place) and the take
begins when it reaches 0. Every take is a new file: normal_01.mp4,
normal_02.mp4... It stops with r again or, with --duration, by itself.
Keys: r = start (countdown) / cancel countdown / stop, q = quit.

    python -m jump_tracker.record_reference --name normal --duration 15
"""

import argparse
import os
import time

import cv2

from jump_tracker import config
from jump_tracker.video_source import VideoSource, timestamps_path

# Clip types: 'prueba' for step 1, the rest are the step 2 references
CLIP_TYPES = ["prueba", "normal", "lento", "pausa", "ruido"]

# Only used to play the video back; the real times go to the CSV
PLAYBACK_FPS = 30.0


def next_videopath(name):
    """
    Finds the first free take number for a clip type.

    Args:
        name (str): Clip type (normal, lento...).

    Returns:
        str: Path of the new video, e.g. .../videos_referencia/normal_02.mp4
    """
    if not os.path.exists(config.VIDEOS_DIR):
        os.makedirs(config.VIDEOS_DIR)
    take = 1
    while os.path.exists(os.path.join(config.VIDEOS_DIR, f"{name}_{take:02d}.mp4")):
        take += 1
    return os.path.join(config.VIDEOS_DIR, f"{name}_{take:02d}.mp4")


def start_take(name, frame_size):
    """
    Opens the video and the timestamps CSV of a new take.

    Args:
        name (str): Clip type, used in the file name.
        frame_size (tuple): (width, height) of the frames.

    Returns:
        tuple: A tuple containing:
            - out (cv2.VideoWriter): Writer of the take.
            - csv_file (file): Open timestamps CSV.
            - videopath (str): Path of the video.
    """
    videopath = next_videopath(name)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(videopath, fourcc, PLAYBACK_FPS, frame_size)
    if not out.isOpened():
        raise RuntimeError(f"Error: could not create {videopath}")
    csv_file = open(timestamps_path(videopath), "w")
    csv_file.write("index,t\n")
    print(f"Recording {os.path.basename(videopath)}...")
    return out, csv_file, videopath


def stop_take(out, csv_file, videopath, n_frames, duration):
    """
    Closes the video and the CSV of a take and prints a summary.

    Args:
        out (cv2.VideoWriter): Writer of the take.
        csv_file (file): Open timestamps CSV.
        videopath (str): Path of the video (for the message).
        n_frames (int): Frames written.
        duration (float): Time of the last frame in seconds.
    """
    out.release()
    csv_file.close()
    mean_fps = (n_frames - 1) / duration if duration > 0 else 0.0
    print(f"Saved {os.path.basename(videopath)}: {n_frames} frames, "
          f"{duration:.1f} s, {mean_fps:.1f} FPS on average")


def record(name, countdown=5.0, duration=None):
    """
    Shows the camera and records takes of the given type.

    Args:
        name (str): Clip type, used in the file name.
        countdown (float): Seconds between pressing r and the start of the take.
        duration (float): Seconds per take. None -> until r is pressed again.
    """
    with VideoSource() as source:
        frame_size = (source.frame_width, source.frame_height)
        print(f"Camera {frame_size[0]}x{frame_size[1]}. r = record / stop, q = quit")

        # Only open while a take is being recorded
        out, csv_file, videopath = None, None, None
        n_frames, t_start, t_rec = 0, 0.0, 0.0
        countdown_end = None        # time at which the take starts (None = no countdown)

        # FPS measured once per second, as in VideoSource.preview()
        fps, frames_count, last_print = 0.0, 0, time.perf_counter()

        while True:
            frame, t = source.read()
            if frame is None:
                print("Error: the camera stopped")
                break

            # Countdown finished -> the take starts with this frame (t = 0)
            if countdown_end is not None and t >= countdown_end:
                out, csv_file, videopath = start_take(name, frame_size)
                n_frames, t_start = 0, t
                countdown_end = None

            # Write the CLEAN frame (before drawing anything on it)
            if out is not None:
                t_rec = t - t_start
                out.write(frame)
                csv_file.write(f"{n_frames},{t_rec:.4f}\n")
                n_frames += 1
                # Automatic stop: no need to walk back to the keyboard
                if duration is not None and t_rec >= duration:
                    stop_take(out, csv_file, videopath, n_frames, t_rec)
                    out, csv_file = None, None

            frames_count += 1
            now = time.perf_counter()
            if now - last_print >= 1.0:
                fps = frames_count / (now - last_print)
                frames_count, last_print = 0, now

            # Drawings only on a copy that is shown, never recorded
            view = frame.copy()
            cv2.putText(view, f"{fps:.1f} FPS", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            if countdown_end is not None:
                remaining = int(countdown_end - t) + 1          # 5, 4, 3, 2, 1
                cv2.putText(view, str(remaining),
                            (frame_size[0] // 2 - 40, frame_size[1] // 2 + 40),
                            cv2.FONT_HERSHEY_SIMPLEX, 4, (0, 0, 255), 8)
            elif out is not None:
                cv2.circle(view, (frame_size[0] - 30, 25), 10, (0, 0, 255), -1)
                cv2.putText(view, f"REC {t_rec:.1f} s", (frame_size[0] - 190, 35),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            cv2.imshow("Grabar referencia", view)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("r"):
                if countdown_end is not None:          # r during the countdown: cancel
                    countdown_end = None
                    print("Countdown cancelled")
                elif out is None:                      # start the countdown
                    countdown_end = t + countdown
                    print(f"Recording in {countdown:.0f} s...")
                else:                                  # stop the take
                    stop_take(out, csv_file, videopath, n_frames, t_rec)
                    out, csv_file = None, None
            elif key == ord("q"):
                break

        # Quitting in the middle of a take still saves it
        if out is not None:
            stop_take(out, csv_file, videopath, n_frames, t_rec)
    cv2.destroyAllWindows()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Record reference clips (steps 1-2)")
    parser.add_argument("--name", choices=CLIP_TYPES, default="prueba",
                        help="clip type, used in the file name")
    parser.add_argument("--countdown", type=float, default=5.0,
                        help="seconds between pressing r and the start of the take")
    parser.add_argument("--duration", type=float, default=None,
                        help="seconds per take (default: until r is pressed again)")
    args = parser.parse_args()
    record(args.name, args.countdown, args.duration)