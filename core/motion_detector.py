import time

MOTION_COOLDOWN_MS = 300

class MotionDetector:
    def __init__(self):
        self.swipe_threshold = 0.08
        self.motion_active = False
        self.total_dx = 0
        self.total_dy = 0
        self.prev_x = None
        self.prev_y = None
        self.swipe_locked = False
        self.stable_frames_required = 10
        self.stable_counter = 0
        self.stability_threshold = 0.01
        self.last_motion_time = 0

    def _reset(self):
        self.prev_x = None
        self.prev_y = None
        self.motion_active = False
        self.total_dx = 0
        self.total_dy = 0
        self.swipe_locked = False
        self.stable_counter = 0

    def process(self, raw_landmarks):
        if not raw_landmarks:
            self._reset()
            return None

        current_x = raw_landmarks[0]
        current_y = raw_landmarks[1]

        if self.prev_x is None:
            self.prev_x = current_x
            self.prev_y = current_y
            return None

        dx = current_x - self.prev_x
        dy = current_y - self.prev_y

        self.prev_x = current_x
        self.prev_y = current_y

        if self.swipe_locked:
            # Check if hand is stable (small frame movement)
            if abs(dx) < self.stability_threshold and abs(dy) < self.stability_threshold:
                self.stable_counter += 1
            else:
                self.stable_counter = 0

            if self.stable_counter >= self.stable_frames_required:
                self.swipe_locked = False
                self.total_dx = 0
                self.total_dy = 0
                self.stable_counter = 0

            return None

        # Start motion detection
        if not self.motion_active:
            if abs(dx) > 0.02 or abs(dy) > 0.02:
                self.motion_active = True
                self.total_dx = 0
                self.total_dy = 0
            else:
                return None

        # Accumulate movement
        self.total_dx += dx
        self.total_dy += dy

        # Check if swipe threshold reached
        if abs(self.total_dx) > self.swipe_threshold or abs(self.total_dy) > self.swipe_threshold:

            current_time = time.time() * 1000
            if current_time - self.last_motion_time < MOTION_COOLDOWN_MS:
                return None

            if abs(self.total_dx) > abs(self.total_dy):
                direction = "RIGHT" if self.total_dx > 0 else "LEFT"
            else:
                direction = "DOWN" if self.total_dy > 0 else "UP"

            print(f"[MOTION] Swipe detected: {direction}")

            self.last_motion_time = current_time

            # Reset
            self.motion_active = False
            self.swipe_locked = True

            return direction

        return None
