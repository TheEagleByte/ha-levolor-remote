"""Constants for the Levolor BLE Blinds integration."""

from enum import IntEnum

DOMAIN = "levolor_ble"

# Device identification
LEVOLOR_DEVICE_NAME = "Levolor"

# GATT Characteristic UUIDs
COMMAND_CHAR_UUID = "ab529201-5310-483a-b4d3-7f1eaa8134a0"
INIT_CHAR_UUID = "ab529101-5310-483a-b4d3-7f1eaa8134a0"

# Protocol constants
# Value written to INIT_CHAR_UUID to arm the RF transmitter. It differs between
# remotes, so it is stored per config entry. LEGACY_REMOTE_CODE is the value that
# was hard-coded before it became configurable.
LEGACY_REMOTE_CODE = "88FA"
CMD_PREFIX = 0xF1

# Connection settings
DEFAULT_RETRY_COUNT = 3
COMMAND_DELAY = 0.3  # seconds to wait after command before disconnect


class Action(IntEnum):
    """Blind action codes for BLE protocol."""

    OPEN = 0x01
    CLOSE = 0x02
    TILT_OPEN = 0x03
    TILT_CLOSE = 0x04
    FAVORITE = 0x05
    STOP = 0x06


# Config entry keys
CONF_ADDRESS = "address"
CONF_CHANNEL = "channel"
CONF_BLIND_NAME = "blind_name"
CONF_REMOTE_CODE = "remote_code"


def channel_byte(channel: int) -> int:
    """Return the channel byte: a bit mask with one bit per channel."""
    return 1 << (channel - 1)


def normalize_remote_code(value: str) -> str:
    """Return the code as 4 upper-case hex digits, or raise ValueError."""
    code = "".join(c for c in value if c not in " :-").upper()
    if code.startswith("0X"):
        code = code[2:]
    if len(code) != 4 or any(c not in "0123456789ABCDEF" for c in code):
        raise ValueError("remote code must be 2 bytes of hex")
    return code
