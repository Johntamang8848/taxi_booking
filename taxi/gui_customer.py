"""Customer dashboard, booking form and booking actions."""

from __future__ import annotations

import tkinter as tk
from datetime import timedelta
from tkinter import messagebox, ttk

from .errors import TaxiError
from .formatting import format_booking_slot, format_date, format_time
from .gui_widgets import (
    AMBER,
    BACKGROUND,
    BORDER,
    DANGER,
    MUTED,
    SUCCESS,
    SUBTLE,
    SURFACE,
    TEXT,
    DataTable,
)
from .models import Booking, BookingStatus, Customer


class CustomerScreens:
    """Mixin containing the customer-facing screens."""

    def show_customer_dashboard(self, customer: Customer) -> None:
        self.current_user = customer
        bookings = self.app.booking_service.list_customer_bookings(
            customer.customer_id
        )
        now = self.app.booking_service.now()
        upcoming = [
            booking
            for booking in bookings
            if booking.status.is_active and booking.scheduled_at > now
        ]
        completed = [
            booking
            for booking in bookings
            if booking.status is BookingStatus.COMPLETED
        ]
        cancelled = [
            booking
            for booking in bookings
            if booking.status is BookingStatus.CANCELLED
        ]

        body, actions = self._build_page(
            "My bookings",
            f"{customer.name}  |  {customer.email}  |  {customer.customer_id}",
            "Customer",
            customer.name,
        )
        ttk.Button(
            actions,
            text="Book a taxi",
            style="Accent.TButton",
            command=lambda: self._open_booking_dialog(customer),
        ).pack(side="right")
        ttk.Button(
            actions,
            text="Refresh",
            style="Secondary.TButton",
            command=lambda: self.show_customer_dashboard(customer),
        ).pack(side="right", padx=(0, 8))

        stats = tk.Frame(body, bg=BACKGROUND)
        stats.pack(fill="x", pady=(16, 0))
        for column in range(3):
            stats.grid_columnconfigure(column, weight=1)
        self._stat_card(
            stats, 0, "Upcoming trips", str(len(upcoming)), AMBER
        )
        self._stat_card(
            stats, 1, "Completed trips", str(len(completed)), SUCCESS
        )
        self._stat_card(
            stats, 2, "Cancelled trips", str(len(cancelled)), SUBTLE
        )

        card = self._card(body)
        card.pack(fill="both", expand=True, pady=(16, 0))
        heading = tk.Frame(card, bg=SURFACE)
        heading.pack(fill="x", padx=16, pady=(14, 8))
        tk.Label(
            heading,
            text="Your trips",
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 12, "bold"),
        ).pack(side="left")
        tk.Label(
            heading,
            text=f"{len(bookings)} total",
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 9),
        ).pack(side="right")

        table = DataTable(
            card,
            [
                ("ref", "Ref", 75, "w"),
                ("date", "Date", 95, "w"),
                ("time", "Time", 60, "w"),
                ("pickup", "Pickup", 170, "w"),
                ("dropoff", "Drop-off", 170, "w"),
                ("driver", "Driver", 125, "w"),
                ("status", "Status", 85, "w"),
            ],
            height=8,
        )
        rows, tags = self._customer_booking_rows(bookings)
        table.set_rows(
            rows,
            tags=tags,
            placeholder="No bookings yet - use 'Book a taxi' to get started.",
        )
        self.customer_booking_table = table

        footer = tk.Frame(card, bg=SURFACE)
        footer.pack(side="bottom", fill="x", padx=12, pady=(6, 12))
        ttk.Button(
            footer,
            text="Edit selected",
            style="Secondary.TButton",
            command=lambda: self._edit_customer_booking(customer),
        ).pack(side="left")
        ttk.Button(
            footer,
            text="Cancel selected",
            style="Danger.TButton",
            command=lambda: self._cancel_customer_booking(customer),
        ).pack(side="left", padx=(8, 0))
        tk.Label(
            footer,
            text="Tip: double-click a row to edit it.",
            bg=SURFACE,
            fg=SUBTLE,
            font=(self.font_family, 8),
        ).pack(side="right")
        table.pack(fill="both", expand=True, padx=12, pady=(0, 2))
        table.tree.bind(
            "<Double-1>", lambda _event: self._edit_customer_booking(customer)
        )

    def _customer_booking_rows(
        self, bookings: list[Booking]
    ) -> tuple[list[tuple[object, ...]], list[str]]:
        rows: list[tuple[object, ...]] = []
        tags: list[str] = []
        for booking in bookings:
            rows.append(
                (
                    booking.booking_id,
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

    def _edit_customer_booking(self, customer: Customer) -> None:
        booking = self._selected_booking(self.customer_booking_table)
        if booking is None:
            return
        if booking.customer_id != customer.customer_id:
            messagebox.showerror(
                "Not available",
                "This booking belongs to another customer.",
                parent=self.root,
            )
            return
        now = self.app.booking_service.now()
        if not booking.status.is_active or booking.scheduled_at <= now:
            messagebox.showwarning(
                "Cannot edit",
                "Only active, upcoming bookings can be edited.",
                parent=self.root,
            )
            return
        self._open_booking_dialog(customer, booking)

    def _cancel_customer_booking(self, customer: Customer) -> None:
        booking = self._selected_booking(self.customer_booking_table)
        if booking is None:
            return
        if booking.customer_id != customer.customer_id:
            messagebox.showerror(
                "Not available",
                "This booking belongs to another customer.",
                parent=self.root,
            )
            return
        if not booking.status.is_active:
            messagebox.showwarning(
                "Cannot cancel",
                "Only active bookings can be cancelled.",
                parent=self.root,
            )
            return
        if booking.scheduled_at <= self.app.booking_service.now():
            messagebox.showwarning(
                "Cannot cancel",
                "Past bookings cannot be cancelled.",
                parent=self.root,
            )
            return
        confirmed = messagebox.askyesno(
            "Cancel booking",
            f"Cancel booking {booking.booking_id} for "
            f"{format_booking_slot(booking)}?",
            parent=self.root,
        )
        if not confirmed:
            return
        try:
            cancelled = self.app.booking_service.cancel_booking(
                booking.booking_id, customer.customer_id
            )
        except TaxiError as exc:
            messagebox.showerror(
                "Could not cancel", str(exc), parent=self.root
            )
            return
        extra = ""
        if cancelled.driver_id:
            extra = (
                f"\n{self._driver_name(cancelled.driver_id)} has been "
                "released from the trip."
            )
        messagebox.showinfo(
            "Booking cancelled",
            f"Booking {cancelled.booking_id} has been cancelled.{extra}",
            parent=self.root,
        )
        self.show_customer_dashboard(customer)

    def _open_booking_dialog(
        self, customer: Customer, booking: Booking | None = None
    ) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("Update booking" if booking else "Book a taxi")
        dialog.configure(bg=BACKGROUND)
        dialog.transient(self.root)
        dialog.resizable(False, False)

        card = self._card(dialog)
        card.pack(fill="both", expand=True, padx=16, pady=16)
        inner = tk.Frame(card, bg=SURFACE)
        inner.pack(fill="both", expand=True, padx=24, pady=20)

        tk.Label(
            inner,
            text="Update your trip" if booking else "Where are you going?",
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 19, "bold"),
            anchor="w",
        ).pack(fill="x")
        subtitle = (
            f"Booking {booking.booking_id}  |  "
            f"{format_booking_slot(booking)}"
            if booking
            else "Enter your route and pickup date and time."
        )
        tk.Label(
            inner,
            text=subtitle,
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 9),
            anchor="w",
            justify="left",
            wraplength=450,
        ).pack(fill="x", pady=(4, 14))

        if booking and booking.driver_id:
            tk.Label(
                inner,
                text=(
                    f"Assigned to {self._driver_name(booking.driver_id)}. "
                    "A new time will be checked against their schedule."
                ),
                bg="#F7F9FB",
                fg=MUTED,
                font=(self.font_family, 8),
                anchor="w",
                justify="left",
                wraplength=450,
                padx=10,
                pady=7,
            ).pack(fill="x", pady=(0, 12))

        default_date = (
            booking.date
            if booking
            else self.app.booking_service.now().date() + timedelta(days=1)
        )
        default_time = booking.time.strftime("%H:%M") if booking else "10:00"
        pickup_var = tk.StringVar(value=booking.pickup if booking else "")
        dropoff_var = tk.StringVar(value=booking.dropoff if booking else "")
        date_var = tk.StringVar(value=default_date.isoformat())
        time_var = tk.StringVar(value=default_time)

        pickup_entry = self._dialog_field(
            inner, "Pickup location", pickup_var
        )
        self._dialog_field(inner, "Drop-off location", dropoff_var)

        row = tk.Frame(inner, bg=SURFACE)
        row.pack(fill="x")
        left = tk.Frame(row, bg=SURFACE)
        left.pack(side="left", fill="x", expand=True, padx=(0, 6))
        right = tk.Frame(row, bg=SURFACE)
        right.pack(side="left", fill="x", expand=True, padx=(6, 0))
        self._dialog_field(
            left, "Travel date", date_var, hint="YYYY-MM-DD"
        )
        self._dialog_field(
            right, "Pickup time", time_var, hint="HH:MM, 24-hour"
        )

        error_var = tk.StringVar()
        tk.Label(
            inner,
            textvariable=error_var,
            bg=SURFACE,
            fg=DANGER,
            font=(self.font_family, 9),
            anchor="w",
            justify="left",
            wraplength=450,
            height=2,
        ).pack(fill="x", pady=(2, 4))

        buttons = tk.Frame(inner, bg=SURFACE)
        buttons.pack(fill="x", pady=(4, 0))
        ttk.Button(
            buttons,
            text="Cancel",
            style="Secondary.TButton",
            command=lambda: self._close_dialog(dialog),
        ).pack(side="right", padx=(8, 0))
        submit = ttk.Button(
            buttons,
            text="Save changes" if booking else "Book taxi",
            style="Accent.TButton",
            command=lambda: submit_booking(),
        )
        submit.pack(side="right")

        def close() -> None:
            self._close_dialog(dialog)

        def submit_booking() -> None:
            error_var.set("")
            try:
                if booking is None:
                    created = self.app.booking_service.create_booking(
                        customer.customer_id,
                        pickup_var.get(),
                        dropoff_var.get(),
                        date_var.get(),
                        time_var.get(),
                    )
                else:
                    created = self.app.booking_service.update_booking(
                        booking.booking_id,
                        customer.customer_id,
                        pickup=pickup_var.get(),
                        dropoff=dropoff_var.get(),
                        date_value=date_var.get(),
                        time_value=time_var.get(),
                    )
            except TaxiError as exc:
                error_var.set(str(exc))
                return

            close()
            if booking is None:
                messagebox.showinfo(
                    "Booking created",
                    f"Booking {created.booking_id} for "
                    f"{format_booking_slot(created)} has been created.\n"
                    "An administrator will assign a driver.",
                    parent=self.root,
                )
            else:
                messagebox.showinfo(
                    "Booking updated",
                    f"Booking {created.booking_id} is now scheduled for "
                    f"{format_booking_slot(created)}.",
                    parent=self.root,
                )
            self.show_customer_dashboard(customer)

        dialog.protocol("WM_DELETE_WINDOW", close)
        dialog.bind("<Return>", lambda _event: submit_booking())
        dialog.bind("<Escape>", lambda _event: close())
        self._center_dialog(dialog, 530, 500)
        dialog.grab_set()
        pickup_entry.focus_set()
