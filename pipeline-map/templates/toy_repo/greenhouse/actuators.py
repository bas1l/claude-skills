"""Toy actuators (made-up example)."""
VALVE_PORT = 17
FAN_PORT = 18
FAN_STEPS = 4
ACK_TIMEOUT_S = 2


def send_valve(bus, percent):
    """Send the valve opening to the field controller."""
    bus.write(VALVE_PORT, int(percent))


def drive_valve(device, percent):
    """Field side: move the valve motor and return the measured opening."""
    return device.move(percent)


def acknowledge(device):
    """Field side: report the final opening within the timeout."""
    return device.wait_ack(ACK_TIMEOUT_S)


def set_fan(bus, level):
    """Pick one of the fan steps."""
    bus.write(FAN_PORT, min(level, FAN_STEPS))
