#!/usr/bin/env python3
"""OpenDeck device plugin for Drehwerk. Linux only, Python standard library only."""
import array, base64, glob, json, math, os, re, select, socket, struct, subprocess, sys, termios, time

FLATPAK = os.path.exists("/.flatpak-info")


def log(*a):
    print(*a, flush=True)


class WebSocket:
    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port))
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET / HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\n"
                           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                           "Sec-WebSocket-Version: 13\r\n\r\n").encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("handshake failed")
            buf += chunk
        head, self.buf = buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise ConnectionError("handshake rejected")
        self.parts = b""

    def _frame(self, opcode, data):
        n = len(data)
        head = bytes([0x80 | opcode])
        if n < 126:
            head += bytes([0x80 | n])
        elif n < 65536:
            head += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            head += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def send(self, obj):
        self._frame(1, json.dumps(obj).encode())

    def receive(self, readable):
        if readable:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("OpenDeck closed the connection")
            self.buf += chunk
        out = []
        while len(self.buf) >= 2:
            b0, b1 = self.buf[0], self.buf[1]
            n, off = b1 & 0x7F, 2
            if n >= 126:
                size = 2 if n == 126 else 8
                if len(self.buf) < off + size:
                    break
                n = int.from_bytes(self.buf[off:off + size], "big")
                off += size
            if len(self.buf) < off + n:
                break
            data, self.buf = self.buf[off:off + n], self.buf[off + n:]
            op = b0 & 0x0F
            if op == 8:
                raise ConnectionError("OpenDeck closed the connection")
            if op == 9:
                self._frame(10, data)
            elif op in (0, 1, 2):
                self.parts += data
                if b0 & 0x80:
                    out.append(self.parts)
                    self.parts = b""
        return [json.loads(m) for m in out]


DEFAULT_RING_LEDS = 8  # until a board has said otherwise


class Board:
    def __init__(self, path):
        self.fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            a = termios.tcgetattr(self.fd)
            a[0] = a[1] = a[3] = 0
            a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
            a[4] = a[5] = termios.B115200
            termios.tcsetattr(self.fd, termios.TCSANOW, a)
            self.buf = b""
            self.count, self.ring_leds = self._probe()
        except Exception:
            os.close(self.fd)
            raise

    def _probe(self):
        end = time.time() + 4  # classic ESP32 boards reset when the port opens
        while time.time() < end:
            self.write("?")
            if select.select([self.fd], [], [], 0.5)[0]:
                for line in self.read():
                    m = re.match(r"HELLO DREHWERK 1 (\d+)(?: (\d+))?$", line)
                    if m:
                        return int(m.group(1)), int(m.group(2) or DEFAULT_RING_LEDS)
        raise OSError("no Drehwerk answer")

    def write(self, line):
        os.write(self.fd, (line + "\n").encode())

    def read(self):
        chunk = os.read(self.fd, 4096)
        if not chunk:
            raise OSError("board disconnected")
        *lines, self.buf = (self.buf + chunk).split(b"\n")
        return [l.decode(errors="ignore").strip() for l in lines]

    def close(self):
        os.close(self.fd)


def find_board(port):
    ports = [port] if port != "auto" else sorted(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*"))
    for p in ports:
        try:
            board = Board(p)
            log("board found on", p, "encoders:", board.count, "LEDs per ring:", board.ring_leds)
            return board
        except (OSError, termios.error) as e:
            log(p, e)
    return None


def run(*cmd):
    if FLATPAK:
        cmd = ("flatpak-spawn", "--host") + cmd
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=1,
                              env={**os.environ, "LC_ALL": "C"}).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def app_streams(name):
    try:
        streams = json.loads(run("pactl", "-f", "json", "list", "sink-inputs") or "[]")
    except json.JSONDecodeError:
        return []
    out = []
    for s in streams:
        props = s.get("properties", {})
        label = props.get("application.name") or props.get("application.process.binary") or ""
        ident = label + " " + props.get("application.process.binary", "")
        if s.get("volume") and name.lower() in ident.lower():
            pct = max(int(c["value_percent"].strip().rstrip("%")) for c in s["volume"].values())
            out.append({"index": str(s["index"]), "name": label, "percent": pct, "mute": bool(s.get("mute"))})
    return out


TARGETS = {"sink": "@DEFAULT_AUDIO_SINK@", "source": "@DEFAULT_AUDIO_SOURCE@"}
PACTL_KIND = {"sink": "sinks", "source": "sources"}
_device_cache = {}


