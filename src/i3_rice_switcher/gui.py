"""Production GTK3 desktop interface for i3 Rice Switcher."""

from __future__ import annotations

import re
import subprocess
import threading

from . import APP_ID, APP_TITLE, WM_CLASS, __version__
from .config import AppPaths, runtime_env
from .models import VALID_RICE_ID_RE, Rice
from .switcher import apply_rice, create_rice_bundle, load_rices, validate_rice

_APP_CSS = b"""
window, .app-root {
    background-color: #0d1117;
    color: #e6edf3;
}
.top-bar {
    background-color: #131922;
    border-bottom: 1px solid #243040;
    padding: 12px 18px;
}
.app-title {
    font-size: 16px;
    font-weight: 700;
    color: #f0f6fc;
}
.app-version {
    font-size: 11px;
    color: #7d8590;
    background-color: #1b2430;
    border-radius: 6px;
    padding: 2px 7px;
}
.sidebar {
    background-color: #10151d;
    border-right: 1px solid #243040;
}
.filter-bar {
    padding: 8px 10px 4px 10px;
}
button.filter-btn {
    background-image: none;
    background-color: #161d27;
    color: #9ba6b2;
    border: 1px solid #253040;
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
}
button.filter-btn:checked {
    background-color: #1f3347;
    border-color: #468faf;
    color: #d7ecff;
}
.rice-list {
    background-color: transparent;
}
.rice-row {
    padding: 10px 12px;
    margin: 4px 8px;
    border-radius: 8px;
    border: 1px solid transparent;
}
.rice-row:selected {
    background-color: #192534;
    border-color: #468faf;
}
.rice-name {
    font-size: 13px;
    font-weight: 700;
    color: #f0f6fc;
}
.rice-sub {
    font-size: 11px;
    color: #8b949e;
}
.badge-active {
    background-color: #194735;
    color: #7ee787;
    border-radius: 999px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
}
.badge-missing {
    background-color: #473214;
    color: #f2cc60;
    border-radius: 999px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
}
.badge-ready {
    background-color: #1a2d40;
    color: #79c0ff;
    border-radius: 999px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
}
.detail-pane {
    padding: 18px 24px;
}
.preview-frame {
    background-color: #161b22;
    border: 1px solid #2b3848;
    border-radius: 10px;
    padding: 6px;
}
.preview-empty {
    color: #7d8590;
    font-size: 13px;
    padding: 90px 24px;
}
.detail-title {
    font-size: 21px;
    font-weight: 700;
    color: #ffffff;
}
.detail-tagline {
    font-size: 13px;
    color: #c9d1d9;
}
.detail-style {
    font-size: 11px;
    color: #8b949e;
}
.section-label {
    font-size: 11px;
    font-weight: 700;
    color: #8b949e;
    margin-top: 4px;
}
.pkg-ok {
    background-color: #152a23;
    border: 1px solid #2ea043;
    color: #7ee787;
    border-radius: 6px;
    padding: 3px 9px;
    font-size: 11px;
}
.pkg-missing {
    background-color: #362511;
    border: 1px solid #d29922;
    color: #f2cc60;
    border-radius: 6px;
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 700;
}
.pkg-aur {
    background-color: #291e3b;
    border: 1px solid #8957e5;
    color: #d2a8ff;
    border-radius: 6px;
    padding: 3px 9px;
    font-size: 11px;
}
.status-box {
    background-color: #131922;
    border: 1px solid #243040;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 11px;
    color: #b1bac4;
}
.log-view, .log-view text {
    background-color: #090d12;
    color: #b8c4d0;
    font-family: monospace;
    font-size: 11px;
}
.log-frame {
    border: 1px solid #243040;
    border-radius: 8px;
}
button.action-secondary {
    background-image: none;
    background-color: #18212c;
    color: #d0d7de;
    border: 1px solid #2d3a4b;
    border-radius: 7px;
    padding: 6px 12px;
    font-size: 12px;
}
button.action-secondary:hover {
    background-color: #212d3b;
    border-color: #468faf;
}
button.apply-btn {
    background-image: none;
    background-color: #2c7da0;
    color: #ffffff;
    font-weight: 700;
    border-radius: 8px;
    padding: 8px 20px;
    border: 1px solid #468faf;
}
button.apply-btn:hover {
    background-color: #3b8fb3;
}
button.apply-btn:disabled {
    background-color: #202a36;
    border-color: #293646;
    color: #6e7681;
}
entry.search-box {
    background-color: #0d1117;
    color: #e6edf3;
    border: 1px solid #2b3848;
    border-radius: 7px;
    padding: 5px 10px;
    min-width: 240px;
}
button.swatch-btn {
    background-image: none;
    border-radius: 6px;
    border: 1px solid rgba(255, 255, 255, 0.18);
    min-width: 34px;
    min-height: 24px;
    padding: 0;
}
button.swatch-btn:hover {
    border-color: #ffffff;
}
"""


