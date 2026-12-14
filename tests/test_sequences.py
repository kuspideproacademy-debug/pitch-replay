from pitch_replay.sequences import path_at, position_at, validate_sequences


def test_position_at_interpolates_between_keyframes():
    sequence = {"keyframes": [
        {"frame": 10, "x": 0.1, "y": 0.2},
        {"frame": 20, "x": 0.9, "y": 0.8},
    ]}
    assert position_at(sequence, 15) == (0.5, 0.5)


def test_position_at_is_inactive_outside_keyframe_range():
    sequence = {"keyframes": [{"frame": 5, "x": 0.3, "y": 0.4}]}
    assert position_at(sequence, 4) is None
    assert position_at(sequence, 5) == (0.3, 0.4)
    assert position_at(sequence, 6) is None


def test_path_at_adds_interpolated_current_position():
    sequence = {"keyframes": [
        {"frame": 0, "x": 0.0, "y": 0.0},
        {"frame": 10, "x": 1.0, "y": 1.0},
    ]}
    assert path_at(sequence, 5) == [(0.0, 0.0), (0.5, 0.5)]


def test_validate_sequences_sorts_and_deduplicates_frames():
    items = [{"label": "9", "kind": "player", "colour": "#FFD166", "keyframes": [
        {"frame": 8, "x": 0.8, "y": 0.8},
        {"frame": 2, "x": 0.2, "y": 0.2},
        {"frame": 8, "x": 0.9, "y": 0.9},
        {"frame": 99, "x": 0.5, "y": 0.5},
    ]}]
    result = validate_sequences(items, 20)
    assert [point["frame"] for point in result[0]["keyframes"]] == [2, 8]
    assert result[0]["keyframes"][-1]["x"] == 0.9


def test_validate_sequences_discards_invalid_coordinates():
    items = [{"keyframes": [
        {"frame": 1, "x": float("nan"), "y": 0.5},
        {"frame": 2, "x": 0.5, "y": 1.2},
    ]}]
    assert validate_sequences(items, 10) == []
