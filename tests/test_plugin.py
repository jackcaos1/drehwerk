#!/usr/bin/env python3
"""Runs the plugin against a fake OpenDeck (WebSocket), a fake board (pty) and a fake wpctl."""
import json, os, pty, select, socket, subprocess, tempfile, time, tty

PLUGIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                      "io.github.jackofmosttraits.drehwerk.sdPlugin", "drehwerk.py")

tmp = tempfile.mkdtemp()
calls = os.path.join(tmp, "calls")
with open(os.path.join(tmp, "wpctl"), "w") as f:
    f.write(f'#!/bin/sh\necho "$@" >> "{calls}"\necho "Volume: 0.45"\n')
os.chmod(os.path.join(tmp, "wpctl"), 0o755)

# fake parec: a steady full-scale signal
with open(os.path.join(tmp, "parec"), "w") as f:
    f.write(f'#!/usr/bin/env python3\nimport sys, time\nopen("{tmp}/parec_args", "a").write(" ".join(sys.argv[1:]) + "\\n")\n'
            'while True:\n    sys.stdout.buffer.write(b"\\xff\\x7f" * 320)\n    sys.stdout.flush()\n    time.sleep(0.04)\n')
os.chmod(os.path.join(tmp, "parec"), 0o755)

master, slave = pty.openpty()
tty.setraw(slave)
server = socket.socket()
server.bind(("127.0.0.1", 0))
server.listen()
env = {**os.environ, "DREHWERK_PORT": os.ttyname(slave), "PATH": tmp + ":" + os.environ["PATH"]}
proc = subprocess.Popen(["python3", PLUGIN, "-port", str(server.getsockname()[1]),
                         "-pluginUUID", "x", "-registerEvent", "registerPlugin", "-info", "{}"], env=env)
conn = server.accept()[0]
conn.recv(4096)
conn.sendall(b"HTTP/1.1 101 Switching Protocols\r\n\r\n")

received, buf, serial = [], b"", b""


def send(obj):
    data = json.dumps(obj).encode()
    conn.sendall(bytes([0x81, 126]) + len(data).to_bytes(2, "big") + data)


def pump(seconds):
    global buf, serial
    end = time.time() + seconds
    while time.time() < end:
        ready = select.select([master, conn], [], [], 0.05)[0]
        if master in ready:
            serial += os.read(master, 1000)
        if conn in ready:
            buf += conn.recv(4096)
        while len(buf) >= 6:
            n, off = buf[1] & 127, 2
            if n == 126:
                n, off = int.from_bytes(buf[2:4], "big"), 4
            if len(buf) < off + 4 + n:
                break
            mask = buf[off:off + 4]
            data = bytes(b ^ mask[i % 4] for i, b in enumerate(buf[off + 4:off + 4 + n]))
            buf = buf[off + 4 + n:]
            received.append(json.loads(data))


try:
    pump(1)
    os.write(master, b"HELLO DREHWERK 1 4 12\n")
    pump(1)
    os.write(master, b"R 2 -1\nB 0 1\nB 0 0\n")
    send({"event": "willAppear", "context": "ctx", "device": "jk-drehwerk-1", "action": "a",
          "payload": {"controller": "Encoder", "coordinates": {"row": 0, "column": 1}, "settings": {}}})
    pump(1)
    send({"event": "dialRotate", "context": "ctx", "payload": {"ticks": -2}})
    send({"event": "dialDown", "context": "ctx", "payload": {}})
    pump(1)

    # Action list: turning selects (and moves the ring), pressing runs the selected item
    ran = os.path.join(tmp, "ran")
    cmd = lambda word: {"kind": "command", "command": f"echo {word} >> {ran}"}
    appear = lambda ctx, action, col, settings: send({
        "event": "willAppear", "context": ctx, "device": "jk-drehwerk-1", "action": action,
        "payload": {"controller": "Encoder", "coordinates": {"row": 0, "column": col}, "settings": settings}})
    P = "io.github.jackofmosttraits.drehwerk."
    appear("list", P + "list", 3, {"items": [{"label": "A", "press": cmd("a")}, {"label": "B", "press": cmd("b")},
                                              {"label": "C", "press": cmd("c")}]})
    pump(0.5)
    send({"event": "dialRotate", "context": "list", "payload": {"ticks": 1}})
    send({"event": "dialRotate", "context": "list", "payload": {"ticks": -2}})  # wraps around: 1 - 2 = -1 -> C
    send({"event": "dialDown", "context": "list", "payload": {}})
    send({"event": "dialUp", "context": "list", "payload": {}})
    pump(1)

    # Switch dials: pressing moves to the next mode, turning acts on the current one
    appear("sw", P + "switch", 0, {"modes": [
        {"label": "one", "rotate": {"kind": "volume", "source": "sink", "step": 1}},
        {"label": "two", "rotate": {"kind": "volume", "source": "source", "step": 2}}]})
    pump(0.5)
    send({"event": "dialRotate", "context": "sw", "payload": {"ticks": 1}})
    send({"event": "dialDown", "context": "sw", "payload": {}})
    send({"event": "dialRotate", "context": "sw", "payload": {"ticks": 1}})
    pump(1)

    # Custom dial with a long press: a short press fires on release, a long one while still held
    appear("cu", P + "custom", 1, {"press": cmd("short"), "long": cmd("long"), "long_ms": 400})
    pump(0.5)
    send({"event": "dialDown", "context": "cu", "payload": {}})
    send({"event": "dialUp", "context": "cu", "payload": {}})
    pump(0.5)
    send({"event": "dialDown", "context": "cu", "payload": {}})
    pump(0.9)
    send({"event": "dialUp", "context": "cu", "payload": {}})
    pump(0.5)

    # the board reports 12 LEDs per ring, so a list may have 12 entries
    appear("big", P + "list", 2, {"items": [{"label": str(n)} for n in range(14)],
                                 "ring": {"brightness": 40, "selected": "#FF00FF", "low": "nonsense"}})
    send({"event": "dialRotate", "context": "big", "payload": {"ticks": -1}})
    pump(0.5)

    # live level: the ring follows the recording, a volume of 45 % is not shown meanwhile
    appear("vu", P + "volume", 3, {"ring": {"meter": True}})
    pump(1)
    send({"event": "willDisappear", "context": "big", "payload": {}})
    send({"event": "willDisappear", "context": "list", "payload": {}})
    pump(1)
finally:
    proc.kill()

events = [m["event"] for m in received]
for name in ("registerPlugin", "registerDevice", "encoderChange", "encoderDown", "encoderUp", "setTitle"):
    assert name in events, name
assert b"L 1 45 0" in serial
with open(calls) as f:
    log = f.read()
assert "set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 8%-" in log
assert "set-mute @DEFAULT_AUDIO_SINK@ toggle" in log
assert b"S 3 2 3" in serial, "list selection on the ring"
titles = {m["context"]: m["payload"]["title"] for m in received if m["event"] == "setTitle"}
assert titles["list"] == "C", titles
assert "set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 1%+" in log
assert "set-volume -l 1.0 @DEFAULT_AUDIO_SOURCE@ 2%+" in log
assert open(ran).read().split() == ["c", "short", "long"], open(ran).read()
assert b"S 2 11 12" in serial, "ring size reported by the board"
assert b"C 2 40 00ff00 ffbf00 ff0000 ff0000 ff00ff 000019" in serial, "ring style"
assert b"L 3 100 0 45" in serial, "live level on the ring"
assert "@DEFAULT_MONITOR@" in open(os.path.join(tmp, "parec_args")).read()
print("plugin ok")