def devices(kind, fresh=False):
    """All sinks or sources (virtual ones included) as dicts with name, description, percent, mute."""
    cached = _device_cache.get(kind)
    if cached and not fresh and time.time() - cached[0] < 0.15:
        return cached[1]
    try:
        raw = json.loads(run("pactl", "-f", "json", "list", PACTL_KIND[kind]) or "[]")
    except json.JSONDecodeError:
        raw = []
    out = []
    for d in raw:
        vols = [int(c["value_percent"].strip().rstrip("%")) for c in (d.get("volume") or {}).values()]
        out.append({"name": d["name"], "description": d.get("description") or d["name"],
                    "percent": max(vols) if vols else 0, "mute": bool(d.get("mute"))})
    _device_cache[kind] = (time.time(), out)
    return out


def find_device(kind, name, fresh=False):
    return next((d for d in devices(kind, fresh) if d["name"] == name), None)


def level(settings):
    """(percent, muted) for a dial's settings; percent -1 means nothing to show."""
    source = settings.get("source", "sink")
    device = settings.get("device")
    if source in TARGETS and device:
        d = find_device(source, device)
        if d:
            return min(100, d["percent"]), int(d["mute"])
    elif source in TARGETS:
        out = run("wpctl", "get-volume", TARGETS[source])
        m = re.search(r"Volume:\s*([\d.]+)", out)
        if m:
            return min(100, round(float(m.group(1)) * 100)), int("MUTED" in out)
    elif source == "app" and settings.get("app"):
        streams = app_streams(settings["app"])
        if streams:
            return min(100, streams[0]["percent"]), int(streams[0]["mute"])
    return -1, 0


def change(settings, ticks=0, toggle_mute=False):
    source = settings.get("source", "sink")
    device = settings.get("device")
    delta = ticks * int(settings.get("step", 4))
    if source in TARGETS and device:
        d = find_device(source, device, fresh=True)
        if not d:
            return
        if toggle_mute:
            run("pactl", f"set-{source}-mute", device, "toggle")
        elif delta:
            run("pactl", f"set-{source}-volume", device, f"{max(0, min(100, d['percent'] + delta))}%")
    elif source in TARGETS:
        if toggle_mute:
            run("wpctl", "set-mute", TARGETS[source], "toggle")
        elif delta:
            run("wpctl", "set-volume", "-l", "1.0", TARGETS[source], f"{abs(delta)}%{'+' if delta > 0 else '-'}")
    elif source == "app" and settings.get("app"):
        streams = app_streams(settings["app"])
        for s in streams:
            if toggle_mute:
                run("pactl", "set-sink-input-mute", s["index"], "0" if streams[0]["mute"] else "1")
            elif delta:
                run("pactl", "set-sink-input-volume", s["index"], f"{max(0, min(100, s['percent'] + delta))}%")


def meter_command(spec):
    """Command that records what a volume spec controls, or None if there is nothing to record."""
    source, device = spec.get("source", "sink"), spec.get("device")
    if source == "app":
        streams = app_streams(spec["app"]) if spec.get("app") else []
        if not streams:
            return None
        target = ("--monitor-stream=" + streams[0]["index"],)
    elif source not in TARGETS:
        return None
    elif not device:
        target = ("-d", "@DEFAULT_MONITOR@" if source == "sink" else "@DEFAULT_SOURCE@")
    elif find_device(source, device):
        target = ("-d", device + ".monitor" if source == "sink" else device)
    else:
        return None  # parec would silently record the default device instead
    return ("parec", "--raw", "--format=s16le", "--rate=8000", "--channels=1", "--latency-msec=40") + target


