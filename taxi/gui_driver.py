"""Driver dashboard and trip completion."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from .errors import TaxiError
from .formatting import format_booking_slot, format_date, format_time
from .gui_widgets import (
    AMBER,
    BACKGROUND,
    MUTED,
    SUCCESS,
    SUBTLE,
    SURFACE,
    TEXT,
    DataTable,
)
from .models import Booking, BookingStatus, Driver


class DriverScreens:
    """Mixin containing the driver-facing screens."""

    def show_driver_dashboard(self, driver: Driver) -> None:
        self.current_user = driver
        upcoming = self.app.booking_service.list_upcoming_for_driver(
            driver.driver_id
        )
        completed = [
            booking
            for booking in self.app.booking_service.list_all_for_driver(
                driver.driver_id
            )
            if booking.status is BookingStatus.COMPLETED
        ]

        body, actions = self._build_page(
            "My assigned trips",
            f"{driver.name}  |  {driver.driver_id}  |  {driver.phone}",
            "Driver",
            driver.name,
        )
        ttk.Button(
            actions,
            text="Refresh",
            style="Secondary.TButton",
            command=lambda: self.show_driver_dashboard(driver),
        ).pack(side="right")
        tk.Label(
            actions,
            text="Driving with CityCab",
            bg=BACKGROUND,
            fg=SUBTLE,
            font=(self.font_family, 9),
        ).pack(side="right", padx=(0, 12))

        stats = tk.Frame(body, bg=BACKGROUND)
        stats.pack(fill="x", pady=(16, 0))
        stats.grid_columnconfigure(0, weight=1)
        stats.grid_columnconfigure(1, weight=1)
        self._stat_card(
            stats, 0, "Upcoming trips", str(len(upcoming)), AMBER
        )
        self._stat_card(
            stats, 1, "Completed trips", str(len(completed)), SUCCESS
        )

        notebook = ttk.Notebook(body)
        notebook.pack(fill="both", expand=True, pady=(16, 0))

        upcoming_tab = tk.Frame(notebook, bg=BACKGROUND)
        notebook.add(upcoming_tab, text="Upcoming")
        completed_tab = tk.Frame(notebook, bg=BACKGROUND)
        notebook.add(completed_tab, text="Completed")

        footer = tk.Frame(upcoming_tab, bg=BACKGROUND)
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(
            footer,
            text="Mark selected trip as completed",
            style="Accent.TButton",
            command=lambda: self._complete_driver_trip(driver),
        ).pack(side="left")
        tk.Label(
            footer,
            text="Only complete a trip after the customer has been dropped off.",
            bg=BACKGROUND,
            fg=SUBTLE,
            font=(self.font_family, 8),
        ).pack(side="left", padx=(12, 0))

        upcoming_table = self._build_trip_table(
            upcoming_tab,
            upcoming,
            "Upcoming trips",
            "Journeys assigned to you by an administrator.",
            empty=(
                "No upcoming trips. An administrator will assign work "
                "to your account."
            ),
            height=7,
        )
        self.driver_upcoming_table = upcoming_table

        self._build_trip_table(
            completed_tab,
            completed,
            "Completed trips",
            "Your finished journeys.",
            empty="Completed trips will appear here.",
            height=9,
        )

    def _build_trip_table(
        self,
        parent: tk.Frame,
        bookings: list[Booking],
        title: str,
        subtitle: str,
        *,
        empty: str,
        height: int,
    ) -> DataTable:
        card = self._card(parent)
        card.pack(fill="both", expand=True, pady=(2, 0))
        heading = tk.Frame(card, bg=SURFACE)
        heading.pack(fill="x", padx=16, pady=(13, 7))
        text = tk.Frame(heading, bg=SURFACE)
        text.pack(side="left")
        tk.Label(
            text,
            text=title,
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 12, "bold"),
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            text,
            text=subtitle,
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 8),
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            heading,
            text=f"{len(bookings)} trip(s)",
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 9),
        ).pack(side="right")

        table = DataTable(
            card,
            [
                ("ref", "Ref", 75, "w"),
                ("customer", "Customer", 130, "w"),
                ("date", "Date", 95, "w"),
                ("time", "Time", 55, "w"),
                ("pickup", "Pickup", 175, "w"),
                ("dropoff", "Drop-off", 175, "w"),
                ("status", "Status", 85, "w"),
            ],
            height=height,
        )
        rows, tags = self._driver_booking_rows(bookings)
        table.set_rows(rows, tags=tags, placeholder=empty)
        table.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        return table

    def _driver_booking_rows(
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
                    booking.status.value,
                )
            )
            tags.append(booking.status.value)
        return rows, tags

    def _complete_driver_trip(self, driver: Driver) -> None:
        table = getattr(self, "driver_upcoming_table", None)
        if table is None:
            return
        booking = self._selected_booking(table)
        if booking is None:
            return
        if booking.driver_id != driver.driver_id:
            messagebox.showerror(
                "Not your trip",
                "This trip is not assigned to your account.",
                parent=self.root,
            )
            return
        if booking.status is not BookingStatus.ASSIGNED:
            messagebox.showwarning(
                "Cannot complete",
                "Only currently assigned trips can be completed.",
                parent=self.root,
            )
            return
        confirmed = messagebox.askyesno(
            "Complete trip",
            f"Mark booking {booking.booking_id} as completed?\n\n"
            f"{booking.pickup} to {booking.dropoff}\n"
            f"{format_booking_slot(booking)}",
            parent=self.root,
        )
        if not confirmed:
            return
        try:
            completed = self.app.booking_service.complete_booking(
                booking.booking_id, driver.driver_id
            )
        except TaxiError as exc:
            messagebox.showerror(
                "Could not complete trip", str(exc), parent=self.root
            )
            return
        messagebox.showinfo(
            "Trip completed",
            f"Booking {completed.booking_id} is now marked as completed.",
            parent=self.root,
        )
        self.show_driver_dashboard(driver)
