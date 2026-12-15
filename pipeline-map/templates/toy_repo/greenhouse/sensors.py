"""Toy sensor readers (made-up example)."""
TEMP_PIN = 4
HUMID_PIN = 5
SAMPLE_PERIOD_S = 30
TEMP_RANGE_C = (-10.0, 60.0)


def read_temperature(bus):
    """Return degrees Celsius from the temperature probe."""
    raw = bus.read(TEMP_PIN)
    return raw * 0.1


def read_humidity(bus):
    """Return relative humidity in percent."""
    raw = bus.read(HUMID_PIN)
    return raw * 0.5


def make_frame(temp, humid):
    """Join both readings into one frame, rejecting out-of-range values."""
    if not TEMP_RANGE_C[0] <= temp <= TEMP_RANGE_C[1]:
        raise ValueError("temperature out of range")
    return {"temp_c": temp, "humid_pct": humid}
