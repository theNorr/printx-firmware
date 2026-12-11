# printx-firmware

Put an **Evebot Print X** on your home Wi-Fi. The stock firmware only runs its own access
point (`EVEBOT_xxxx`). This patch makes it run as access point **and** Wi-Fi client at the
same time, so the printer answers on your LAN and can be used from any device, by the
[printer app](https://github.com/theNorr/printx-printer-app),
[Home Assistant](https://github.com/theNorr/printx-ha) and the
[phone app](https://github.com/theNorr/printx-app).

Part of [**printx-liberated**](https://github.com/theNorr/printx-liberated) - start there
for the overview, the protocol and the print format.

> Not affiliated with or endorsed by Evebot / Shenzhen Eve-Innovations. Use at your own
> risk. Flashing firmware can brick a device. Read [docs/firmware.md](docs/firmware.md)
> first.

No Evebot files are included here. `fetch_firmware.py` downloads the original firmware from
Evebot's own update server, and `patch_apsta.py` patches your copy locally.

| | |
|---|---|
| `fetch_firmware.py` | Download Evebot's original firmware `0C03_4.bin` and verify its SHA-256 |
| `patch_apsta.py` | Patch it for AP+STA with your Wi-Fi name and password |
| `flash_ota.py` | Flash any image over the air with the printer's own update command - no cables |
| `tools/img2elf.py` | Turn the image into an ELF for Ghidra (`Xtensa:LE:32:default`) |
| `legacy/patch_apk.py` | Patch Evebot's old PrinterX app (Wi-Fi instead of broken Bluetooth, or LAN mode) |
| [`docs/firmware.md`](docs/firmware.md) | Hardware, boot, OTA, what the patch changes, recovery |

## Requirements

* Evebot Print X, hardware `0C`, software `03` (check with
  [`printx.py info`](https://github.com/theNorr/printx-liberated))
* Python 3.9+, no extra packages
* A **2.4 GHz** Wi-Fi network
* A computer that is on your home network (e.g. Ethernet) **and** on the printer's AP
  (Wi-Fi, password `12345678`) at the same time

## Flash

```
python fetch_firmware.py                                   # -> 0C03_4.bin, SHA-256 checked
python flash_ota.py 0C03_4.bin --ssid "MyWiFi" --pwd "MyPassword"         # test run, see step 1
python patch_apsta.py 0C03_4.bin printx_apsta.bin "MyWiFi" "MyPassword"
python flash_ota.py printx_apsta.bin --ssid "MyWiFi" --pwd "MyPassword"
```

1. **Test the path first** with the unmodified `0C03_4.bin`. The printer flashes the
   firmware it already has, which is harmless and proves that it can reach your computer.
2. `flash_ota.py` serves the file itself, tells the printer to join your network and
   download it, and shows the download. The printer reboots about a minute later.
3. Find the printer in your router (hostname `espressif`), give it a fixed address (DHCP
   reservation) and use that address in the printer app or `printx.py --host`.

If the download doesn't start: check that the network is 2.4 GHz, that the password is
right and that your firewall allows incoming connections on port 8000. A failed update
changes nothing - the printer just reboots with its current firmware.

`printx_apsta.bin` contains your Wi-Fi password in clear text. Don't share it. To change
network, patch and flash again; to undo, flash `0C03_4.bin` the same way.

## Old PrinterX app (legacy)

Evebot's PrinterX app is no longer on Google Play and its Bluetooth mode doesn't connect on
Android 12+. `legacy/patch_apk.py` patches **your own copy** of PrinterX 1.2.0 (build 8):

* default: connect over Wi-Fi to the printer's AP (`192.168.4.1`) instead of Bluetooth
* `--lan HOST`: connect to the printer on your home network. `HOST` must be exactly 11
  characters, e.g. `192.168.1.9`, or a local DNS name like `printx.home`

```
python legacy/patch_apk.py PrinterX_1.2.0_8.apk PrinterX_unsigned.apk --lan 192.168.1.9
```

Then zipalign and sign it as described at the top of the script. The patched app is not
distributed, because it is Evebot's. It will be replaced by the open
[printx-app](https://github.com/theNorr/printx-app).

## License

MIT, see [LICENSE](LICENSE). Covers the code in this repository only.
