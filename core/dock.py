import os
import sys
import json
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gtk, Gdk, GLib, WebKit2
from system_bridge import SystemBridge


class CentralDock(Gtk.Window):
    def __init__(self, profile_name="personal-xfce"):
        super().__init__(title="Central Dock")
        self.bridge = SystemBridge()
        self.profile_name = profile_name
        self.desktop_env = os.environ.get("XDG_CURRENT_DESKTOP", "XFCE").upper()
        self.clipboard_history = []

        self.is_hidden = False
        self.popover_open = False
        self.hide_timer_id = None

        self._setup_window_properties()
        self._setup_webview()
        self._setup_clipboard_monitor()
        self._position_dock()

        GLib.timeout_add_seconds(5, self._push_system_state)
        self.show_all()

    def _setup_window_properties(self):
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(True)

        if "XFCE" in self.desktop_env or "CINNAMON" in self.desktop_env:
            self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        else:
            self.set_type_hint(Gdk.WindowTypeHint.UTILITY)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)
        self.set_app_paintable(True)

    def _setup_webview(self):
        self.webview = WebKit2.WebView()
        self.webview.set_background_color(Gdk.RGBA(0, 0, 0, 0))

        manager = self.webview.get_user_content_manager()
        manager.register_script_message_handler("bridge")
        manager.connect("script-message-received::bridge", self._on_js_message)
        self.webview.connect("load-changed", self._on_load_changed)

        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        html_path = f"file://{os.path.join(base_dir, 'web', 'index.html')}"
        self.webview.load_uri(html_path)
        self.add(self.webview)

        self.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK
        )
        self.connect("enter-notify-event", self._on_mouse_enter)
        self.connect("leave-notify-event", self._on_mouse_leave)

    def _resolve_app_icons(self, profile_data):
        icon_theme = Gtk.IconTheme.get_default()
        for app in profile_data.get("apps", []):
            icon_name = app.get("icon_name")
            if not icon_name:
                continue
            info = icon_theme.lookup_icon(icon_name, 48, Gtk.IconLookupFlags.FORCE_SVG)
            if info:
                app["icon_path"] = f"file://{info.get_filename()}"
        return profile_data

    def _position_dock(self):
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor()
        self.monitor_geo = monitor.get_geometry()
        self.dock_width = 1100
        self._set_dock_height(72)

    def _set_dock_height(self, height):
        self.current_height = height
        self.set_default_size(self.dock_width, height)
        self.resize(self.dock_width, height)
        x = self.monitor_geo.x + (self.monitor_geo.width - self.dock_width) // 2
        if self.is_hidden:
            y = self.monitor_geo.y + self.monitor_geo.height - 4
        else:
            y = self.monitor_geo.y + self.monitor_geo.height - height - 6
        self.move(x, y)

    def _on_mouse_enter(self, widget, event):
        if self.hide_timer_id:
            GLib.source_remove(self.hide_timer_id)
            self.hide_timer_id = None
        if self.is_hidden:
            self.is_hidden = False
            self._set_dock_height(self.current_height)

    def _on_mouse_leave(self, widget, event):
        if event.detail == Gdk.NotifyType.INFERIOR:
            return
        if self.popover_open:
            return
        if not self.is_hidden and not self.hide_timer_id:
            self.hide_timer_id = GLib.timeout_add(600, self._hide_dock)

    def _hide_dock(self):
        self.hide_timer_id = None
        if self.popover_open:
            return False
        self.is_hidden = True
        self._set_dock_height(self.current_height)
        return False

    def _setup_clipboard_monitor(self):
        self.clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        self.clipboard.connect("owner-change", self._on_clipboard_change)

    def _on_clipboard_change(self, clipboard, event):
        text = clipboard.wait_for_text()
        if text and (not self.clipboard_history or self.clipboard_history[0] != text):
            self.clipboard_history.insert(0, text)
            self.clipboard_history = self.clipboard_history[:15]
            self._push_system_state()

    def _on_load_changed(self, webview, load_event):
        if load_event == WebKit2.LoadEvent.FINISHED:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            profile_path = os.path.join(
                base_dir, "profiles", f"{self.profile_name}.json"
            )
            with open(profile_path, "r", encoding="utf-8") as f:
                profile_data = json.load(f)

            profile_data = self._resolve_app_icons(profile_data)
            self._send_to_js(
                "initDock", {"profile": profile_data, "de": self.desktop_env}
            )
            self._push_system_state()
            self._send_to_js(
                "initDock", {"profile": profile_data, "de": self.desktop_env}
            )
            self._push_system_state()

    def _on_js_message(self, manager, message):
        raw = message.get_js_value().to_string()
        try:
            payload = json.loads(raw)
            action = payload.get("action")

            if action == "resize_dock":
                expanded = payload.get("data", {}).get("expanded", False)
                self.popover_open = expanded
                if expanded and self.hide_timer_id:
                    GLib.source_remove(self.hide_timer_id)
                    self.hide_timer_id = None
                self._set_dock_height(410 if expanded else 72)
                return

            callback_id = payload.get("callbackId")
            result = self.bridge.handle_action(payload)
            if callback_id:
                self._send_to_js(
                    "resolveBridgeCall", {"id": callback_id, "result": result}
                )
            if action in ("toggle_bluetooth", "toggle_bt_device", "set_volume"):
                GLib.timeout_add(800, self._push_system_state)
        except Exception as e:
            print(f"[Bridge Error] {e}")

    def _push_system_state(self):
        state = self.bridge.handle_action({"action": "get_all_status"})
        state["clipboard"] = self.clipboard_history
        self._send_to_js("updateSystemState", state)
        return True

    def _send_to_js(self, fn_name, data):
        encoded = json.dumps(data, ensure_ascii=False)
        self.webview.evaluate_javascript(
            f"if (window.{fn_name}) window.{fn_name}({encoded});",
            -1,
            None,
            None,
            None,
            None,
            None,
        )


if __name__ == "__main__":
    profile = sys.argv[1] if len(sys.argv) > 1 else "personal-xfce"
    app = CentralDock(profile_name=profile)
    app.connect("destroy", Gtk.main_quit)
    Gtk.main()
