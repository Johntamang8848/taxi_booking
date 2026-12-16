"""Entry point and shared shell for the Tkinter graphical interface."""

from __future__ import annotations

import tkinter as tk
import traceback
from tkinter import messagebox, ttk

from .app import TaxiApplication
from .errors import TaxiError
from .gui_admin import AdminScreens
from .gui_customer import CustomerScreens
from .gui_driver import DriverScreens
from .gui_login import LoginScreens
from .gui_widgets import (
    AMBER,
    BACKGROUND,
    BORDER,
    MUTED,
    NAVY,
    NAVY_LIGHT,
    SUBTLE,
    SURFACE,
    TEXT,
    center_window,
    configure_styles,
    detect_font,
)
from .models import Booking


class TaxiGUI(LoginScreens, CustomerScreens, DriverScreens, AdminScreens):
    """The complete graphical application."""

    def __init__(self, app: TaxiApplication, root: tk.Tk) -> None:
        self.app = app
        self.root = root
        self.font_family = detect_font(root)
        self.style = configure_styles(root, self.font_family)
        self.current_user = None

        self.root.configure(bg=BACKGROUND)
        self.root.title("CityCab | Taxi Booking System")
        self.root.option_add("*tearOff", False)
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        width = min(1180, max(1024, screen_width - 80))
        height = min(800, max(720, screen_height - 100))
        x = max(0, (screen_width - width) // 2)
        y = max(0, (screen_height - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.minsize(1024, 720)
        self.root.report_callback_exception = self._report_callback_exception
        self.root.protocol("WM_DELETE_WINDOW", self._close)

        self.show_login()

    # ------------------------------------------------------------------
    # Shared shell helpers
    # ------------------------------------------------------------------
    def _reset_screen(self) -> None:
        self.root.unbind("<Return>")
        for child in list(self.root.winfo_children()):
            child.destroy()

    def _build_header(self, role: str, user_name: str) -> None:
        header = tk.Frame(self.root, bg=NAVY)
        header.pack(fill="x")
        inner = tk.Frame(header, bg=NAVY)
        inner.pack(fill="x", padx=26, pady=12)

        brand = tk.Label(
            inner,
            text="CityCab",
            bg=NAVY,
            fg="#FFFFFF",
            font=(self.font_family, 20, "bold"),
        )
        brand.pack(side="left")

        divider = tk.Frame(inner, bg="#2C4A66", width=1, height=24)
        divider.pack(side="left", padx=16)
        divider.pack_propagate(False)

        badge = tk.Label(
            inner,
            text=role.upper(),
            bg=NAVY_LIGHT,
            fg=AMBER,
            font=(self.font_family, 8, "bold"),
            padx=10,
            pady=4,
        )
        badge.pack(side="left")

        logout = ttk.Button(
            inner,
            text="Log out",
            style="Ghost.TButton",
            command=self._logout,
        )
        logout.pack(side="right", padx=(14, 0))

        initials = self._initials(user_name)
        avatar = tk.Label(
            inner,
            text=initials,
            bg=AMBER,
            fg=NAVY,
            font=(self.font_family, 9, "bold"),
            padx=9,
            pady=5,
        )
        avatar.pack(side="right")

        name_label = tk.Label(
            inner,
            text=user_name,
            bg=NAVY,
            fg="#FFFFFF",
            font=(self.font_family, 10, "bold"),
        )
        name_label.pack(side="right", padx=(0, 9))

    def _build_page(
        self,
        title: str,
        subtitle: str,
        role: str,
        user_name: str,
    ) -> tuple[tk.Frame, tk.Frame]:
        self._reset_screen()
        self._build_header(role, user_name)
        self.root.title(f"CityCab | {title}")

        body = tk.Frame(self.root, bg=BACKGROUND)
        body.pack(fill="both", expand=True, padx=28, pady=20)

        top = tk.Frame(body, bg=BACKGROUND)
        top.pack(fill="x")
        text_group = tk.Frame(top, bg=BACKGROUND)
        text_group.pack(side="left", anchor="w")

        title_label = tk.Label(
            text_group,
            text=title,
            bg=BACKGROUND,
            fg=TEXT,
            font=(self.font_family, 24, "bold"),
        )
        title_label.pack(anchor="w")
        subtitle_label = tk.Label(
            text_group,
            text=subtitle,
            bg=BACKGROUND,
            fg=MUTED,
            font=(self.font_family, 10),
            justify="left",
            anchor="w",
        )
        subtitle_label.pack(anchor="w", pady=(4, 0))

        actions = tk.Frame(top, bg=BACKGROUND)
        actions.pack(side="right", anchor="e")
        return body, actions

    def _card(self, parent: tk.Misc) -> tk.Frame:
        return tk.Frame(
            parent,
            bg=SURFACE,
            highlightbackground=BORDER,
            highlightthickness=1,
        )

    def _stat_card(
        self,
        parent: tk.Frame,
        column: int,
        title: str,
        value: str,
        accent: str,
    ) -> tk.Frame:
        card = tk.Frame(
            parent,
            bg=SURFACE,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        card.grid(
            row=0,
            column=column,
            sticky="nsew",
            padx=(0 if column == 0 else 10, 0),
        )
        bar = tk.Frame(card, bg=accent, width=4)
        bar.pack(side="left", fill="y")
        inner = tk.Frame(card, bg=SURFACE)
        inner.pack(side="left", fill="both", expand=True, padx=16, pady=13)

        tk.Label(
            inner,
            text=title,
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 9),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            inner,
            text=value,
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 22, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(2, 0))
        return card

    def _dialog_field(
        self,
        parent: tk.Misc,
        label: str,
        variable: tk.StringVar,
        *,
        hint: str = "",
        show: str | None = None,
    ) -> ttk.Entry:
        wrapper = tk.Frame(parent, bg=SURFACE)
        wrapper.pack(fill="x", pady=(0, 10))
        tk.Label(
            wrapper,
            text=label,
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 9, "bold"),
            anchor="w",
        ).pack(fill="x")
        entry = ttk.Entry(
            wrapper,
            textvariable=variable,
            font=(self.font_family, 10),
            show=show or "",
        )
        entry.pack(fill="x", pady=(4, 0))
        if hint:
            tk.Label(
                wrapper,
                text=hint,
                bg=SURFACE,
                fg=SUBTLE,
                font=(self.font_family, 8),
                anchor="w",
            ).pack(fill="x", pady=(3, 0))
        return entry

    def _initials(self, name: str) -> str:
        parts = [part for part in str(name).split() if part]
        if not parts:
            return "CC"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    def _customer_name(self, customer_id: str) -> str:
        customer = self.app.customers.get(customer_id)
        return customer.name if customer else customer_id

    def _driver_name(self, driver_id: str) -> str:
        if not driver_id:
            return "Unassigned"
        driver = self.app.drivers.get(driver_id)
        return driver.name if driver else driver_id

    def _selected_booking(self, table) -> Booking | None:
        booking_id = table.selected_id()
        if not booking_id:
            messagebox.showwarning(
                "Select a booking",
                "Select a booking in the table first.",
                parent=self.root,
            )
            return None
        try:
            return self.app.booking_service.get_booking(booking_id)
        except TaxiError as exc:
            messagebox.showerror(
                "Booking not found", str(exc), parent=self.root
            )
            return None

    def _center_dialog(self, dialog: tk.Toplevel, width: int, height: int) -> None:
        center_window(self.root, dialog, width, height)

    def _close_dialog(self, dialog: tk.Toplevel) -> None:
        try:
            dialog.grab_release()
        except tk.TclError:
            pass
        dialog.destroy()

    def _logout(self) -> None:
        self.current_user = None
        self.show_login()

    def _close(self) -> None:
        self.root.destroy()

    def _report_callback_exception(self, exc, value, tb) -> None:
        traceback.print_exception(exc, value, tb)
        try:
            messagebox.showerror(
                "Unexpected error",
                f"Something went wrong:\n{value}",
                parent=self.root,
            )
        except tk.TclError:
            pass


def launch_gui(app: TaxiApplication) -> None:
    root = tk.Tk()
    TaxiGUI(app, root)
    root.mainloop()