class Meter:
    """Live level of one audio stream, read from a running parec."""

    FLOOR_DB = -48  # shown as 0
    FALL = 150      # percent per second

    def __init__(self, command):
        argv = list(command)
        if FLATPAK:
            argv = ["flatpak-spawn", "--host", "--watch-bus"] + argv
        self.value, self.updated, self.rest = 0, time.time(), b""
        try:
            self.proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL)
            self.fd = self.proc.stdout.fileno()
        except OSError as e:
            log("cannot start level meter:", e)
            self.proc, self.fd = None, None

    def feed(self, data, now):
        data = self.rest + data
        even = len(data) & ~1
        samples, self.rest = array.array("h", data[:even]), data[even:]  # s16le, like every supported PC
        peak = max(map(abs, samples), default=0)
        db = 20 * math.log10(peak / 32768) if peak else self.FLOOR_DB
        level = max(0, min(100, round(100 * (1 - db / self.FLOOR_DB))))
        # rises at once, falls slowly
        self.value = max(level, self.value - round(self.FALL * (now - self.updated)))
        self.updated = now

    def read(self):
        """False once the recording has ended."""
        data = os.read(self.fd, 4096)
        if data:
            self.feed(data, time.time())
        return bool(data)

    def close(self):
        if self.proc:
            self.proc.kill()
            self.proc.wait()
            self.proc.stdout.close()
            self.proc, self.fd = None, None


class Mouse:
    """Virtual mouse (uinput) for the Scroll action; created on first use, needs access to /dev/uinput."""

    EV_SYN, EV_KEY, EV_REL = 0, 1, 2
    REL_HWHEEL, REL_WHEEL, REL_WHEEL_HI_RES, REL_HWHEEL_HI_RES = 6, 8, 11, 12
    BTN = {"left": 0x110, "right": 0x111, "middle": 0x112}

    def __init__(self):
        self.fd = None
        self.retry = 0

    def open(self):
        if self.fd is not None or time.time() < self.retry:
            return self.fd is not None
        self.retry = time.time() + 5
        try:
            import fcntl
            fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
            ioc = lambda d, n, size: (d << 30) | (size << 16) | (ord("U") << 8) | n
            set_bit = lambda n, v: fcntl.ioctl(fd, ioc(1, n, 4), v)
            set_bit(100, self.EV_KEY)   # UI_SET_EVBIT
            set_bit(100, self.EV_REL)
            for code in self.BTN.values():
                set_bit(101, code)      # UI_SET_KEYBIT
            for code in (self.REL_HWHEEL, self.REL_WHEEL, self.REL_WHEEL_HI_RES, self.REL_HWHEEL_HI_RES):
                set_bit(102, code)      # UI_SET_RELBIT
            name = b"Drehwerk scroll"
            # struct uinput_setup: input_id (bustype, vendor, product, version), name[80], ff_effects_max
            fcntl.ioctl(fd, ioc(1, 3, 92), struct.pack("<HHHH80sI", 0x06, 0x1209, 0xD7E1, 1, name, 0))
            fcntl.ioctl(fd, ioc(0, 1, 0))  # UI_DEV_CREATE
            time.sleep(0.2)  # let the compositor pick the new device up
            self.fd = fd
            log("virtual mouse created")
        except (OSError, ImportError) as e:
            log("cannot create virtual mouse (/dev/uinput):", e)
        return self.fd is not None

    def emit(self, *events):
        if not self.open():
            return
        data = b"".join(struct.pack("llHHi", 0, 0, t, c, v) for t, c, v in events + ((self.EV_SYN, 0, 0),))
        try:
            os.write(self.fd, data)
        except OSError as e:
            log("mouse write failed:", e)
            os.close(self.fd)
            self.fd = None

    def scroll(self, notches, horizontal=False):
        wheel, hires = (self.REL_HWHEEL, self.REL_HWHEEL_HI_RES) if horizontal else (self.REL_WHEEL, self.REL_WHEEL_HI_RES)
        for _ in range(abs(notches)):
            step = 1 if notches > 0 else -1
            self.emit((self.EV_REL, hires, 120 * step), (self.EV_REL, wheel, step))

    def click(self, button):
        code = self.BTN.get(button)
        if code:
            self.emit((self.EV_KEY, code, 1))
            self.emit((self.EV_KEY, code, 0))


MOUSE = Mouse()
PREFIX = "io.github.jackofmosttraits.drehwerk."
SCROLL, LIST, SWITCH, CUSTOM = (PREFIX + n for n in ("scroll", "list", "switch", "custom"))
children = []   # spawned commands, reaped in Dials.tick


def spawn(command):
    if not command.strip():
        return
    argv = ["sh", "-c", command]
    if FLATPAK:
        argv = ["flatpak-spawn", "--host"] + argv
    try:
        children.append(subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, start_new_session=True))
    except OSError as e:
        log("cannot run", command, e)


def set_default(spec):
    kind, device = spec.get("source", "sink"), spec.get("device")
    if kind in PACTL_KIND and device:
        run("pactl", f"set-default-{kind}", device)


