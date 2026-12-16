"""Administrator dashboard, driver assignment and schedules."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from .errors import TaxiError
from .formatting import format_booking_slot, format_date, format_time
from .gui_widgets import (
    AMBER,
    BACKGROUND,
    DANGER,
    INFO,
    MUTED,
    SUCCESS,
    SUBTLE,
    SURFACE,
    TEXT,
    DataTable,
)
from .models import Admin, Booking, BookingStatus, Driver


class AdminScreens:
    """Mixin containing the administrator-facing screens."""

    def show_admin_dashboard(self, admin: Admin) -> None:
        self.current_user = admin
        bookings = self.app.admin_service.list_all_bookings()
        drivers = self.app.admin_service.list_drivers()
        now = self.app.booking_service.now()
        assignable = [
            booking
            for booking in bookings
            if booking.status.is_active and booking.scheduled_at > now
        ]
        pending = [
            booking
            for booking in assignable
            if booking.status is BookingStatus.PENDING
        ]
        active_drivers = [driver for driver in drivers if driver.active]

        body, actions = self._build_page(
            "Operations dashboard",
            (
                f"{admin.name}  |  {admin.admin_id}  |  "
                "Assign drivers and keep schedules conflict-free."
            ),
            "Administrator",
            admin.name,
        )
        ttk.Button(
            actions,
            text="Refresh data",
            style="Secondary.TButton",
            command=lambda: self.show_admin_dashboard(admin),
        ).pack(side="right")

        stats = tk.Frame(body, bg=BACKGROUND)
        stats.pack(fill="x", pady=(16, 0))
        for column in range(3):
            stats.grid_columnconfigure(column, weight=1)
        self._stat_card(
            stats, 0, "Total bookings", str(len(bookings)), AMBER
        )
        self._stat_card(
            stats, 1, "Awaiting a driver", str(len(pending)), INFO
        )
        self._stat_card(
            stats, 2, "Active drivers", str(len(active_drivers)), SUCCESS
        )

        notebook = ttk.Notebook(body)
        notebook.pack(fill="both", expand=True, pady=(16, 0))
        self._build_admin_bookings_tab(notebook, admin)
        self._build_admin_drivers_tab(notebook, admin)

    # ------------------------------------------------------------------
    # Bookings tab
    # ------------------------------------------------------------------
    def _build_admin_bookings_tab(
        self, notebook: ttk.Notebook, admin: Admin
    ) -> None:
        tab = tk.Frame(notebook, bg=BACKGROUND)
        notebook.add(tab, text="Bookings")

        controls = tk.Frame(tab, bg=BACKGROUND)
        controls.pack(fill="x", pady=(12, 8))

        filter_group = tk.Frame(controls, bg=BACKGROUND)
        filter_group.pack(side="left")
        tk.Label(
            filter_group,
            text="Filter by status",
            bg=BACKGROUND,
            fg=MUTED,
            font=(self.font_family, 9),
        ).pack(side="left", padx=(0, 8))
        self.admin_filter_var = tk.StringVar(value="All")
        status_filter = ttk.Combobox(
            filter_group,
            textvariable=self.admin_filter_var,
            values=["All"] + [status.value for status in BookingStatus],
            state="readonly",
            width=13,
            font=(self.font_family, 9),
        )
        status_filter.pack(side="left")
        status_filter.bind(
            "<<ComboboxSelected>>",
            lambda _event: self._refresh_admin_bookings(),
        )

        ttk.Button(
            controls,
            text="Assign / reassign selected",
            style="Accent.TButton",
            command=lambda: self._assign_selected_booking(admin),
        ).pack(side="right")
        ttk.Button(
            controls,
            text="Unassign selected",
            style="Secondary.TButton",
            command=lambda: self._unassign_selected_booking(admin),
        ).pack(side="right", padx=(0, 8))

        tk.Label(
            tab,
            text=(
                "Each trip is reserved for "
                f"{self.app.booking_service.trip_duration_minutes} minutes. "
                "Assignment is blocked automatically when a driver would overlap."
            ),
            bg=BACKGROUND,
            fg=SUBTLE,
            font=(self.font_family, 8),
        ).pack(side="bottom", anchor="w", pady=(7, 0))

        card = self._card(tab)
        card.pack(fill="both", expand=True)
        heading = tk.Frame(card, bg=SURFACE)
        heading.pack(fill="x", padx=16, pady=(13, 7))
        tk.Label(
            heading,
            text="All bookings",
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 12, "bold"),
        ).pack(side="left")
        self.admin_bookings_count = tk.Label(
            heading,
            text="",
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 9),
        )
        self.admin_bookings_count.pack(side="right")

        table = DataTable(
            card,
            [
                ("ref", "Ref", 72, "w"),
                ("customer", "Customer", 120, "w"),
                ("date", "Date", 92, "w"),
                ("time", "Time", 52, "w"),
                ("pickup", "Pickup", 145, "w"),
                ("dropoff", "Drop-off", 145, "w"),
                ("driver", "Driver", 115, "w"),
                ("status", "Status", 82, "w"),
            ],
            height=8,
        )
        table.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.admin_bookings_table = table

        self._refresh_admin_bookings()

    def _admin_booking_rows(
        self, bookings: list[Booking]
    ) -> tuple[list[tuple[object, ...]], list[str]]:
        rows: list[tuple[object, ...]] = []
        tags: list[str] = []
        for booking in bookings:
            rows.append(
                (
                    booking.booking_id,
                    self._customer_name(booking.customer_id),
                    format_date(booking.date),
                    format_time(booking.time),
                    booking.pickup,
                    booking.dropoff,
                    self._driver_name(booking.driver_id),
                    booking.status.value,
                )
            )
            tags.append(booking.status.value)
        return rows, tags

    def _refresh_admin_bookings(self) -> None:
        table = getattr(self, "admin_bookings_table", None)
        if table is None:
            return
        all_bookings = self.app.admin_service.list_all_bookings()
        selected_status = self.admin_filter_var.get()
        if selected_status != "All":
            bookings = [
                booking
                for booking in all_bookings
                if booking.status.value == selected_status
            ]
        else:
            bookings = all_bookings
        rows, tags = self._admin_booking_rows(bookings)
        table.set_rows(
            rows,
            tags=tags,
            placeholder="No bookings match this filter.",
        )
        if self.admin_bookings_count is not None:
            self.admin_bookings_count.configure(
                text=f"{len(bookings)} of {len(all_bookings)} bookings"
            )

    def _assign_selected_booking(self, admin: Admin) -> None:
        booking = self._selected_booking(self.admin_bookings_table)
        if booking is None:
            return
        now = self.app.booking_service.now()
        if not booking.status.is_active or booking.scheduled_at <= now:
            messagebox.showwarning(
                "Cannot assign",
                "Only pending or assigned upcoming bookings can be assigned.",
                parent=self.root,
            )
            return
        try:
            available = self.app.admin_service.list_available_drivers(
                booking.booking_id
            )
        except TaxiError as exc:
            messagebox.showerror(
                "Cannot assign driver", str(exc), parent=self.root
            )
            return

        if booking.status is BookingStatus.ASSIGNED:
            available = [
                driver
                for driver in available
                if driver.driver_id != booking.driver_id
            ]
        if not available:
            messagebox.showinfo(
                "No driver available",
                (
                    "No other active driver is free for this time slot. "
                    "Unassign the current driver or choose another trip."
                    if booking.driver_id
                    else "No active driver is free for this time slot. "
                    "The customer would need to choose another time."
                ),
                parent=self.root,
            )
            return
        self._open_assign_dialog(admin, booking, available)

    def _open_assign_dialog(
        self, admin: Admin, booking: Booking, available: list[Driver]
    ) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("Assign a driver")
        dialog.configure(bg=BACKGROUND)
        dialog.transient(self.root)
        dialog.resizable(False, False)

        card = self._card(dialog)
        card.pack(fill="both", expand=True, padx=16, pady=16)
        inner = tk.Frame(card, bg=SURFACE)
        inner.pack(fill="both", expand=True, padx=24, pady=20)

        tk.Label(
            inner,
            text="Assign a driver",
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 19, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            inner,
            text=(
                f"{booking.booking_id}  |  "
                f"{self._customer_name(booking.customer_id)}  |  "
                f"{format_booking_slot(booking)}"
            ),
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 9),
            anchor="w",
        ).pack(fill="x", pady=(4, 2))
        tk.Label(
            inner,
            text=f"{booking.pickup}  to  {booking.dropoff}",
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 9),
            anchor="w",
            justify="left",
            wraplength=540,
        ).pack(fill="x", pady=(0, 8))

        if booking.driver_id:
            tk.Label(
                inner,
                text=(
                    f"Currently assigned to "
                    f"{self._driver_name(booking.driver_id)}. "
                    "Choose a different driver to reassign this trip."
                ),
                bg="#FFF8E6",
                fg="#8A5A00",
                font=(self.font_family, 8),
                anchor="w",
                justify="left",
                wraplength=540,
                padx=10,
                pady=7,
            ).pack(fill="x", pady=(0, 11))
        else:
            tk.Label(
                inner,
                text=(
                    "Only active drivers with no overlapping trip are listed."
                ),
                bg="#F7F9FB",
                fg=MUTED,
                font=(self.font_family, 8),
                anchor="w",
                padx=10,
                pady=7,
            ).pack(fill="x", pady=(0, 11))

        tk.Label(
            inner,
            text="Available drivers",
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 10, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 5))

        driver_table = DataTable(
            inner,
            [
                ("id", "ID", 75, "w"),
                ("name", "Driver", 190, "w"),
                ("phone", "Phone", 130, "w"),
                ("trips", "Upcoming", 90, "center"),
            ],
            height=6,
        )
        driver_rows = []
        for driver in available:
            upcoming_count = len(
                self.app.booking_service.list_upcoming_for_driver(
                    driver.driver_id
                )
            )
            driver_rows.append(
                (
                    driver.driver_id,
                    driver.name,
                    driver.phone,
                    upcoming_count,
                )
            )
        driver_table.set_rows(driver_rows)
        driver_table.pack(fill="both", expand=True)
        driver_table.select_first()

        error_var = tk.StringVar()
        tk.Label(
            inner,
            textvariable=error_var,
            bg=SURFACE,
            fg=DANGER,
            font=(self.font_family, 9),
            anchor="w",
            justify="left",
            wraplength=540,
            height=2,
        ).pack(fill="x", pady=(8, 2))

        buttons = tk.Frame(inner, bg=SURFACE)
        buttons.pack(fill="x", pady=(2, 0))
        ttk.Button(
            buttons,
            text="Cancel",
            style="Secondary.TButton",
            command=lambda: self._close_dialog(dialog),
        ).pack(side="right", padx=(8, 0))

        def assign() -> None:
            error_var.set("")
            driver_id = driver_table.selected_id()
            if not driver_id:
                error_var.set("Select a driver from the list.")
                return
            try:
                updated = self.app.admin_service.assign_driver(
                    booking.booking_id, driver_id
                )
            except TaxiError as exc:
                error_var.set(str(exc))
                return
            self._close_dialog(dialog)
            messagebox.showinfo(
                "Driver assigned",
                f"Booking {updated.booking_id} is assigned to "
                f"{self._driver_name(updated.driver_id)}.",
                parent=self.root,
            )
            self.show_admin_dashboard(admin)

        ttk.Button(
            buttons,
            text="Assign selected driver",
            style="Accent.TButton",
            command=assign,
        ).pack(side="right")

        dialog.protocol(
            "WM_DELETE_WINDOW", lambda: self._close_dialog(dialog)
        )
        dialog.bind("<Escape>", lambda _event: self._close_dialog(dialog))
        self._center_dialog(dialog, 640, 570)
        dialog.grab_set()

    def _unassign_selected_booking(self, admin: Admin) -> None:
        booking = self._selected_booking(self.admin_bookings_table)
        if booking is None:
            return
        if booking.status is not BookingStatus.ASSIGNED:
            messagebox.showwarning(
                "Cannot unassign",
                "Only assigned bookings can be unassigned.",
                parent=self.root,
            )
            return
        if booking.scheduled_at <= self.app.booking_service.now():
            messagebox.showwarning(
                "Cannot unassign",
                "Past bookings cannot be unassigned.",
                parent=self.root,
            )
            return
        confirmed = messagebox.askyesno(
            "Unassign driver",
            f"Remove {self._driver_name(booking.driver_id)} from booking "
            f"{booking.booking_id}?",
            parent=self.root,
        )
        if not confirmed:
            return
        try:
            updated = self.app.admin_service.unassign_driver(
                booking.booking_id
            )
        except TaxiError as exc:
            messagebox.showerror(
                "Could not unassign", str(exc), parent=self.root
            )
            return
        messagebox.showinfo(
            "Driver unassigned",
            f"Booking {updated.booking_id} is now pending and ready to be "
            "assigned again.",
            parent=self.root,
        )
        self.show_admin_dashboard(admin)

    # ------------------------------------------------------------------
    # Drivers and schedules tab
    # ------------------------------------------------------------------
    def _build_admin_drivers_tab(
        self, notebook: ttk.Notebook, admin: Admin
    ) -> None:
        tab = tk.Frame(notebook, bg=BACKGROUND)
        notebook.add(tab, text="Drivers & schedules")

        drivers = self.app.admin_service.list_drivers()
        note = tk.Label(
            tab,
            text=(
                "Select a driver to inspect all of their trips. "
                "Inactive drivers cannot receive new assignments."
            ),
            bg=BACKGROUND,
            fg=MUTED,
            font=(self.font_family, 9),
        )
        note.pack(anchor="w", pady=(12, 8))

        columns = tk.Frame(tab, bg=BACKGROUND)
        columns.pack(fill="both", expand=True)
        columns.grid_rowconfigure(0, weight=1)
        columns.grid_columnconfigure(0, weight=2)
        columns.grid_columnconfigure(1, weight=3)

        left_card = self._card(columns)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left_heading = tk.Frame(left_card, bg=SURFACE)
        left_heading.pack(fill="x", padx=14, pady=(12, 7))
        tk.Label(
            left_heading,
            text="Drivers",
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 12, "bold"),
        ).pack(side="left")
        tk.Label(
            left_heading,
            text=f"{len(drivers)} total",
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 9),
        ).pack(side="right")

        driver_table = DataTable(
            left_card,
            [
                ("id", "ID", 55, "w"),
                ("name", "Driver", 118, "w"),
                ("phone", "Phone", 105, "w"),
                ("status", "Status", 68, "w"),
                ("trips", "Trips", 48, "center"),
            ],
            height=10,
        )
        rows = []
        tags = []
        for driver in drivers:
            upcoming_count = len(
                self.app.booking_service.list_upcoming_for_driver(
                    driver.driver_id
                )
            )
            rows.append(
                (
                    driver.driver_id,
                    driver.name,
                    driver.phone,
                    "Active" if driver.active else "Inactive",
                    upcoming_count,
                )
            )
            tags.append("Active" if driver.active else "Inactive")
        driver_table.set_rows(
            rows,
            tags=tags,
            placeholder="No driver accounts are configured.",
        )
        driver_table.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.admin_driver_table = driver_table
        driver_table.tree.bind(
            "<<TreeviewSelect>>",
            lambda _event: self._on_admin_driver_selected(),
        )

        right_card = self._card(columns)
        right_card.grid(row=0, column=1, sticky="nsew")
        right_heading = tk.Frame(right_card, bg=SURFACE)
        right_heading.pack(fill="x", padx=14, pady=(12, 7))
        heading_text = tk.Frame(right_heading, bg=SURFACE)
        heading_text.pack(side="left")
        self.admin_schedule_heading = tk.Label(
            heading_text,
            text="Driver schedule",
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 12, "bold"),
            anchor="w",
        )
        self.admin_schedule_heading.pack(anchor="w")
        self.admin_schedule_note = tk.Label(
            heading_text,
            text="Select a driver on the left.",
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 8),
            anchor="w",
        )
        self.admin_schedule_note.pack(anchor="w")
        self.admin_schedule_count = tk.Label(
            right_heading,
            text="",
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 9),
        )
        self.admin_schedule_count.pack(side="right")

        schedule_table = DataTable(
            right_card,
            [
                ("ref", "Ref", 62, "w"),
                ("customer", "Customer", 100, "w"),
                ("date", "Date", 84, "w"),
                ("time", "Time", 48, "w"),
                ("pickup", "Pickup", 110, "w"),
                ("dropoff", "Drop-off", 110, "w"),
                ("status", "Status", 72, "w"),
            ],
            height=10,
        )
        schedule_table.pack(
            fill="both", expand=True, padx=10, pady=(0, 10)
        )
        self.admin_schedule_table = schedule_table

        if drivers:
            driver_table.select_first()
            self._populate_admin_driver_schedule(drivers[0])
        else:
            schedule_table.set_rows(
                [], placeholder="No driver schedule to display."
            )

    def _on_admin_driver_selected(self) -> None:
        driver_id = self.admin_driver_table.selected_id()
        if not driver_id:
            return
        driver = self.app.drivers.get(driver_id)
        if driver is None:
            return
        self._populate_admin_driver_schedule(driver)

    def _populate_admin_driver_schedule(self, driver: Driver) -> None:
        try:
            bookings = self.app.admin_service.driver_schedule(driver.driver_id)
        except TaxiError as exc:
            messagebox.showerror(
                "Could not load schedule", str(exc), parent=self.root
            )
            return
        self.admin_schedule_heading.configure(
            text=f"{driver.name}  ({driver.driver_id})"
        )
        self.admin_schedule_note.configure(
            text=(
                f"{driver.phone}  |  "
                f"{'active' if driver.active else 'inactive'} account"
            )
        )
        self.admin_schedule_count.configure(text=f"{len(bookings)} trip(s)")
        rows, tags = self._admin_booking_rows(bookings)
        schedule_rows = [
            (
                row[0],
                row[1],
                row[2],
                row[3],
                row[4],
                row[5],
                row[7],
            )
            for row in rows
        ]
        self.admin_schedule_table.set_rows(
            schedule_rows,
            tags=tags,
            placeholder="This driver has no trips yet.",
        )
