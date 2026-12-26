"""MIT-compatible OpenRGB SDK client and LumenPiano lighting thread."""

import socket
import struct
import threading
import time


HOST = "127.0.0.1"
PORT = 6742
MAGIC = b"ORGB"
HEADER = struct.Struct("<4sIII")
REQUEST_CONTROLLER_COUNT = 0
REQUEST_CONTROLLER_DATA = 1
SET_CLIENT_NAME = 50
UPDATE_LEDS = 1050
CLIENT_NAME = b"LumenPiano (Shiguang Piano)\0"
RETRY_INTERVAL = 1.0
FRAME_INTERVAL = 0.05


def pack_packet(device_idx, packet_id, payload=b""):
    """Build one OpenRGB SDK packet with its little-endian header."""
    return HEADER.pack(MAGIC, device_idx, packet_id, len(payload)) + payload


def unpack_header(data):
    """Decode a complete SDK header."""
    if len(data) != HEADER.size:
        raise ValueError("OpenRGB 包头长度无效")
    magic, device_idx, packet_id, packet_size = HEADER.unpack(data)
    if magic != MAGIC:
        raise ValueError("OpenRGB 包头标识无效")
    return device_idx, packet_id, packet_size


def _recv_exact(sock, size):
    chunks = bytearray()
    while len(chunks) < size:
        chunk = sock.recv(size - len(chunks))
        if not chunk:
            raise ConnectionError("OpenRGB 连接已关闭")
        chunks.extend(chunk)
    return bytes(chunks)


def _recv_packet(sock):
    header = _recv_exact(sock, HEADER.size)
    device_idx, packet_id, packet_size = unpack_header(header)
    if packet_size > 64 * 1024 * 1024:
        raise ValueError("OpenRGB 数据包过大")
    return device_idx, packet_id, _recv_exact(sock, packet_size)


class _Cursor:
    def __init__(self, data):
        self.data = data
        self.offset = 0

    def take(self, size):
        end = self.offset + size
        if size < 0 or end > len(self.data):
            raise ValueError("OpenRGB 设备数据不完整")
        result = self.data[self.offset:end]
        self.offset = end
        return result

    def u16(self):
        return struct.unpack("<H", self.take(2))[0]

    def u32(self):
        return struct.unpack("<I", self.take(4))[0]

    def string(self):
        size = self.u16()
        return self.take(size).split(b"\0", 1)[0].decode("utf-8", errors="replace")


def _skip_mode(cursor):
    cursor.string()
    cursor.take(9 * 4)
    cursor.take(cursor.u16() * 4)


def _skip_zone(cursor):
    cursor.string()
    cursor.take(4 * 4)
    cursor.take(cursor.u16())


def _key_letter(name):
    normalized = name.strip()
    if normalized[:4].lower() == "key:":
        normalized = normalized[4:].strip()
    if len(normalized) == 1 and normalized.upper() in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        return normalized.upper()
    return None


class KeyboardDevice:
    def __init__(self, index, name, led_names):
        self.index = index
        self.name = name
        self.led_names = tuple(led_names)
        self.key_map = {}
        for led_index, led_name in enumerate(self.led_names):
            key = _key_letter(led_name)
            if key is not None:
                self.key_map.setdefault(key, led_index)


def parse_device_data(index, payload):
    """Parse a protocol-0 controller block and return keyboard metadata or None."""
    if len(payload) < 4:
        raise ValueError("OpenRGB 设备数据不完整")
    data_size = struct.unpack_from("<I", payload)[0]
    if data_size != len(payload) - 4:
        raise ValueError("OpenRGB 设备数据长度不匹配")

    cursor = _Cursor(payload[4:])
    device_type = struct.unpack("<i", cursor.take(4))[0]
    name = cursor.string()
    for _ in range(4):
        cursor.string()

    mode_count = cursor.u16()
    cursor.take(4)  # active mode
    for _ in range(mode_count):
        _skip_mode(cursor)
    for _ in range(cursor.u16()):
        _skip_zone(cursor)

    led_names = []
    for _ in range(cursor.u16()):
        led_names.append(cursor.string())
        cursor.take(4)  # protocol-0 LED value

    color_count = cursor.u16()
    cursor.take(color_count * 4)
    if cursor.offset != len(cursor.data):
        raise ValueError("OpenRGB 设备数据包含未知字段")
    if device_type != 3:
        return None
    return KeyboardDevice(index, name, led_names)