def _make_swatch_button(hex_color: str, on_click) -> object:
    from gi.repository import Gdk, Gtk  # type: ignore

    btn = Gtk.Button()
    btn.get_style_context().add_class("swatch-btn")
    btn.set_tooltip_text(f"{hex_color} (click to copy)")
    rgba = Gdk.RGBA()
    if rgba.parse(hex_color):
        provider = Gtk.CssProvider()
        safe_hex = hex_color.strip()
        provider.load_from_data(f"button.swatch-btn {{ background-color: {safe_hex}; }}".encode("utf-8"))
        btn.get_style_context().add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
    btn.connect("clicked", lambda *_: on_click(hex_color))
    return btn


def launch_gui(paths: AppPaths | None = None) -> int:
    """Launch the GTK3 visual switcher application."""
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango  # type: ignore

    resolved = paths or AppPaths.from_env()
    GLib.set_prgname(WM_CLASS)
    GLib.set_application_name(APP_TITLE)
    Gdk.set_program_class(WM_CLASS)

    class SwitcherWindow(Gtk.ApplicationWindow):
        def __init__(self, app: Gtk.Application) -> None:
            super().__init__(application=app, title=APP_TITLE)
            self.set_default_size(1100, 700)
            self.set_position(Gtk.WindowPosition.CENTER)

            self.rices: list[Rice] = []
            self.selected_rice: Rice | None = None
            self.filter_mode = "all"
            self.is_busy = False

            root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            root.get_style_context().add_class("app-root")
            self.add(root)

            root.pack_start(self._build_header(), False, False, 0)

            body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            root.pack_start(body, True, True, 0)
            body.pack_start(self._build_sidebar(), False, False, 0)
            body.pack_start(self._build_detail_pane(), True, True, 0)

            self.connect("key-press-event", self._on_key_press)
            self.reload_rices()

        def _build_header(self) -> Gtk.Box:
            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            header.get_style_context().add_class("top-bar")

            title_lbl = Gtk.Label(label=APP_TITLE)
            title_lbl.get_style_context().add_class("app-title")
            header.pack_start(title_lbl, False, False, 0)

            ver_lbl = Gtk.Label(label=f"v{__version__}")
            ver_lbl.get_style_context().add_class("app-version")
            header.pack_start(ver_lbl, False, False, 0)

            spacer = Gtk.Box()
            header.pack_start(spacer, True, True, 0)

            self.search_entry = Gtk.SearchEntry()
            self.search_entry.set_placeholder_text("Search themes or packages (Ctrl+F)...")
            self.search_entry.get_style_context().add_class("search-box")
            self.search_entry.connect("search-changed", lambda *_: self._populate_list())
            header.pack_start(self.search_entry, False, False, 0)

            snapshot_btn = Gtk.Button(label="+ Snapshot Current")
            snapshot_btn.get_style_context().add_class("action-secondary")
            snapshot_btn.set_tooltip_text("Save your current live desktop configs as a new rice theme")
            snapshot_btn.connect("clicked", self._on_snapshot_clicked)
            header.pack_start(snapshot_btn, False, False, 0)

            refresh_btn = Gtk.Button(label="Refresh")
            refresh_btn.get_style_context().add_class("action-secondary")
            refresh_btn.connect("clicked", lambda *_: self.reload_rices())
            header.pack_start(refresh_btn, False, False, 0)
            return header

        def _build_sidebar(self) -> Gtk.Box:
            sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            sidebar.set_size_request(320, -1)
            sidebar.get_style_context().add_class("sidebar")

            filter_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            filter_bar.get_style_context().add_class("filter-bar")
            self._filter_buttons: dict[str, Gtk.ToggleButton] = {}
            for key, label in (("all", "All"), ("ready", "Ready"), ("missing", "Missing Pkgs")):
                btn = Gtk.ToggleButton(label=label)
                btn.get_style_context().add_class("filter-btn")
                btn.set_active(key == "all")
                btn.connect("toggled", self._on_filter_toggled, key)
                self._filter_buttons[key] = btn
                filter_bar.pack_start(btn, True, True, 0)
            sidebar.pack_start(filter_bar, False, False, 0)

            scrolled = Gtk.ScrolledWindow()
            scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            self.listbox = Gtk.ListBox()
            self.listbox.get_style_context().add_class("rice-list")
            self.listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
            self.listbox.connect("row-selected", self._on_row_selected)
            scrolled.add(self.listbox)
            sidebar.pack_start(scrolled, True, True, 0)
            return sidebar

        def _build_detail_pane(self) -> Gtk.Box:
            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            detail_scroll = Gtk.ScrolledWindow()
            detail_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

            detail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            detail.get_style_context().add_class("detail-pane")
            detail_scroll.add(detail)
            outer.pack_start(detail_scroll, True, True, 0)

            self.preview_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            self.preview_frame.get_style_context().add_class("preview-frame")
            self.preview_image = Gtk.Image()
            self.preview_image.set_halign(Gtk.Align.CENTER)
            self.preview_placeholder = Gtk.Label(label="No preview image bundled for this theme.")
            self.preview_placeholder.get_style_context().add_class("preview-empty")
            self.preview_frame.pack_start(self.preview_image, True, True, 0)
            self.preview_frame.pack_start(self.preview_placeholder, True, True, 0)
            detail.pack_start(self.preview_frame, False, False, 0)

            title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            self.detail_title = Gtk.Label()
            self.detail_title.get_style_context().add_class("detail-title")
            self.detail_title.set_xalign(0)
            title_row.pack_start(self.detail_title, False, False, 0)

            self.detail_badge = Gtk.Label()
            self.detail_badge.set_valign(Gtk.Align.CENTER)
            title_row.pack_start(self.detail_badge, False, False, 0)

            spacer = Gtk.Box()
            title_row.pack_start(spacer, True, True, 0)

            self.validate_btn = Gtk.Button(label="Validate")
            self.validate_btn.get_style_context().add_class("action-secondary")
            self.validate_btn.connect("clicked", self._on_validate_clicked)
            title_row.pack_start(self.validate_btn, False, False, 0)

            self.folder_btn = Gtk.Button(label="Open Folder")
            self.folder_btn.get_style_context().add_class("action-secondary")
            self.folder_btn.connect("clicked", self._on_open_folder_clicked)
            title_row.pack_start(self.folder_btn, False, False, 0)
            detail.pack_start(title_row, False, False, 0)

            self.detail_tagline = Gtk.Label()
            self.detail_tagline.get_style_context().add_class("detail-tagline")
            self.detail_tagline.set_xalign(0)
            self.detail_tagline.set_line_wrap(True)
            detail.pack_start(self.detail_tagline, False, False, 0)

            self.detail_style = Gtk.Label()
            self.detail_style.get_style_context().add_class("detail-style")
            self.detail_style.set_xalign(0)
            self.detail_style.set_line_wrap(True)
            detail.pack_start(self.detail_style, False, False, 0)

            pal_hdr = Gtk.Label(label="COLOR PALETTE (CLICK TO COPY HEX)")
            pal_hdr.get_style_context().add_class("section-label")
            pal_hdr.set_xalign(0)
            detail.pack_start(pal_hdr, False, False, 0)

            self.palette_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            detail.pack_start(self.palette_box, False, False, 0)

            pkg_hdr = Gtk.Label(label="REQUIRED PACKAGES")
            pkg_hdr.get_style_context().add_class("section-label")
            pkg_hdr.set_xalign(0)
            detail.pack_start(pkg_hdr, False, False, 0)

            self.pkg_flow = Gtk.FlowBox()
            self.pkg_flow.set_selection_mode(Gtk.SelectionMode.NONE)
            self.pkg_flow.set_max_children_per_line(8)
            self.pkg_flow.set_row_spacing(6)
            self.pkg_flow.set_column_spacing(6)
            detail.pack_start(self.pkg_flow, False, False, 0)

            self.log_revealer = Gtk.Revealer()
            self.log_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_UP)
            log_scroll = Gtk.ScrolledWindow()
            log_scroll.set_min_content_height(110)
            log_scroll.get_style_context().add_class("log-frame")
            self.log_buffer = Gtk.TextBuffer()
            log_view = Gtk.TextView(buffer=self.log_buffer)
            log_view.set_editable(False)
            log_view.set_cursor_visible(False)
            log_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
            log_view.get_style_context().add_class("log-view")
            self.log_view = log_view
            log_scroll.add(log_view)
            self.log_revealer.add(log_scroll)
            detail.pack_start(self.log_revealer, False, False, 0)

            footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            self.status_label = Gtk.Label(label="Select a rice to preview and apply.")
            self.status_label.get_style_context().add_class("status-box")
            self.status_label.set_xalign(0)
            self.status_label.set_ellipsize(Pango.EllipsizeMode.START)
            footer.pack_start(self.status_label, True, True, 0)

            self.logs_toggle = Gtk.ToggleButton(label="Logs")
            self.logs_toggle.get_style_context().add_class("action-secondary")
            self.logs_toggle.connect(
                "toggled",
                lambda btn: self.log_revealer.set_reveal_child(btn.get_active()),
            )
            footer.pack_start(self.logs_toggle, False, False, 0)

            self.spinner = Gtk.Spinner()
            footer.pack_start(self.spinner, False, False, 0)

            self.apply_btn = Gtk.Button(label="Apply Rice")
            self.apply_btn.get_style_context().add_class("apply-btn")
            self.apply_btn.connect("clicked", self._on_apply_clicked)
            footer.pack_start(self.apply_btn, False, False, 0)

            detail.pack_end(footer, False, False, 0)
            return outer

        def _on_key_press(self, _widget: Gtk.Widget, event: Gdk.EventKey) -> bool:
            ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
            if ctrl and event.keyval == Gdk.KEY_f:
                self.search_entry.grab_focus()
                return True
            if ctrl and event.keyval == Gdk.KEY_Return:
                self._on_apply_clicked(self.apply_btn)
                return True
            if event.keyval == Gdk.KEY_Escape:
                self.close()
                return True
            return False

        def _on_filter_toggled(self, btn: Gtk.ToggleButton, mode: str) -> None:
            if not btn.get_active():
                if self.filter_mode == mode:
                    btn.set_active(True)
                return
            self.filter_mode = mode
            for other_key, other_btn in self._filter_buttons.items():
                if other_key != mode and other_btn.get_active():
                    other_btn.set_active(False)
            self._populate_list()

        def reload_rices(self, select_id: str | None = None) -> None:
            self.rices = load_rices(resolved)
            self._populate_list(select_id=select_id)

        def _matches_filter(self, rice: Rice, query: str) -> bool:
            if self.filter_mode == "ready" and rice.all_missing:
                return False
            if self.filter_mode == "missing" and not rice.all_missing:
                return False
            if not query:
                return True
            haystack = " ".join([rice.rice_id, rice.name, rice.tagline, rice.style, *rice.all_packages]).lower()
            return query in haystack

        def _populate_list(self, select_id: str | None = None) -> None:
            for child in self.listbox.get_children():
                self.listbox.remove(child)

            query = self.search_entry.get_text().strip().lower()
            target_id = select_id or (self.selected_rice.rice_id if self.selected_rice else None)
            first_row = None
            target_row = None

            for rice in self.rices:
                if not self._matches_filter(rice, query):
                    continue
                row = Gtk.ListBoxRow()
                row.rice_obj = rice  # type: ignore[attr-defined]
                row.get_style_context().add_class("rice-row")

                vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                name_lbl = Gtk.Label(label=rice.name)
                name_lbl.get_style_context().add_class("rice-name")
                name_lbl.set_xalign(0)
                top.pack_start(name_lbl, True, True, 0)

                badge = Gtk.Label()
                if rice.is_active:
                    badge.set_text("ACTIVE")
                    badge.get_style_context().add_class("badge-active")
                elif rice.all_missing:
                    badge.set_text(f"+{len(rice.all_missing)} pkg")
                    badge.get_style_context().add_class("badge-missing")
                else:
                    badge.set_text("READY")
                    badge.get_style_context().add_class("badge-ready")
                top.pack_start(badge, False, False, 0)
                vbox.pack_start(top, False, False, 0)

                sub = Gtk.Label(label=rice.tagline or rice.style)
                sub.get_style_context().add_class("rice-sub")
                sub.set_xalign(0)
                sub.set_ellipsize(Pango.EllipsizeMode.END)
                vbox.pack_start(sub, False, False, 0)

                row.add(vbox)
                self.listbox.add(row)
                if first_row is None:
                    first_row = row
                if target_id and rice.rice_id == target_id:
                    target_row = row

            self.listbox.show_all()
            chosen = target_row or first_row
            if chosen is not None:
                self.listbox.select_row(chosen)

        def _on_row_selected(self, _listbox: Gtk.ListBox, row: Gtk.ListBoxRow | None) -> None:
            if row is None:
                return
            rice: Rice = row.rice_obj  # type: ignore[attr-defined]
            self.selected_rice = rice
            self._render_details(rice)

        def _copy_hex(self, hex_color: str) -> None:
            cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            cb.set_text(hex_color, -1)
            self.status_label.set_text(f"Copied color {hex_color} to clipboard.")

        def _render_details(self, rice: Rice) -> None:
            loaded_preview = False
            if rice.preview_path and rice.preview_path.is_file():
                try:
                    pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                        str(rice.preview_path), 660, 340, True
                    )
                    self.preview_image.set_from_pixbuf(pix)
                    loaded_preview = True
                except Exception:
                    pass
            self.preview_image.set_visible(loaded_preview)
            self.preview_placeholder.set_visible(not loaded_preview)

            self.detail_title.set_text(rice.name)
            ctx = self.detail_badge.get_style_context()
            for cls in ("badge-active", "badge-missing", "badge-ready"):
                ctx.remove_class(cls)
            if rice.is_active:
                self.detail_badge.set_text("ACTIVE")
                ctx.add_class("badge-active")
            elif rice.all_missing:
                self.detail_badge.set_text(f"INSTALLS {len(rice.all_missing)} PKG")
                ctx.add_class("badge-missing")
            else:
                self.detail_badge.set_text("READY")
                ctx.add_class("badge-ready")

            self.detail_tagline.set_text(rice.tagline)
            self.detail_style.set_text(rice.style)

            for child in self.palette_box.get_children():
                self.palette_box.remove(child)
            for hex_color in rice.colors:
                self.palette_box.pack_start(_make_swatch_button(hex_color, self._copy_hex), False, False, 0)
            self.palette_box.show_all()

            for child in self.pkg_flow.get_children():
                self.pkg_flow.remove(child)
            missing_set = set(rice.all_missing)
            aur_set = set(rice.aur_pkgs)
            for pkg in rice.all_packages:
                lbl = Gtk.Label()
                suffix = " [AUR]" if pkg in aur_set else ""
                if pkg in missing_set:
                    lbl.set_text(f"⬇ {pkg}{suffix} (will install)")
                    lbl.get_style_context().add_class("pkg-missing")
                else:
                    lbl.set_text(f"✓ {pkg}{suffix}")
                    lbl.get_style_context().add_class("pkg-aur" if pkg in aur_set else "pkg-ok")
                self.pkg_flow.add(lbl)
            self.pkg_flow.show_all()

            if not self.is_busy:
                if rice.all_missing:
                    self.apply_btn.set_label(f"Install {len(rice.all_missing)} Pkg & Apply")
                    self.status_label.set_text(
                        f"Missing packages ({', '.join(rice.all_missing)}) will be installed before applying."
                    )
                elif rice.is_active:
                    self.apply_btn.set_label("Re-apply Rice")
                    self.status_label.set_text(f"Active rice: {rice.name}")
                else:
                    self.apply_btn.set_label("Apply Rice")
                    self.status_label.set_text("All required packages are installed.")

        def _append_log(self, line: str) -> None:
            end = self.log_buffer.get_end_iter()
            self.log_buffer.insert(end, line + "\n")
            mark = self.log_buffer.create_mark(None, self.log_buffer.get_end_iter(), False)
            self.log_view.scroll_mark_onscreen(mark)
            self.status_label.set_text(line)

        def _on_open_folder_clicked(self, _btn: Gtk.Button) -> None:
            if self.selected_rice is None:
                return
            subprocess.Popen(["xdg-open", str(self.selected_rice.path)], env=runtime_env())

        def _on_validate_clicked(self, _btn: Gtk.Button) -> None:
            if self.selected_rice is None:
                return
            result = validate_rice(self.selected_rice, paths=resolved)
            self.log_buffer.set_text("")
            self.logs_toggle.set_active(True)
            self._append_log(
                f"Validation for {self.selected_rice.rice_id}: checks={', '.join(result.checks_run) or 'manifest'}"
            )
            for warn in result.warnings:
                self._append_log(f"[WARN] {warn}")
            for err in result.errors:
                self._append_log(f"[ERR] {err}")
            if result.ok:
                self._append_log("Validation passed with zero errors.")
            else:
                self.status_label.set_text(f"Validation found {len(result.errors)} error(s).")

        def _on_snapshot_clicked(self, _btn: Gtk.Button) -> None:
            dlg = Gtk.Dialog(
                title="Snapshot Current Setup as Rice",
                transient_for=self,
                flags=Gtk.DialogFlags.MODAL,
            )
            dlg.add_buttons(
                Gtk.STOCK_CANCEL,
                Gtk.ResponseType.CANCEL,
                "Create Rice",
                Gtk.ResponseType.OK,
            )
            dlg.set_default_response(Gtk.ResponseType.OK)
            box = dlg.get_content_area()
            box.set_spacing(8)
            box.set_border_width(14)

            name_entry = Gtk.Entry()
            name_entry.set_placeholder_text("Display Name (e.g. Midnight Emerald)")
            id_entry = Gtk.Entry()
            id_entry.set_placeholder_text("Rice ID (e.g. midnight-emerald)")
            tag_entry = Gtk.Entry()
            tag_entry.set_placeholder_text("Short tagline...")

            def auto_slug(_e: Gtk.Entry) -> None:
                slug = re.sub(r"[^a-z0-9]+", "-", name_entry.get_text().lower()).strip("-")
                if slug:
                    id_entry.set_text(slug)

            name_entry.connect("changed", auto_slug)

            for lbl_txt, widget in (
                ("Theme Name:", name_entry),
                ("Theme ID:", id_entry),
                ("Tagline:", tag_entry),
            ):
                row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                lbl = Gtk.Label(label=lbl_txt)
                lbl.set_xalign(0)
                row.pack_start(lbl, False, False, 0)
                row.pack_start(widget, False, False, 0)
                box.pack_start(row, False, False, 0)

            dlg.show_all()
            resp = dlg.run()
            rice_name = name_entry.get_text().strip()
            rice_id = id_entry.get_text().strip()
            tagline = tag_entry.get_text().strip() or "Snapshot from active desktop setup"
            dlg.destroy()

            if resp != Gtk.ResponseType.OK:
                return
            if not VALID_RICE_ID_RE.match(rice_id):
                self._show_error("Invalid Rice ID", "Use lowercase letters, numbers, '-' or '_'.")
                return
            try:
                created = create_rice_bundle(
                    rice_id=rice_id,
                    name=rice_name or None,
                    tagline=tagline,
                    from_current=True,
                    paths=resolved,
                )
            except Exception as exc:
                self._show_error("Snapshot Failed", str(exc))
                return

            self.reload_rices(select_id=rice_id)
            self.status_label.set_text(f"Created new rice snapshot at {created}")

        def _confirm_install(self, rice: Rice) -> bool:
            dlg = Gtk.MessageDialog(
                transient_for=self,
                flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.OK_CANCEL,
                text=f"Install missing packages for '{rice.name}'?",
            )
            parts: list[str] = []
            if rice.missing_pacman:
                parts.append(f"pacman: {', '.join(rice.missing_pacman)}")
            if rice.missing_aur:
                parts.append(f"AUR: {', '.join(rice.missing_aur)}")
            dlg.format_secondary_text(
                "The following packages will be installed before switching configs:\n\n"
                + "\n".join(parts)
            )
            resp = dlg.run()
            dlg.destroy()
            return resp == Gtk.ResponseType.OK

        def _show_error(self, title: str, detail: str) -> None:
            dlg = Gtk.MessageDialog(
                transient_for=self,
                flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.OK,
                text=title,
            )
            dlg.format_secondary_text(detail)
            dlg.run()
            dlg.destroy()

        def _on_apply_clicked(self, _btn: Gtk.Button) -> None:
            if self.is_busy or self.selected_rice is None:
                return
            rice = self.selected_rice
            if rice.all_missing and not self._confirm_install(rice):
                self.status_label.set_text("Package installation cancelled.")
                return

            self.is_busy = True
            self.apply_btn.set_sensitive(False)
            self.log_buffer.set_text("")
            if rice.all_missing:
                self.logs_toggle.set_active(True)
            self.spinner.start()

            def log_cb(msg: str) -> None:
                GLib.idle_add(self._append_log, msg)

            def worker() -> None:
                ok, err = apply_rice(rice, paths=resolved, log_cb=log_cb)

                def finish() -> bool:
                    self.is_busy = False
                    self.spinner.stop()
                    self.apply_btn.set_sensitive(True)
                    if ok:
                        self.reload_rices(select_id=rice.rice_id)
                        self.status_label.set_text(f"Applied '{rice.name}' successfully.")
                    else:
                        self._append_log(f"ERROR: {err}")
                        self._show_error(f"Could not apply '{rice.name}'", err)
                    return False

                GLib.idle_add(finish)

            threading.Thread(target=worker, daemon=True).start()

    class SwitcherApplication(Gtk.Application):
        def __init__(self) -> None:
            super().__init__(
                application_id=APP_ID,
                flags=Gio.ApplicationFlags.NON_UNIQUE,
            )

        def do_startup(self) -> None:
            Gtk.Application.do_startup(self)
            provider = Gtk.CssProvider()
            provider.load_from_data(_APP_CSS)
            screen = Gdk.Screen.get_default()
            if screen is not None:
                Gtk.StyleContext.add_provider_for_screen(
                    screen,
                    provider,
                    Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
                )

        def do_activate(self) -> None:
            win = self.props.active_window
            if not win:
                win = SwitcherWindow(self)
            win.show_all()
            win.preview_placeholder.set_visible(not win.preview_image.get_visible())
            win.present()

    app = SwitcherApplication()
    return int(app.run(None))
