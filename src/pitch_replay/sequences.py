"""Validated keyframe sequences for manually animated tactical actors."""

from __future__ import annotations

import math


_ALLOWED_COLOURS = {"#FFD166", "#FFFFFF", "#FF6B6B", "#65D6A6", "#65B8FF"}


def validate_sequences(items, total_frames):
    """Normalize sequence data and discard malformed actors/keyframes."""
    result = []
    for index, raw in enumerate(items or []):
        if not isinstance(raw, dict):
            continue
        label = str(raw.get("label", "")).strip()[:48] or f"Elemento {index + 1}"
        kind = raw.get("kind", "player")
        if kind not in ("player", "ball"):
            kind = "player"
        colour = raw.get("colour", "#FFD166")
        if colour not in _ALLOWED_COLOURS:
            colour = "#FFD166"
        points = []
        for point in raw.get("keyframes", []):
            if not isinstance(point, dict):
                continue
            try:
                frame = int(point["frame"])
                x, y = float(point["x"]), float(point["y"])
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            if (0 <= frame < total_frames and math.isfinite(x) and math.isfinite(y)
                    and 0 <= x <= 1 and 0 <= y <= 1):
                points.append({"frame": frame, "x": x, "y": y})
        points.sort(key=lambda p: p["frame"])
        # One position per frame: the last authored point wins.
        unique = {point["frame"]: point for point in points}
        points = [unique[frame] for frame in sorted(unique)]
        if points:
            result.append({"label": label, "kind": kind, "colour": colour, "keyframes": points})
    return result


def position_at(sequence, frame):
    """Linearly interpolate normalized pitch position at a frame."""
    points = sequence.get("keyframes", [])
    if not points or frame < points[0]["frame"] or frame > points[-1]["frame"]:
        return None
    if len(points) == 1:
        return points[0]["x"], points[0]["y"]
    for left, right in zip(points, points[1:]):
        if left["frame"] <= frame <= right["frame"]:
            span = right["frame"] - left["frame"]
            if span <= 0:
                return right["x"], right["y"]
            amount = (frame - left["frame"]) / span
            return (
                left["x"] + (right["x"] - left["x"]) * amount,
                left["y"] + (right["y"] - left["y"]) * amount,
            )
    return None


def path_at(sequence, frame):
    """Return authored path points up to the current frame, including interpolation."""
    points = sequence.get("keyframes", [])
    if not points or frame < points[0]["frame"]:
        return []
    visible = [point for point in points if point["frame"] <= frame]
    current = position_at(sequence, frame)
    if current is not None and (not visible or visible[-1]["frame"] != frame):
        visible.append({"frame": frame, "x": current[0], "y": current[1]})
    return [(point["x"], point["y"]) for point in visible]