# A "spec" says what a dial does. Rotate specs: volume, scroll. Press specs: mute, click, device, command.
# Volume and mute specs use the same keys as the Volume action: source, device, app, step.
def rotate_spec(spec, ticks):
    kind = spec.get("kind")
    if kind == "volume":
        change(spec, ticks=ticks)
    elif kind == "scroll" and ticks:
        # clockwise scrolls down (negative wheel value) unless inverted
        direction = 1 if spec.get("invert") else -1
        MOUSE.scroll(ticks * direction * int(spec.get("step", 1)), spec.get("axis") == "horizontal")


def press_spec(spec):
    kind = spec.get("kind")
    if kind == "mute":
        change(spec, toggle_mute=True)
    elif kind == "click":
        MOUSE.click(spec.get("button", "left"))
    elif kind == "device":
        set_default(spec)
    elif kind == "command":
        spawn(spec.get("command", ""))


def spec_level(rotate, press=None):
    """Ring level of a dial: the rotate spec if it is a volume, else the press spec if it is a mute."""
    for spec in (rotate or {}, press or {}):
        if spec.get("kind") in ("volume", "mute"):
            return level(spec)
    return -1, 0


def level_title(pct, mute):
    return "-" if pct < 0 else "mute" if mute else f"{pct}%"


# colour order of the "C" command, with the firmware's defaults
RING_COLORS = (("low", "00ff00"), ("mid", "ffbf00"), ("high", "ff0000"), ("muted", "ff0000"),
               ("selected", "5aa0ff"), ("other", "000019"))


def ring_style(settings):
    """Arguments of the "C" command for a dial's "ring" settings; anything invalid means default."""
    ring = settings.get("ring")
    ring = ring if isinstance(ring, dict) else {}
    try:
        brightness = max(0, min(100, int(ring.get("brightness", 100))))
    except (TypeError, ValueError):
        brightness = 100
    colors = []
    for key, default in RING_COLORS:
        m = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(ring.get(key, "")))
        colors.append(m.group(1).lower() if m else default)
    return " ".join([str(brightness)] + colors)