class OpenRgbClient:
    """Small protocol-0 client, independent of OpenRGB's GPL-licensed code."""

    def __init__(self, sock):
        self.sock = sock

    def _send(self, device_idx, packet_id, payload=b""):
        self.sock.sendall(pack_packet(device_idx, packet_id, payload))

    def _response(self, expected_id):
        device_idx, packet_id, payload = _recv_packet(self.sock)
        if packet_id != expected_id:
            raise ValueError("OpenRGB 返回了非预期的数据包")
        return device_idx, payload

    def discover_keyboards(self):
        self._send(0, SET_CLIENT_NAME, CLIENT_NAME)
        self._send(0, REQUEST_CONTROLLER_COUNT)
        _, payload = self._response(REQUEST_CONTROLLER_COUNT)
        if len(payload) < 4:
            raise ValueError("OpenRGB 设备数量响应无效")
        count = struct.unpack_from("<I", payload)[0]
        if len(payload) != 4:
            raise ValueError("不支持该 OpenRGB 设备数量响应格式")

        keyboards = []
        for index in range(count):
            self._send(index, REQUEST_CONTROLLER_DATA)
            device_idx, payload = self._response(REQUEST_CONTROLLER_DATA)
            device = parse_device_data(device_idx, payload)
            if device is not None:
                keyboards.append(device)
        return keyboards

    def update_leds(self, device, colors):
        payload = bytearray(struct.pack("<IH", len(colors) * 4 + 2, len(colors)))
        for red, green, blue in colors:
            payload.extend((red, green, blue, 0))
        self._send(device.index, UPDATE_LEDS, payload)


def _rgb(value, fallback):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        return fallback
    if any(not isinstance(component, int) or not 0 <= component <= 255
           for component in value):
        return fallback
    return tuple(value)


def _keys(value):
    if isinstance(value, str):
        value = value.upper()
    try:
        for item in value:
            key = str(item).upper()
            if len(key) == 1 and key in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                yield key
    except TypeError:
        return


class OpenRgbLights(threading.Thread):
    """Drop-in target/status/animation interface for an OpenRGB keyboard."""

    def __init__(self):
        super().__init__()
        self._target = ()
        self._lock = threading.Lock()
        self._animations = {}
        self.wake = threading.Event()
        self.stop_event = threading.Event()
        self.status = "连接中…"
        self.error = ""

    @property
    def target(self):
        with self._lock:
            return self._target

    @target.setter
    def target(self, value):
        with self._lock:
            if value != self._target:
                self._target = value
                self.wake.set()

    def animate(self, key, *, wrong=False):
        normalized = str(key).upper()
        if len(normalized) != 1 or normalized not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            return
        with self._lock:
            if self.stop_event.is_set():
                return
            self._animations[normalized] = (
                (175, 0, 12) if wrong else (0, 235, 195),
                time.monotonic() + 0.4,
            )
            self.wake.set()

    def clear_animations(self):
        with self._lock:
            self._animations.clear()
            self.wake.set()

    def stop(self):
        self.stop_event.set()
        self.clear_animations()

    def _snapshot(self):
        with self._lock:
            target = self._target
            animations = dict(self._animations)
            self.wake.clear()
        return target, animations

    @staticmethod
    def _colors(device, target, animations, now):
        default = (14, 14, 14) if not target else (0, 0, 0)
        fields = list(target[:8])
        fields.extend([None] * (8 - len(fields)))
        now_keys, upcoming, wrong, background, held, left, right, palette = fields
        default = _rgb(background, default)
        palette = palette if isinstance(palette, (tuple, list)) and len(palette) == 2 else (
            (12, 82, 225), (235, 86, 6))
        left_color = _rgb(palette[0], (12, 82, 225))
        right_color = _rgb(palette[1], (235, 86, 6))

        colors = [default] * len(device.led_names)

        def color_keys(keys, color):
            for key in _keys(keys):
                led_index = device.key_map.get(key)
                if led_index is not None:
                    colors[led_index] = color

        color_keys(upcoming, (60, 24, 0))
        color_keys(now_keys, (0, 175, 145))
        color_keys(left, left_color)
        color_keys(right, right_color)
        color_keys(wrong, (175, 0, 12))
        color_keys(held, (100, 50, 175))
        for key, (color, expires) in animations.items():
            if expires > now:
                led_index = device.key_map.get(key)
                if led_index is not None:
                    colors[led_index] = color
        return colors

    def run(self):
        while not self.stop_event.is_set():
            sock = None
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(1.0)
                sock.connect((HOST, PORT))
                client = OpenRgbClient(sock)
                keyboards = client.discover_keyboards()
                if not keyboards:
                    self.status = "未找到键盘设备"
                    raise LookupError("OpenRGB 未发现 Keyboard 类型设备")

                self.status = "OpenRGB 已连接"
                self.error = ""
                last_frames = {}
                while not self.stop_event.is_set():
                    target, animations = self._snapshot()
                    now = time.monotonic()
                    expired = [key for key, (_, expires) in animations.items()
                               if expires <= now]
                    if expired:
                        with self._lock:
                            for key in expired:
                                if (key in self._animations
                                        and self._animations[key][1] <= now):
                                    del self._animations[key]

                    for device in keyboards:
                        colors = self._colors(device, target, animations, now)
                        if last_frames.get(device.index) != colors:
                            client.update_leds(device, colors)
                            last_frames[device.index] = colors
                    self.wake.wait(FRAME_INTERVAL)
                break
            except ConnectionRefusedError as exc:
                self.status = "OpenRGB 未启动"
                self.error = str(exc)
            except Exception as exc:
                if self.status != "未找到键盘设备":
                    self.status = "OpenRGB 连接失败"
                self.error = str(exc)
            finally:
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass

            if self.stop_event.wait(RETRY_INTERVAL):
                break
