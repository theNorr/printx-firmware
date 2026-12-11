"""
flash_ota.py - flash a firmware image to an Evebot Print X over the air, using the
printer's own update command (5C). No cables, no esptool.

usage:
  python flash_ota.py printx_apsta.bin --ssid "MyWiFi" --pwd "MyPassword"

The computer must reach the printer (default: its own AP, 192.168.4.1) AND be reachable
from your 2.4 GHz home network (e.g. Ethernet on the LAN + Wi-Fi on the printer's AP).
The script serves the file itself over HTTP, tells the printer to join "MyWiFi" and
download it, and shows the download. The printer reboots about a minute later, whether
the download worked or not - a failed download changes nothing.

Tip: do a first run with the unmodified 0C03_4.bin. The printer then flashes the firmware
it already has, which proves the whole path works.
"""
import argparse, functools, hashlib, http.server, os, socket, sys, threading, time

HDR = bytes.fromhex("6aa6ab")
ESP_MAGIC = 0xE9


def lan_ip():
    """Our address on the default-route network (no packet is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def check_image(path):
    data = open(path, "rb").read()
    if len(data) < 64 or data[0] != ESP_MAGIC:
        sys.exit(f"{path} is not an ESP32 app image")
    if len(data) > 0x200000:
        sys.exit(f"{path} is {len(data)} bytes - too big for the OTA partition")
    return data


class Handler(http.server.SimpleHTTPRequestHandler):
    done = threading.Event()
    sent = 0

    def log_message(self, fmt, *args):
        print(f"  HTTP {self.client_address[0]}: {fmt % args}", flush=True)

    def copyfile(self, src, dst):
        while True:
            buf = src.read(16384)
            if not buf:
                break
            dst.write(buf)
            Handler.sent += len(buf)
        Handler.done.set()


def main():
    ap = argparse.ArgumentParser(description="Flash Print X firmware over the air (command 5C)")
    ap.add_argument("image", help="firmware file, e.g. 0C03_4.bin or printx_apsta.bin")
    ap.add_argument("--ssid", required=True, help="2.4 GHz network the printer joins for the download")
    ap.add_argument("--pwd", required=True, help="password of that network")
    ap.add_argument("--printer", default="192.168.4.1", help="printer address (default %(default)s)")
    ap.add_argument("--serve-ip", default=None,
                    help="this computer's address on the home network (default: auto)")
    ap.add_argument("--serve-port", type=int, default=8000)
    ap.add_argument("--yes", action="store_true", help="skip the confirmation")
    args = ap.parse_args()

    data = check_image(args.image)
    sha = hashlib.sha256(data).hexdigest()
    name = os.path.basename(args.image)
    ip = args.serve_ip or lan_ip()
    if not ip:
        sys.exit("could not find this computer's LAN address, pass --serve-ip")
    url = f"http://{ip}:{args.serve_port}/{name}"
    ss, pw, u = args.ssid.encode(), args.pwd.encode(), url.encode() + b"\0"
    pkt = HDR + bytes([0x5C, len(ss), len(pw)]) + ss + pw + bytes([len(u)]) + u
    if len(pkt) > 127:   # the printer's receive buffer is 127 bytes
        sys.exit(f"command too long ({len(pkt)} > 127 bytes): shorten SSID/password or file name")

    print(f"image   : {name}, {len(data)} bytes, sha256 {sha[:16]}...")
    print(f"printer : {args.printer}:8266")
    print(f"network : '{args.ssid}' (must be 2.4 GHz)")
    print(f"serving : {url}")
    if ip.startswith("192.168.4."):
        print("WARNING: that is an address on the printer's own AP. The AP goes down during the\n"
              "         update, so the printer can't reach it. Use --serve-ip with your LAN address.")
    if not args.yes and input("Type YES to flash: ").strip() != "YES":
        sys.exit("aborted")

    folder = os.path.dirname(os.path.abspath(args.image))
    httpd = http.server.ThreadingHTTPServer(
        ("0.0.0.0", args.serve_port), functools.partial(Handler, directory=folder))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    s = socket.create_connection((args.printer, 8266), timeout=10)
    s.sendall(HDR + b"\x51")                      # hello
    time.sleep(0.5)
    s.sendall(pkt)
    print("sent. The printer leaves its own Wi-Fi now and joins your network...")
    try:
        s.settimeout(5)
        s.recv(256)
    except OSError:
        pass
    s.close()

    t0 = time.time()
    while not Handler.done.wait(1):
        if time.time() - t0 > 120:
            print("no complete download within 2 minutes. Check the SSID/password, that the\n"
                  "network is 2.4 GHz and that your firewall allows port "
                  f"{args.serve_port}. The printer reboots with its old firmware.")
            httpd.shutdown()
            sys.exit(1)
    print(f"downloaded {Handler.sent} of {len(data)} bytes.")
    print("The printer verifies and reboots in about a minute. Find it in your router\n"
          "(hostname 'espressif') or reconnect to its own AP.")
    time.sleep(3)
    httpd.shutdown()


if __name__ == "__main__":
    main()