class Dials:
    """The dial actions that are currently placed on a device."""

    def __init__(self, ws, device):
        self.ws, self.device, self.items = ws, device, {}
        self.max_items = DEFAULT_RING_LEDS  # one per LED of a ring, reported by the board
        self.meters = {}  # command -> Meter, shared by dials with the same target
        self.live = {}    # ring position -> command of the meter it shows
        self.shown = {}   # ring position -> last level sent from a meter
        self.volume = {}  # ring position -> set volume, shown dimmed under the live level

    # --- what each action does -------------------------------------------------------------
    def entries(self, item):
        key = "items" if item["action"] == LIST else "modes"
        return [e for e in (item["settings"].get(key) or []) if isinstance(e, dict)][:self.max_items]

    def rotate(self, item, ticks):
        s, action = item["settings"], item["action"]
        if action == SCROLL:
            rotate_spec({"kind": "scroll", **s}, ticks)
        elif action == LIST:
            n = len(self.entries(item))
            if n:
                item["sel"] = (item["sel"] + ticks) % n
        elif action == SWITCH:
            modes = self.entries(item)
            if modes:
                rotate_spec(modes[item["sel"] % len(modes)].get("rotate") or {}, ticks)
        elif action == CUSTOM:
            rotate_spec(s.get("rotate") or {}, ticks)
        else:
            change(s, ticks=ticks)

    def press(self, item, long=False):
        s, action = item["settings"], item["action"]
        if action == SCROLL:
            MOUSE.click(s.get("press", "middle"))
        elif action == LIST:
            entries = self.entries(item)
            if entries:
                press_spec(entries[item["sel"] % len(entries)].get("press") or {})
        elif action == SWITCH:
            n = len(self.entries(item))
            if n:
                item["sel"] = (item["sel"] + 1) % n
        elif action == CUSTOM:
            press_spec(s.get("long" if long else "press") or {})
        else:
            change(s, toggle_mute=True)

    def has_long(self, item):
        return item["action"] == CUSTOM and (item["settings"].get("long") or {}).get("kind", "none") != "none"

    def meter_spec(self, item):
        """The volume spec whose live level a dial shows, or None."""
        s, action = item["settings"], item["action"]
        if not (isinstance(s.get("ring"), dict) and s["ring"].get("meter")) or action in (SCROLL, LIST):
            return None
        if action == SWITCH:
            modes = self.entries(item)
            specs = [modes[item["sel"] % len(modes)].get("rotate")] if modes else []
        elif action == CUSTOM:
            specs = [s.get("rotate"), s.get("press")]
        else:
            return s
        return next((x for x in specs if x and x.get("kind") in ("volume", "mute")), None)

    def live_command(self, item, ring):
        """Meter command if the ring should show the live level now, else None."""
        spec = self.meter_spec(item)
        if spec is None or ring[0] != "L":
            return None
        now, setting = time.time(), (ring[1], ring[2])
        # after a change, show the set volume for a moment
        if item.get("setting", setting) != setting:
            item["hold"] = now + 1.5
        item["setting"] = setting
        if ring[1] < 0 or ring[2] or now < item.get("hold", 0):
            return None
        return meter_command(spec)

    def read_meter(self, fd, board):
        for command, meter in self.meters.items():
            if meter.fd == fd:
                if meter.read():
                    self.show_meters(board)
                else:
                    meter.close()  # kept with fd None until retry_at, so it is not restarted at once
                    meter.retry_at = time.time() + 2
                return

    def show_meters(self, board):
        for position, command in self.live.items():
            value = self.meters[command].value
            if self.shown.get(position) != value:
                self.shown[position] = value
                board.write(f"L {position} {value} 0 {self.volume[position]}")

    def meter_fds(self):
        return [m.fd for m in self.meters.values() if m.fd is not None]

    def update_meters(self, live):
        """Starts and stops recordings so that exactly the wanted ones run."""
        now = time.time()
        for command in list(self.meters):
            meter = self.meters[command]
            if command not in live.values() or (meter.fd is None and now >= getattr(meter, "retry_at", 0)):
                meter.close()
                del self.meters[command]
        for command in live.values():
            if command not in self.meters:
                self.meters[command] = Meter(command)
        for meter in self.meters.values():
            if now - meter.updated > 0.3:  # nothing arrives, e.g. the app is paused
                meter.value = 0
        self.live, self.shown = live, {p: v for p, v in self.shown.items() if p in live}

    def view(self, item):
        """(ring command, title) for a dial."""
        s, action = item["settings"], item["action"]
        if action == SCROLL:
            return ("L", -1, 0), "scroll"
        if action == LIST:
            entries = self.entries(item)
            if not entries:
                return ("L", -1, 0), "-"
            sel = item["sel"] % len(entries)
            return ("S", sel, len(entries)), str(entries[sel].get("label") or f"#{sel + 1}")
        if action == SWITCH:
            modes = self.entries(item)
            if not modes:
                return ("L", -1, 0), "-"
            mode = modes[item["sel"] % len(modes)]
            pct, mute = spec_level(mode.get("rotate"))
            label = str(mode.get("label") or "")
            return ("L", pct, mute), (label + "\n" if label else "") + level_title(pct, mute)
        if action == CUSTOM:
            pct, mute = spec_level(s.get("rotate"), s.get("press"))
            return ("L", pct, mute), (level_title(pct, mute) if pct >= 0 else str(s.get("label") or "-"))
        pct, mute = level(s)
        return ("L", pct, mute), level_title(pct, mute)

    # --- events ----------------------------------------------------------------------------
    def handle(self, msg):
        name, context, payload = msg.get("event"), msg.get("context"), msg.get("payload") or {}
        if name == "willAppear" and payload.get("controller") == "Encoder":
            self.items[context] = {"action": msg.get("action"), "device": msg.get("device"),
                                   "position": payload["coordinates"]["column"],
                                   "settings": payload.get("settings") or {}, "title": None,
                                   "sel": 0, "down_at": None}
        elif name == "willDisappear":
            self.items.pop(context, None)
        elif name in ("propertyInspectorDidAppear", "sendToPlugin"):
            self.send_lists(msg.get("action"), context)
        elif context in self.items:
            item = self.items[context]
            if name == "didReceiveSettings":
                item["settings"] = payload.get("settings") or {}
                item["title"] = None
            elif name == "dialRotate":
                self.rotate(item, payload["ticks"])
            elif name == "dialDown":
                if self.has_long(item):
                    item["down_at"], item["long_done"] = time.time(), False  # decided on release or timeout
                else:
                    self.press(item)
            elif name == "dialUp":
                if item["down_at"] is not None and not item["long_done"]:
                    self.press(item)
                item["down_at"] = None
            else:
                return False
        else:
            return False
        return True

    def tick(self):
        """Fires long presses while the dial is still held, and reaps finished commands."""
        now = time.time()
        for item in self.items.values():
            if item["down_at"] is not None and not item["long_done"]:
                if now - item["down_at"] >= int(item["settings"].get("long_ms") or 500) / 1000:
                    item["long_done"] = True
                    self.press(item, long=True)
        children[:] = [c for c in children if c.poll() is None]

    def send_lists(self, action, context):
        if action == SCROLL:
            return
        names = sorted({s["name"] for s in app_streams("") if s["name"]})
        lists = {kind: [{"name": d["name"], "description": d["description"]} for d in devices(kind, True)]
                 for kind in PACTL_KIND}
        self.ws.send({"event": "sendToPropertyInspector", "action": action, "context": context,
                      "payload": {"apps": names, "max_items": self.max_items, **lists}})

    def refresh(self, board):
        if board:
            self.max_items = board.ring_leds
        rings = [("L", -1, 0)] * (board.count if board else 0)
        styles = [ring_style({})] * len(rings)
        live = {}
        for context, item in self.items.items():
            ring, title = self.view(item)
            if title != item["title"]:
                item["title"] = title
                self.ws.send({"event": "setTitle", "context": context, "payload": {"title": title}})
            if item["device"] == self.device and item["position"] < len(rings):
                rings[item["position"]] = ring
                styles[item["position"]] = ring_style(item["settings"])
                command = self.live_command(item, ring)
                if command:
                    live[item["position"]] = command
                    self.volume[item["position"]] = ring[1]
        # sent every time: it doubles as the keep-alive for the board
        self.update_meters(live)
        for i, ring in enumerate(rings):
            board.write(f"C {i} {styles[i]}")
            if i not in live:
                board.write(f"{ring[0]} {i} {ring[1]} {ring[2]}")
        self.shown.clear()  # send the meters again, even if unchanged
        if board:
            self.show_meters(board)


