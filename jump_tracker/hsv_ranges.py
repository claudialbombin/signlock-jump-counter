"""
Finds the HSV range of the blue shoe with trackbars (phase 2).

Same tool as Lab 1 (utils.get_hsv_color_ranges): six trackbars for the
minimum and maximum H, S and V, and the image shows only the pixels inside
the range (cv2.inRange + cv2.bitwise_and). Changes from the lab:
- the trackbars start at the range of config.py instead of 0-255,
- the H trackbar goes up to 179 (OpenCV stores Hue as 0-179),
- when the window is closed the final range is printed, ready for config.py.

Keys: q = quit (or close the window).

    python -m jump_tracker.hsv_ranges --video pasos/tracker/videos_referencia/lento_01.mp4 --frame 60
"""

import argparse

import cv2
import numpy as np

from jump_tracker import config


def nothing(x): # needed for the trackbar callback, does nothing
    pass


def get_hsv_color_ranges(image: np.array):
    """
    Shows the image filtered by an HSV range chosen with trackbars.

    Args:
        image (np.array): BGR image.

    Returns:
        tuple: A tuple containing:
            - lower (tuple): (hMin, sMin, vMin) when the window was closed.
            - upper (tuple): (hMax, sMax, vMax) when the window was closed.
    """
    # Create a window
    cv2.namedWindow('image')

    # Create trackbars for color change
    cv2.createTrackbar('HMin', 'image', 0, 179, nothing)   # CHANGE: Hue is 0-179 in OpenCV
    cv2.createTrackbar('SMin', 'image', 0, 255, nothing)
    cv2.createTrackbar('VMin', 'image', 0, 255, nothing)
    cv2.createTrackbar('HMax', 'image', 0, 179, nothing)   # CHANGE
    cv2.createTrackbar('SMax', 'image', 0, 255, nothing)
    cv2.createTrackbar('VMax', 'image', 0, 255, nothing)

    # CHANGE: start from the range of config.py instead of 0-255
    for name, value in zip(['HMin', 'SMin', 'VMin'], config.HSV_LOWER):
        cv2.setTrackbarPos(name, 'image', value)
    for name, value in zip(['HMax', 'SMax', 'VMax'], config.HSV_UPPER):
        cv2.setTrackbarPos(name, 'image', value)

    # Initialize to check if HSV min/max value changes
    hMin = sMin = vMin = hMax = sMax = vMax = 0
    phMin = psMin = pvMin = phMax = psMax = pvMax = 0

    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)   # only needs to be computed once
    wait_time = 33

    while True:
        if cv2.getWindowProperty('image', cv2.WND_PROP_VISIBLE) < 1:
            break
        # Get current positions of all trackbars
        hMin = cv2.getTrackbarPos('HMin', 'image')
        sMin = cv2.getTrackbarPos('SMin', 'image')
        vMin = cv2.getTrackbarPos('VMin', 'image')
        hMax = cv2.getTrackbarPos('HMax', 'image')
        sMax = cv2.getTrackbarPos('SMax', 'image')
        vMax = cv2.getTrackbarPos('VMax', 'image')

        # Threshold the HSV image into the range and keep only those pixels
        lower = np.array([hMin, sMin, vMin])
        upper = np.array([hMax, sMax, vMax])
        mask = cv2.inRange(hsv, lower, upper)
        output = cv2.bitwise_and(image, image, mask=mask)

        # Print if there is a change in HSV value
        if (phMin != hMin) | (psMin != sMin) | (pvMin != vMin) | (phMax != hMax) | (psMax != sMax) | (pvMax != vMax):
            print("(hMin = %d , sMin = %d, vMin = %d), (hMax = %d , sMax = %d, vMax = %d)" % (hMin, sMin, vMin, hMax, sMax, vMax))
            phMin, psMin, pvMin, phMax, psMax, pvMax = hMin, sMin, vMin, hMax, sMax, vMax

        # Display output image
        cv2.imshow('image', output)

        if cv2.waitKey(wait_time) & 0xFF == ord('q'):
            break

    cv2.destroyAllWindows()

    # CHANGE: print the final range, ready to copy into config.py
    print(f"\nHSV_LOWER = ({hMin}, {sMin}, {vMin})")
    print(f"HSV_UPPER = ({hMax}, {sMax}, {vMax})")
    return (hMin, sMin, vMin), (hMax, sMax, vMax)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Find the HSV range of the shoe")
    parser.add_argument("--video", required=True, help="recorded clip")
    parser.add_argument("--frame", type=int, default=60, help="frame of the clip to use")
    args = parser.parse_args()

    # Read one frame of the video, as in read_video() 
    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        raise RuntimeError(f"Error: Could not open the video file {args.video}")
    cap.set(cv2.CAP_PROP_POS_FRAMES, args.frame)   # jump to the chosen frame
    ret, frame = cap.read()
    cap.release()
    if not ret:
        raise RuntimeError(f"Error: the video has no frame {args.frame}")

    # Half size so the image and the trackbars fit on the screen
    # (only for display: the colours, and so the range, do not change)
    frame = cv2.resize(frame, None, fx=0.5, fy=0.5)
    get_hsv_color_ranges(frame)