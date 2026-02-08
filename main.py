import subprocess
import json
import time
from typing import NamedTuple, Optional
from dataclasses import dataclass, field
import cv2
from cv2.typing import MatLike
import numpy as np


class Point(NamedTuple):
    x: int
    y: int


@dataclass
class Window:
    window_class: str
    location: Point = field(default_factory=lambda: Point(0, 0))
    size: Point = field(default_factory=lambda: Point(0, 0))
    current_image: Optional[MatLike] = None

    def __post_init__(self) -> None:
        FIXED_W, FIXED_H = 1000, 800

        cmds = [
            f"hyprctl dispatch setfloating class:{self.window_class}",
            f"hyprctl dispatch resizewindowpixel exact {FIXED_W} {FIXED_H},class:{self.window_class}",
            "hyprctl dispatch centerwindow",
        ]
        for cmd in cmds:
            subprocess.run(cmd, shell=True, stdout=subprocess.DEVNULL)

        time.sleep(0.5)

        cmd_clients = "hyprctl clients -j"
        clients = json.loads(subprocess.check_output(cmd_clients, shell=True))

        target = None
        for client in clients:
            if self.window_class in client["class"]:
                target = client
                break

        if not target:
            print(f"Error: Window '{self.window_class}' not found.")
            return

        self.location = Point(*target["at"])
        self.size = Point(*target["size"])

    def capture(self) -> None:
        geom = f"{self.location.x},{self.location.y} {self.size.x}x{self.size.y}"
        proc = subprocess.run(
            ["grim", "-g", geom, "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        if proc.returncode == 0:
            arr = np.frombuffer(proc.stdout, np.uint8)
            self.current_image = cv2.imdecode(arr, cv2.IMREAD_COLOR)

    def find_item(self, template_path: str, threshold: float = 0.8) -> Optional[Point]:
        if self.current_image is None:
            self.capture()

        if self.current_image is None:
            return None

        template = cv2.imread(template_path)
        if template is None:
            return None

        result = cv2.matchTemplate(self.current_image, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)

        if max_val >= threshold:
            h, w = template.shape[:2]
            cx = max_loc[0] + (w // 2)
            cy = max_loc[1] + (h // 2)
            return Point(self.location.x + cx, self.location.y + cy)

        return None


def click_point(point: Point) -> None:
    if point:
        subprocess.run(f"hyprctl dispatch movecursor {point.x} {point.y}", shell=True)
        subprocess.run("ydotool click 0xC0", shell=True)


def main():
    vpn = Window(window_class="TorGuard")

    connect_btn = vpn.find_item("assets/connect_btn.png")

    if connect_btn:
        click_point(connect_btn)
    else:
        print("Connect button not found.")


if __name__ == "__main__":
    main()
