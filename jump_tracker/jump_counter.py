"""
Jump counter of the proposed system: segments the blue shoes,
tracks the right shoe (meanShift + Kalman) and counts the jumps.

"""
import time
import argparse
import os
import cv2
import matplotlib.pyplot as plt
import numpy as np
from jump_tracker import config
from jump_tracker.video_source import VideoSource

# opening removes the small
# loose dots, closing fills the small holes inside the shoe
OPEN_KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
CLOSE_KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))


def segment_blue(frame: np.array) -> np.array:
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


def preview_mask(videopath=None) -> None:
    """
    Shows each frame next to its mask.
    Args:
        videopath (str): Path to the video file. None: live camera.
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


def save_segmentation_figure(videopath: str, frame_index: int) -> None:
    """
    Saves the sequence of transformations of the tracker for one frame
    (figure for the report): the steps of segment_blue(), then MOG2, the
    blue pixels that move and the back projection that mean shift uses.
    The steps are repeated here to keep each intermediate image.
    Args:
        videopath (str): Path to the video file.
        frame_index (int): Frame to use (one where the shoes are clearly visible).
    """
    # MOG2 needs the previous frames to learn the background, so the video
    # is read from the start until frame_index (same parameters as track_shoe)
    mog2 = cv2.createBackgroundSubtractorMOG2(500, 20, True)
    cap = cv2.VideoCapture(videopath)
    for i in range(frame_index + 1):
        ret, frame = cap.read()
        if not ret:
            raise RuntimeError(f"Error: the video has no frame {frame_index}")
        motion = mog2.apply(frame)
    cap.release()

    # Same steps as segment_blue()
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask_range = cv2.inRange(hsv, config.HSV_LOWER, config.HSV_UPPER)
    mask_band = mask_range.copy()
    mask_band[:int(config.SEARCH_TOP * frame.shape[0]), :] = 0
    mask_open = cv2.morphologyEx(mask_band, cv2.MORPH_OPEN, OPEN_KERNEL)
    mask_final = cv2.morphologyEx(mask_open, cv2.MORPH_CLOSE, CLOSE_KERNEL)

    # Same steps as the loop of track_shoe(): blue AND moving, then back projection
    shoes = cv2.bitwise_and(mask_final, mask_final, mask=motion)
    # Hue histogram of the blue pixels (in track_shoe, only those of the selected box)
    crop_hist = cv2.calcHist([hsv], [0], mask_final, [180], [0, 180])
    cv2.normalize(crop_hist, crop_hist, 0, 255, cv2.NORM_MINMAX)
    img_bproject = cv2.calcBackProject([hsv], [0], crop_hist, [0, 180], 1)
    img_bproject = cv2.bitwise_and(img_bproject, img_bproject, mask=shoes)

    # Two rows with the 8 steps (matplotlib shows RGB, OpenCV stores BGR)
    images = [cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), hsv, mask_range, mask_band,
              mask_final, motion, shoes, img_bproject]
    titles = ["Original", "HSV", f"inRange {config.HSV_LOWER}-{config.HSV_UPPER}",
              f"Sin franja superior ({int(config.SEARCH_TOP * 100)} %)", "Apertura + cierre",
              "MOG2 (movimiento)", "Azul AND movimiento", "Back-projection (Hue)"]
    fig, axs = plt.subplots(2, 4, figsize=(16, 5.5))
    for ax, image, title in zip(axs.flatten(), images, titles):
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


def create_kalman(cx: float, cy: float) -> cv2.KalmanFilter:
    """
    Kalman filter: state [x, y, vx, vy], measurement [x, y], constant velocity model.
    Args:
        cx, cy (float): Initial centre of the shoe.
    Returns:
        cv2.KalmanFilter: Initialised filter.
    """
    kf = cv2.KalmanFilter(4, 2)
    kf.measurementMatrix = np.array([[1, 0, 0, 0],
                                     [0, 1, 0, 0]], np.float32)
    kf.transitionMatrix = np.array([[1, 0, 1, 0],
                                    [0, 1, 0, 1],
                                    [0, 0, 1, 0],
                                    [0, 0, 0, 1]], np.float32)
    kf.processNoiseCov = np.eye(4, dtype=np.float32) * 0.03
    kf.statePost = np.array([[cx], [cy], [0], [0]], np.float32)
    kf.errorCovPost = np.eye(4, dtype=np.float32)
    return kf


def select_shoe(source: VideoSource, mog2: cv2.BackgroundSubtractorMOG2) -> tuple:
    """
    Lets the user box the right shoe: frames are shown one by one, n = next frame, s = select the shoe on this frame.
    MOG2 learns the background with every frame shown.
    Args:
        source (VideoSource): Open source (video file or live camera).
        mog2 (cv2.BackgroundSubtractorMOG2): Background subtractor.
    Returns:
        tuple: A tuple containing:
            - frame (np.ndarray): Frame where the shoe was selected (None if cancelled).
            - box (tuple): (x, y, w, h) of the shoe (None if cancelled).
    """
    while True:
        frame, t = source.read()
        if frame is None:
            return None, None
        mog2.apply(frame)
        cv2.imshow("Frame", frame)
        # Video: wait for a key on every frame. Live: keep the image moving
        key = cv2.waitKey(1 if source.is_live else 0) & 0xFF
        if key == ord("s"):
            box = cv2.selectROI("Frame", frame, False)
            if box[2] > 0 and box[3] > 0:
                return frame, tuple(int(v) for v in box)
        elif key == ord("q"):
            return None, None


def auto_select_shoe(source: VideoSource, mog2: cv2.BackgroundSubtractorMOG2) -> tuple:
    """
    Finds the right shoe without the user. Waits AUTO_WAIT seconds so MOG2 learns the background,
    then takes the first frame with enough blue AND moving pixels where the right shoe is on the
    ground (its box is wider than tall).
    Args:
        source (VideoSource): Open source (video file or live camera).
        mog2 (cv2.BackgroundSubtractorMOG2): Background subtractor.
    Returns:
        tuple: A tuple containing:
            - frame (np.ndarray): Frame where the shoe was found (None if cancelled).
            - box (tuple): (x, y, w, h) of the shoe (None if cancelled).
    """
    while True:
        frame, t = source.read()
        if frame is None:
            return None, None
        motion = mog2.apply(frame)

        # Countdown on screen: time to get into place while MOG2 learns the background
        view = frame.copy()
        if t < config.AUTO_WAIT:
            text = f"Colocate: {int(config.AUTO_WAIT - t) + 1}"
        else:
            text = "Salta!"
        cv2.putText(view, text, (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.8, (0, 255, 255), 3)
        cv2.imshow("Frame", view)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            return None, None
        if t < config.AUTO_WAIT:
            continue

        # Blue pixels that move, as in track_shoe
        blue = segment_blue(frame)
        shoes = cv2.bitwise_and(blue, blue, mask=motion)
        ys, xs = np.nonzero(shoes)
        if len(xs) < config.MIN_PIXELS:
            continue                      # nobody is moving yet

        # Right foot: pixels right of the median x (the image is mirrored)
        right = xs >= np.median(xs)
        # Box of those pixels without the 5 % furthest out on each side: a few noise
        # pixels of the background (camera light changes) would make it huge
        x1, x2 = np.percentile(xs[right], [5, 95])
        y1, y2 = np.percentile(ys[right], [5, 95])
        x, y = int(x1), int(y1)
        w, h = int(x2 - x1) + 1, int(y2 - y1) + 1
        # On the ground a shoe is wider than tall (in the air the camera sees the sole),
        # and it is small: something walking close to the camera gives a huge box
        if w > h and w < frame.shape[1] / 8:
            return frame, (int(x), int(y), int(w), int(h))


def check_jump(signal: dict, i: int) -> bool:
    """
    Checks with is_jump() if frame i of the signal is the top of a jump. It needs the frames up to MAX_AIR seconds after frame i (to see the
    foot coming down), so live it is called with a delay of MAX_AIR.
    Args:
        signal (dict): Signal of track_shoe() so far ('t', 'bottom', 'lost', 'shoe_h').
        i (int): Index of the frame to check.
    Returns:
        bool: True if frame i is the top of a jump.
    """
    t = np.array(signal["t"])
    lost = np.array(signal["lost"])
    if lost[i]:
        return False                                   # the shoe was not seen
    seen = ~lost                                       # ~ inverts every value of the array
    # Height of the sole: the y of the image grows downwards, so -y grows
    # upwards. Only differences of heights are used, so no ground is needed
    heights = -np.array(signal["bottom"], dtype=float)
    threshold = config.H_MIN * signal["shoe_h"]        # H_MIN in pixels

    neighbours = heights[(np.abs(t - t[i]) <= config.MIN_INTERVAL) & seen]
    left = heights[(t >= t[i] - config.MAX_AIR) & (t <= t[i]) & seen]
    right = heights[(t >= t[i]) & (t <= t[i] + config.MAX_AIR) & seen]
    return is_jump(heights[i], neighbours, left, right, threshold)


def draw_info(view: np.array, box: tuple, lost: bool, count: int, fps: float) -> np.array:
    """
    Draws the shoe box, the number of jumps and the FPS on the frame, with cv2.rectangle and cv2.putText.
    Args:
        view (np.ndarray): Frame to draw on (it is modified).
        box (tuple): (x, y, w, h) of the shoe.
        lost (bool): The shoe is not seen (the box is drawn in red).
        count (int): Jumps counted so far.
        fps (float): Frames per second of the loop.
    Returns:
        np.ndarray: The frame with the drawings.
    """
    x, y, w, h = box
    colour = (0, 0, 255) if lost else (0, 255, 0)          # red when lost
    cv2.rectangle(view, (x, y), (x + w, y + h), colour, 2)
    cv2.putText(view, f"SALTOS: {count}", (20, 60), cv2.FONT_HERSHEY_SIMPLEX,
                1.8, (0, 255, 0), 4)
    cv2.putText(view, f"{fps:.1f} FPS", (20, 110), cv2.FONT_HERSHEY_SIMPLEX,
                1.0, (0, 255, 255), 2)
    if lost:
        cv2.putText(view, "zapato no detectado", (20, 150), cv2.FONT_HERSHEY_SIMPLEX,
                    0.8, (0, 0, 255), 2)
    return view


def track_shoe(videopath=None, show: bool = True, box=None, save: bool = False, auto: bool = False,
               grabber=None) -> dict:
    """
    Tracks the right shoe with mean shift on the pixels that are blue AND moving (MOG2), plus a Kalman filter.
    If the window ends up on the left foot (or empty), it is moved to the right half of the moving blue pixels: the image is mirrored, so the
    right foot is on the right.
    Args:
        videopath (str): Path to the video file. None: live camera.
        show (bool): Show the tracking while it runs.
        box (tuple): (x, y, w, h) of the shoe on the first frame. None: the user selects it with n / s + selectROI.
        save (bool): Save the video with the drawings in results/output_videos.
        auto (bool): Find the shoe automatically (auto_select_shoe) instead of with selectROI.
        grabber (FrameGrabber): Camera reader of main.py (after the LSE unlock). None -> videopath or a new camera.
    Returns:
        dict: Signal of the tracking, one value per frame: 't' (s), 'bottom' (y of the sole, px), 'lost' (bool), and 'shoe_h' (height of the box, px).
    """
    signal = {"t": [], "bottom": [], "lost": [], "shoe_h": 0, "count": 0, "jump_times": []}
    # Parameters: history, varThreshold, detectShadows
    mog2 = cv2.createBackgroundSubtractorMOG2(500, 20, True)
    with VideoSource(videopath, grabber) as source:
        # 1. Select the shoe
        if box is None:
            if auto:
                frame, box = auto_select_shoe(source, mog2)
            else:
                frame, box = select_shoe(source, mog2)
            if box is None:
                print("No shoe selected")
                cv2.destroyAllWindows()
                return signal
        else:
            frame, t = source.read()
            mog2.apply(frame)
        x, y, w, h = box
        track_window = box
        signal["shoe_h"] = h

        # 2. Hue histogram of the selected shoe, only with its blue pixels
        mask = segment_blue(frame)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        crop_hist = cv2.calcHist([hsv[y:y + h, x:x + w]], [0], mask[y:y + h, x:x + w],
                                 [180], [0, 180])
        cv2.normalize(crop_hist, crop_hist, 0, 255, cv2.NORM_MINMAX)

        # 3. Kalman filter
        kf = create_kalman(x + w / 2, y + h)
        term_crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 1)
        wait_time = 1 if source.is_live else int(1000 / source.frame_rate)

        # 4. VideoWriter to save the result
        out = None
        if save:
            folder_path = os.path.join(config.RESULTS_DIR, "output_videos")
            if not os.path.exists(folder_path):
                os.makedirs(folder_path)
            name = os.path.splitext(os.path.basename(videopath))[0] if videopath else "directo"
            videoname = os.path.join(folder_path, f"{name}_saltos.mp4")
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")                  # codec
            frame_rate = 30.0 if source.is_live else source.frame_rate  # live: webcam rate
            frame_size = (source.frame_width, source.frame_height)    # size of the frames
            out = cv2.VideoWriter(videoname, fourcc, frame_rate, frame_size)

        next_check = 0            # next frame to check for a jump
        t_last = -10.0            # time of the last counted jump
        # FPS measured once per second, as in video_source.preview()
        fps, frames_count, last_print = 0.0, 0, time.perf_counter()
        t_start = None            # time of the first tracked frame (live timer)

        while True:
            frame, t = source.read()
            if frame is None:
                break

            # Blue pixels that move: blue things of the background (cushion,
            # rug) never move, so MOG2 removes them
            motion = mog2.apply(frame)
            blue = segment_blue(frame)
            shoes = cv2.bitwise_and(blue, blue, mask=motion)

            # Back projection of the histogr, only on those pixels
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            img_bproject = cv2.calcBackProject([hsv], [0], crop_hist, [0, 180], 1)
            img_bproject = cv2.bitwise_and(img_bproject, img_bproject, mask=shoes)

            # Coordinates of the moving blue pixels
            ys, xs = np.nonzero(shoes)
            # Too few: the shoe is hidden or still then keep the last position
            lost = len(xs) < config.MIN_PIXELS
            if not lost:
                # The right foot is to the right of the median of those pixels.
                # If the window is on the left foot, or empty (the shoe moved
                # too fast), move it to the right foot before mean shift
                median_x = np.median(xs)
                right = xs >= median_x
                empty = np.count_nonzero(shoes[y:y + h, x:x + w]) < 0.2 * w * h
                if x + w / 2 < median_x or empty:
                    # Median and 95th percentile instead of mean and max: a few noise
                    # pixels on the floor (reflections) would pull the window down
                    cx = np.median(xs[right])
                    bottom = np.percentile(ys[right], 95)   # sole = lowest pixels
                    track_window = (int(cx - w / 2), int(bottom - h), w, h)
                # Mean shift moves the window to where the shoe is
                ret, track_window = cv2.meanShift(img_bproject, track_window, term_crit)
                x, y, w, h = track_window

            # Kalman: predict, and correct only with a real measurement
            prediction = kf.predict()
            if not lost:
                kf.correct(np.array([[x + w / 2], [y + h]], np.float32))

            signal["t"].append(t)
            signal["bottom"].append(y + h)
            signal["lost"].append(lost)

            # 4. Count the jumps: a frame can only be checked when MAX_AIR
            # seconds have passed after it (to see the foot coming down)
            while next_check < len(signal["t"]) and signal["t"][next_check] <= t - config.MAX_AIR:
                t_check = signal["t"][next_check]
                if check_jump(signal, next_check) and t_check - t_last >= config.MIN_INTERVAL:
                    signal["count"] += 1
                    signal["jump_times"].append(t_check)
                    t_last = t_check
                next_check += 1

            # Live timer: stop by itself JUMP_TIME seconds after the shoe was found
            if t_start is None:
                t_start = t
            time_left = config.JUMP_TIME - (t - t_start)
            if source.is_live and time_left <= 0:
                break

            # FPS of the whole loop
            frames_count += 1
            now = time.perf_counter()
            if now - last_print >= 1.0:
                fps = frames_count / (now - last_print)
                frames_count, last_print = 0, now

            if show or save:
                view = draw_info(frame.copy(), (x, y, w, h), lost, signal["count"], fps)
                cv2.circle(view, (int(prediction[0][0]), int(prediction[1][0])), 5, (255, 0, 0), -1)
                if source.is_live:
                    cv2.putText(view, f"TIEMPO: {int(time_left) + 1}", (20, 160),
                                cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 255), 3)
                if save:
                    out.write(view)                     # save the frame with the drawings
                if show:
                    cv2.imshow("Frame", view)
                    if cv2.waitKey(wait_time) & 0xFF == ord("q"):
                        break

        # The last MAX_AIR seconds were not checked yet
        while next_check < len(signal["t"]):
            t_check = signal["t"][next_check]
            if check_jump(signal, next_check) and t_check - t_last >= config.MIN_INTERVAL:
                signal["count"] += 1
                signal["jump_times"].append(t_check)
                t_last = t_check
            next_check += 1

        # Live: show the final count until a key is pressed
        if source.is_live and show and frame is not None:
            view = frame.copy()
            cv2.putText(view, f"FIN - SALTOS: {signal['count']}", (20, 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.8, (0, 255, 0), 4)
            cv2.imshow("Frame", view)
            cv2.waitKey(0)

        if out is not None:
            out.release()
            print(f"Video saved in {videoname}")
    cv2.destroyAllWindows()
    return signal

def is_jump(center: float, neighbours: np.array, left: np.array, right: np.array, threshold: float) -> bool:
    """
    Returns True if a frame is the top of a jump, the center value must be a maximum of its neighbours and stand out more than a threshold.
    Args:
        center (float): Height of the shoe in this frame (px).
        neighbours (np.array): Heights of the frames around it (+-MIN_INTERVAL).
        left (np.array): Heights of the frames before it (MAX_AIR seconds).
        right (np.array): Heights of the frames after it (MAX_AIR seconds).
        threshold (float): Minimum rise and fall of a jump (px).
    Returns:
        bool: True if it is the top of a jump, False otherwise.
    """ 
    # Maximum: the shoe is higher than in all the neighbouring frames
    is_maximum = np.all(center >= neighbours)
    # It stands out: the shoe went up AND came down more than the threshold
    went_up = center - np.min(left) > threshold
    came_down = center - np.min(right) > threshold
    return bool(is_maximum and went_up and came_down)


def count_jumps(signal: dict) -> tuple:
    """
    Counts the jumps of the tracking signal of track_shoe(): every frame that is_jump() says is the top of a jump
    Args:
        signal (dict): Output of track_shoe() ('t', 'bottom', 'lost', 'shoe_h').
    Returns:
        tuple: A tuple containing:
            - count (int): Number of jumps.
            - heights (np.ndarray): Height of the sole over its lowest position (px).
            - jump_times (list): Time of every counted jump (s).
    """
    t = np.array(signal["t"])
    bottom = np.array(signal["bottom"], dtype=float)
    lost = np.array(signal["lost"])
    seen = ~lost  # arrays

    # Height of the sole: the y of the image grows downwards, so the lowest
    # position of the shoe is the largest y
    heights = bottom[seen].max() - bottom
    threshold = config.H_MIN * signal["shoe_h"]        # H_MIN in pixels

    count = 0
    t_last = -10.0          # time of the last counted jump
    jump_times = []
    for i in range(len(t)):
        if lost[i]:
            continue        # the shoe was not seen in this frame
        # Frames around this one (only the ones where the shoe was seen)
        neighbours = heights[(np.abs(t - t[i]) <= config.MIN_INTERVAL) & seen]
        left = heights[(t >= t[i] - config.MAX_AIR) & (t <= t[i]) & seen]
        right = heights[(t >= t[i]) & (t <= t[i] + config.MAX_AIR) & seen]

        # A flat top can give two equal maxima: count it only once
        if is_jump(heights[i], neighbours, left, right, threshold) and t[i] - t_last >= config.MIN_INTERVAL:
            count += 1
            t_last = t[i]
            jump_times.append(t[i])

    return count, heights, jump_times


def plot_jumps(signal: dict, heights: np.array, jump_times: list, name: str) -> None:
    """
    Saves a plot of the height of the shoe and the counted jumps (figure for the report).
    Args:
        signal (dict): Output of track_shoe().
        heights (np.ndarray): Height over the ground of every frame (px).
        jump_times (list): Time of every counted jump (s).
        name (str): Name used in the title and in the file name.
    """
    t = np.array(signal["t"])
    plt.figure(figsize=(12, 4))
    plt.plot(t, heights, label="Altura del zapato sobre el suelo (px)")
    plt.axhline(config.H_MIN * signal["shoe_h"], color="r", linestyle="--", label="H_MIN")
    for i, tj in enumerate(jump_times):
        plt.axvline(tj, color="g", alpha=0.4, label="Salto contado" if i == 0 else None)
    plt.xlabel("t (s)")
    plt.ylabel("altura (px)")
    plt.title(f"{name}: {len(jump_times)} saltos")
    plt.legend(loc="upper right")
    plt.grid(True)
    plt.tight_layout()

    folder = os.path.join(config.PROJECT_ROOT, "pasos", "tracker", "figuras")
    if not os.path.exists(folder):
        os.makedirs(folder)
    path = os.path.join(folder, f"saltos_{name}.png")
    plt.savefig(path, dpi=120)
    plt.close()
    print(f"Plot saved in {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Jump counter: blue shoe mask and tracker")
    parser.add_argument("--video", help="video file (default: live camera)")
    parser.add_argument("--figure", type=int, metavar="FRAME",
                        help="save the segmentation figure of this frame")
    parser.add_argument("--mask", action="store_true", help="only show the blue mask (phase 2)")
    parser.add_argument("--save", action="store_true", help="save the video with the jumps and FPS")
    parser.add_argument("--auto", action="store_true", help="find the right shoe automatically")
    args = parser.parse_args()
    if args.figure is not None:
        save_segmentation_figure(args.video, args.figure)
    elif args.mask:
        preview_mask(args.video)
    else:
        signal = track_shoe(args.video, save=args.save, auto=args.auto)
        print(f"{len(signal['t'])} frames, lost in {sum(signal['lost'])}, shoe box height {signal['shoe_h']} px")
        count, heights, jump_times = count_jumps(signal)
        print(f"JUMPS: {signal['count']} (live), {count} (count_jumps)")
        name = os.path.splitext(os.path.basename(args.video))[0] if args.video else "directo"
        plot_jumps(signal, heights, jump_times, name)