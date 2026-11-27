"""True-color ANSI logo banner renderer for the normify CLI."""

from __future__ import annotations

from normify.api.settings import supported_locales

_LOGO_GRADIENT_STOPS: tuple[tuple[float, tuple[int, int, int]], ...] = (
    (0.00, (144, 169, 204)),
    (0.42, (113, 145, 190)),
    (0.74, (82, 121, 175)),
    (1.00, (67, 100, 145)),
)
_LOGO_FG_RGB: tuple[int, int, int] = (238, 241, 247)


def _logo_gradient_rgb(x: float, y: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, (x / 108.0 + (1.0 - y / 108.0)) * 0.5))
    for idx in range(len(_LOGO_GRADIENT_STOPS) - 1):
        t0, c0 = _LOGO_GRADIENT_STOPS[idx]
        t1, c1 = _LOGO_GRADIENT_STOPS[idx + 1]
        if t <= t1:
            u = 0.0 if t1 == t0 else (t - t0) / (t - t0 + (t1 - t))
            return (
                int(c0[0] + (c1[0] - c0[0]) * u),
                int(c0[1] + (c1[1] - c0[1]) * u),
                int(c0[2] + (c1[2] - c0[2]) * u),
            )
    return _LOGO_GRADIENT_STOPS[-1][1]


def _dist_to_segment(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    denom = dx * dx + dy * dy
    u = 0.0 if denom == 0.0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / denom))
    cx, cy = ax + u * dx, ay + u * dy
    return ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5


def _logo_pixel_rgb(px: int, py: int, size: int = 16) -> tuple[int, int, int] | None:
    """Sample ``media/logo-icon.svg`` geometry at pixel ``(px, py)``."""
    x = (px + 0.5) * (108.0 / size)
    y = (py + 0.5) * (108.0 / size)
    # Rounded square mask (rx=32.4 on 108x108)
    rx = 32.4
    qx = max(abs(x - 54.0) - (54.0 - rx), 0.0)
    qy = max(abs(y - 54.0) - (54.0 - rx), 0.0)
    if (qx * qx + qy * qy) ** 0.5 > rx:
        return None
    # Bold 'N' (three capsules of radius 8) + floating dot (cx=76, cy=18.75, r=6.75)
    in_n = (
        _dist_to_segment(x, y, 32.0, 40.0, 32.0, 84.0) <= 8.0
        or _dist_to_segment(x, y, 32.0, 40.0, 76.0, 84.0) <= 8.0
        or _dist_to_segment(x, y, 76.0, 40.0, 76.0, 84.0) <= 8.0
    )
    in_dot = ((x - 76.0) ** 2 + (y - 18.75) ** 2) ** 0.5 <= 6.75
    if in_n or in_dot:
        return _LOGO_FG_RGB
    return _logo_gradient_rgb(x, y)


def render_logo_banner(version: str) -> str:
    """Render ``media/logo-icon.svg`` as a 16x8 true-color Unicode half-block banner."""
    size = 16
    side_text: dict[int, str] = {
        2: f"  \033[1;38;2;238;241;247mnormify\033[0m \033[38;2;144;169;204mv{version}\033[0m",
        4: "  \033[38;2;144;169;204mDeterministic text & speech normalizer\033[0m",
        5: f"  \033[2mZero-ML • Sub-ms • {len(supported_locales())} locales • 19 normalizers\033[0m",
    }
    rows: list[str] = []
    for row in range(size // 2):
        parts: list[str] = []
        y_top = row * 2
        y_bot = y_top + 1
        for col in range(size):
            top = _logo_pixel_rgb(col, y_top, size)
            bot = _logo_pixel_rgb(col, y_bot, size)
            if top is None and bot is None:
                parts.append(" ")
            elif top is not None and bot is None:
                parts.append(f"\033[38;2;{top[0]};{top[1]};{top[2]}m▀\033[0m")
            elif top is None and bot is not None:
                parts.append(f"\033[38;2;{bot[0]};{bot[1]};{bot[2]}m▄\033[0m")
            elif top == bot:
                assert top is not None
                parts.append(f"\033[38;2;{top[0]};{top[1]};{top[2]}m█\033[0m")
            else:
                assert top is not None and bot is not None
                parts.append(
                    f"\033[38;2;{top[0]};{top[1]};{top[2]}m"
                    f"\033[48;2;{bot[0]};{bot[1]};{bot[2]}m▀\033[0m"
                )
        rows.append("".join(parts) + side_text.get(row, ""))
    return "\n".join(rows) + "\n\n"
