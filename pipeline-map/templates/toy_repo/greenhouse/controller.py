"""Toy control loop (made-up example)."""
KP = 0.8
KI = 0.05
HARD_LIMIT_C = 38.0


def compare(frame, setpoint, previous_error):
    """Error between the frame and the setpoint, smoothed with the previous error."""
    error = frame["temp_c"] - setpoint
    return 0.7 * error + 0.3 * previous_error


def within_limits(frame):
    """Safe-limit decision: True while the temperature stays below the hard limit."""
    return frame["temp_c"] < HARD_LIMIT_C


def valve_command(error, integral):
    """PI controller: valve opening in percent."""
    out = KP * error + KI * integral
    return max(0.0, min(100.0, out))


def raise_alarm(frame):
    """Write an alarm line for the operator."""
    return f"ALARM temp {frame['temp_c']}"
