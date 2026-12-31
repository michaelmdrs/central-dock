import json
import glob
import subprocess
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "central-dock"
NOTES_FILE = CONFIG_DIR / "notes.json"


class SystemBridge:
    def __init__(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        if not NOTES_FILE.exists():
            self._save_notes_file([])

    def get_battery_status(self):
        bats = glob.glob("/sys/class/power_supply/BAT*")
        if not bats:
            return {"present": False, "capacity": 100, "status": "AC"}
        bat_path = Path(bats[0])
        try:
            capacity = int((bat_path / "capacity").read_text().strip())
            status = (bat_path / "status").read_text().strip()
            return {"present": True, "capacity": capacity, "status": status}
        except Exception:
            return {"present": False, "capacity": 0, "status": "Unknown"}

    def get_network_status(self):
        try:
            res = subprocess.check_output(
                ["nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "dev"],
                text=True, stderr=subprocess.DEVNULL
            )
            active_type, conn_name = "offline", "Desconectado"
            for line in res.strip().splitlines():
                parts = line.split(":")
                if len(parts) >= 3 and parts[1] == "connected":
                    active_type, conn_name = parts[0], parts[2]
                    break

            wifi_res = subprocess.check_output(
                ["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL,SECURITY", "dev", "wifi"],
                text=True, stderr=subprocess.DEVNULL
            )
            networks, seen = [], set()
            for line in wifi_res.strip().splitlines():
                parts = line.split(":")
                if len(parts) >= 4 and parts[1] and parts[1] not in seen:
                    seen.add(parts[1])
                    networks.append({
                        "active": parts[0] == "yes",
                        "ssid": parts[1],
                        "signal": int(parts[2]) if parts[2].isdigit() else 0,
                        "security": parts[3]
                    })
            networks.sort(key=lambda x: (x["active"], x["signal"]), reverse=True)
            return {"type": active_type, "connection": conn_name, "wifi_list": networks[:7]}
        except Exception:
            return {"type": "offline", "connection": "Indisponível", "wifi_list": []}

    def connect_wifi(self, ssid):
        subprocess.Popen(["nmcli", "dev", "wifi", "connect", ssid], start_new_session=True)
        return {"status": "connecting", "ssid": ssid}

    def get_bluetooth_status(self):
        try:
            show = subprocess.check_output(["bluetoothctl", "show"], text=True, stderr=subprocess.DEVNULL)
            powered = "Powered: yes" in show
            devices_out = subprocess.check_output(["bluetoothctl", "devices"], text=True, stderr=subprocess.DEVNULL)
            devices = []
            for line in devices_out.strip().splitlines():
                parts = line.split(" ", 2)
                if len(parts) == 3:
                    mac, name = parts[1], parts[2]
                    info = subprocess.check_output(["bluetoothctl", "info", mac], text=True, stderr=subprocess.DEVNULL)
                    devices.append({"mac": mac, "name": name, "connected": "Connected: yes" in info})
            return {"powered": powered, "devices": devices}
        except Exception:
            return {"powered": False, "devices": []}

    def toggle_bluetooth(self, state: bool):
        subprocess.run(["bluetoothctl", "power", "on" if state else "off"], stdout=subprocess.DEVNULL)
        return self.get_bluetooth_status()

    def toggle_bt_device(self, mac: str, connect: bool):
        subprocess.Popen(["bluetoothctl", "connect" if connect else "disconnect", mac], start_new_session=True)
        return {"status": "ok"}

    def _save_notes_file(self, notes):
        NOTES_FILE.write_text(json.dumps(notes, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_notes(self):
        try:
            return json.loads(NOTES_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []

    def save_notes(self, notes_list):
        self._save_notes_file(notes_list)
        return {"saved": True}

    def get_volume(self):
        try:
            vol = subprocess.check_output(["pactl", "get-sink-volume", "@DEFAULT_SINK@"], text=True)
            mute = subprocess.check_output(["pactl", "get-sink-mute", "@DEFAULT_SINK@"], text=True)
            percent = 50
            for token in vol.split():
                if token.endswith("%"):
                    percent = int(token.replace("%", ""))
                    break
            return {"volume": percent, "muted": "yes" in mute.lower()}
        except Exception:
            return {"volume": 0, "muted": False}

    def set_volume(self, percent: int):
        percent = max(0, min(150, int(percent)))
        subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{percent}%"])
        return self.get_volume()

    def handle_action(self, payload: dict):
        action = payload.get("action")
        data = payload.get("data", {})

        if action == "get_all_status":
            return {
                "battery": self.get_battery_status(),
                "network": self.get_network_status(),
                "bluetooth": self.get_bluetooth_status(),
                "volume": self.get_volume(),
                "notes": self.get_notes()
            }
        elif action == "connect_wifi":
            return self.connect_wifi(data.get("ssid", ""))
        elif action == "toggle_bluetooth":
            return self.toggle_bluetooth(bool(data.get("state", False)))
        elif action == "toggle_bt_device":
            return self.toggle_bt_device(data.get("mac", ""), bool(data.get("connect", True)))
        elif action == "save_notes":
            return self.save_notes(data.get("notes", []))
        elif action == "set_volume":
            return self.set_volume(data.get("volume", 50))
        elif action == "launch_app":
            cmd = data.get("cmd", "")
            if cmd:
                subprocess.Popen(cmd.split(), start_new_session=True)
            return {"launched": cmd}
        return {"error": "unknown_action"}