def main():
    args = dict(zip(sys.argv[1::2], sys.argv[2::2]))
    ws = WebSocket(int(args["-port"]))
    ws.send({"event": args["-registerEvent"], "uuid": args["-pluginUUID"]})
    board, device, brightness = None, "jk-drehwerk-1", 100
    next_scan = next_poll = 0
    dials = Dials(ws, device)

    def event(name, **payload):
        ws.send({"event": name, "payload": {"device": device, **payload}})

    while True:
        now = time.time()
        try:
            if board is None and now >= next_scan:
                next_scan = now + 3
                board = find_board(os.environ.get("DREHWERK_PORT", "auto"))
                if board:
                    ws.send({"event": "registerDevice", "payload": {
                        "id": device, "name": "Drehwerk", "rows": 0,
                        # OpenDeck sizes the dial row as columns * 132 px; 0 made it overflow to the right.
                        "columns": board.count,
                        "encoders": board.count, "type": 7}})
                    board.write(f"H {brightness}")
            if now >= next_poll:
                next_poll = now + 0.2
                dials.refresh(board)
            dials.tick()

            fds = [ws.sock] + ([board.fd] if board else []) + dials.meter_fds()
            ready = select.select(fds, [], [], 0.05)[0]

            for msg in ws.receive(ws.sock in ready):
                if msg.get("event") == "setBrightness" and msg.get("device") == device:
                    brightness = msg["brightness"]
                    if board:
                        board.write(f"H {brightness}")
                elif dials.handle(msg):
                    next_poll = 0

            for fd in ready:
                if board and fd not in (ws.sock, board.fd):
                    dials.read_meter(fd, board)

            if board and board.fd in ready:
                for line in board.read():
                    p = line.split()
                    if len(p) == 3 and p[0] == "R":
                        event("encoderChange", position=int(p[1]), ticks=int(p[2]))
                        next_poll = min(next_poll, time.time() + 0.05)
                    elif len(p) == 3 and p[0] == "B":
                        event("encoderDown" if p[2] == "1" else "encoderUp", position=int(p[1]))
                        next_poll = min(next_poll, time.time() + 0.05)
        except ConnectionError:
            dials.update_meters({})
            return
        except (OSError, termios.error) as e:
            log("board lost:", e)
            if board:
                board.close()
                board = None
                dials.update_meters({})
                ws.send({"event": "deregisterDevice", "payload": device})


if __name__ == "__main__":
    main()
