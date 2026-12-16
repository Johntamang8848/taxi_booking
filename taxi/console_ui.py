"""The required text-based menu interface."""

from __future__ import annotations

import getpass
from typing import Callable

from .app import TaxiApplication
from .errors import TaxiError, ValidationError
from .formatting import (
    format_booking_slot,
    format_date,
    format_time,
    shorten,
)
from .models import Admin, Booking, BookingStatus, Customer, Driver
from .validation import (
    parse_date,
    parse_time,
    validate_address,
    validate_email,
    validate_location,
    validate_name,
    validate_password,
    validate_phone,
)

LINE = "=" * 100


class ConsoleUI:
    """Interactive menu system for customers, drivers and administrators."""

    def __init__(self, app: TaxiApplication) -> None:
        self.app = app

    # ------------------------------------------------------------------
    # Entry point
    # ------------------------------------------------------------------
    def run(self) -> None:
        try:
            self._banner()
            while True:
                choice = self._menu(
                    "Main Menu",
                    [
                        "Customer login",
                        "Register as a new customer",
                        "Driver login",
                        "Administrator login",
                        "Exit",
                    ],
                )
                if choice == 1:
                    self._customer_login()
                elif choice == 2:
                    self._register_customer()
                elif choice == 3:
                    self._driver_login()
                elif choice == 4:
                    self._admin_login()
                else:
                    self._info("Thank you for using CityCab. Goodbye!")
                    return
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")

    # ------------------------------------------------------------------
    # Presentation helpers
    # ------------------------------------------------------------------
    def _banner(self) -> None:
        print()
        print(LINE)
        print("                              C I T Y C A B")
        print("                         Taxi Booking System")
        print("                      Text-based menu interface")
        print(LINE)

    def _section(self, title: str, subtitle: str = "") -> None:
        print()
        print(LINE)
        print(f"  {title}")
        if subtitle:
            print(f"  {subtitle}")
        print(LINE)

    def _menu(self, title: str, options: list[str]) -> int:
        print()
        print(f"  {title}")
        print("  " + "-" * len(title))
        for number, option in enumerate(options, start=1):
            print(f"  {number}. {option}")
        while True:
            raw = input(f"\n  Select an option (1-{len(options)}): ").strip()
            if raw.isdigit() and 1 <= int(raw) <= len(options):
                return int(raw)
            self._error(f"Enter a number from 1 to {len(options)}.")

    def _success(self, message: str) -> None:
        print(f"\n  [OK] {message}")

    def _info(self, message: str) -> None:
        print(f"\n  [i] {message}")

    def _error(self, message: str) -> None:
        print(f"\n  [ERROR] {message}")

    def _pause(self) -> None:
        input("\n  Press Enter to continue...")

    def _read_password(self, prompt: str = "Password: ") -> str:
        try:
            return getpass.getpass(f"  {prompt}")
        except (EOFError, KeyboardInterrupt):
            raise
        except Exception:
            # Some IDEs do not provide a terminal that getpass can control.
            return input(f"  {prompt}")

    def _ask_validated(
        self,
        label: str,
        validator: Callable[[object], object],
        *,
        secret: bool = False,
    ) -> object:
        while True:
            raw = (
                self._read_password(f"{label}: ")
                if secret
                else input(f"  {label}: ").strip()
            )
            try:
                return validator(raw)
            except ValidationError as exc:
                self._error(str(exc))

    def _ask_optional(
        self,
        label: str,
        current: object,
        validator: Callable[[object], object],
    ) -> object | None:
        while True:
            raw = input(
                f"  {label} [{current}] (Enter to keep): "
            ).strip()
            if not raw:
                return None
            try:
                return validator(raw)
            except ValidationError as exc:
                self._error(str(exc))

    def _confirm(self, question: str, default: bool = False) -> bool:
        suffix = "[Y/n]" if default else "[y/N]"
        while True:
            raw = input(f"  {question} {suffix}: ").strip().lower()
            if not raw:
                return default
            if raw in {"y", "yes"}:
                return True
            if raw in {"n", "no"}:
                return False
            self._error("Please answer y or n.")

    def _table(self, headers: list[str], rows: list[list[object]]) -> None:
        if not rows:
            print("  (No records.)")
            return
        string_rows = [
            [
                " ".join(str(cell).replace("\n", " ").split())
                for cell in row
            ]
            for row in rows
        ]
        max_widths = [30] * len(headers)
        widths = []
        for index, header in enumerate(headers):
            content_width = max(
                len(header),
                max(len(row[index]) for row in string_rows),
            )
            widths.append(min(max(4, content_width), max_widths[index]))

        def clip(text: str, width: int) -> str:
            if len(text) <= width:
                return text
            return text[: max(1, width - 3)].rstrip() + "..."

        print(
            "  "
            + " | ".join(
                clip(header, widths[index]).ljust(widths[index])
                for index, header in enumerate(headers)
            )
        )
        print("  " + "-+-".join("-" * width for width in widths))
        for row in string_rows:
            print(
                "  "
                + " | ".join(
                    clip(cell, widths[index]).ljust(widths[index])
                    for index, cell in enumerate(row)
                )
            )

    # ------------------------------------------------------------------
    # Lookup / display helpers
    # ------------------------------------------------------------------
    def _customer_name(self, customer_id: str) -> str:
        customer = self.app.customers.get(customer_id)
        return customer.name if customer else customer_id

    def _driver_name(self, driver_id: str) -> str:
        if not driver_id:
            return "Unassigned"
        driver = self.app.drivers.get(driver_id)
        return driver.name if driver else driver_id

    def _booking_rows(
        self, bookings: list[Booking], mode: str
    ) -> list[list[object]]:
        rows = []
        for booking in bookings:
            base = [
                booking.booking_id,
                format_date(booking.date),
                format_time(booking.time),
                shorten(booking.pickup, 28),
                shorten(booking.dropoff, 28),
                self._driver_name(booking.driver_id),
                booking.status.value,
            ]
            if mode == "admin":
                rows.append(
                    [booking.booking_id, self._customer_name(booking.customer_id)]
                    + base[1:]
                )
            elif mode == "driver":
                rows.append(
                    [
                        booking.booking_id,
                        self._customer_name(booking.customer_id),
                        format_date(booking.date),
                        format_time(booking.time),
                        shorten(booking.pickup, 25),
                        shorten(booking.dropoff, 25),
                        booking.status.value,
                    ]
                )
            else:
                rows.append(base)
        return rows

    def _print_booking(self, booking: Booking, *, show_customer: bool = False) -> None:
        print(f"\n  Booking:   {booking.booking_id}")
        if show_customer:
            print(f"  Customer:  {self._customer_name(booking.customer_id)}")
        print(f"  When:      {format_booking_slot(booking)}")
        print(f"  Pickup:    {booking.pickup}")
        print(f"  Drop-off:  {booking.dropoff}")
        print(f"  Status:    {booking.status.value}")
        if booking.driver_id:
            driver = self.app.drivers.get(booking.driver_id)
            if driver:
                print(
                    f"  Driver:    {driver.name} ({driver.driver_id}) "
                    f"- {driver.phone}"
                )
            else:
                print(f"  Driver:    {booking.driver_id}")
        else:
            print("  Driver:    Not assigned yet")

    def _upcoming(self, bookings: list[Booking]) -> list[Booking]:
        now = self.app.booking_service.now()
        return [
            booking
            for booking in bookings
            if booking.status.is_active and booking.scheduled_at > now
        ]

    def _find_in_list(
        self, bookings: list[Booking], reference: str
    ) -> Booking | None:
        target = reference.strip().upper()
        for booking in bookings:
            if booking.booking_id == target:
                return booking
        return None

    # ------------------------------------------------------------------
    # Customer area
    # ------------------------------------------------------------------
    def _customer_login(self) -> None:
        self._section("Customer Login")
        while True:
            email = input("  Email address (blank to go back): ").strip()
            if not email:
                return
            password = self._read_password()
            try:
                customer = self.app.auth.login_customer(email, password)
            except TaxiError as exc:
                self._error(str(exc))
                if not self._confirm("Try again?", default=True):
                    return
                continue
            self._success(f"Welcome back, {customer.name}!")
            self._customer_dashboard(customer)
            return

    def _register_customer(self) -> None:
        self._section(
            "Create a Customer Account",
            "Register with your name, address, phone number and email.",
        )
        name = self._ask_validated("Full name", validate_name)
        address = self._ask_validated("Address", validate_address)
        phone = self._ask_validated("Phone number", validate_phone)
        while True:
            email = self._ask_validated("Email address", validate_email)
            if self.app.customers.get_by_email(str(email)) is not None:
                self._error(
                    "An account with that email address already exists. "
                    "Try another email or log in."
                )
                continue
            break

        while True:
            password = self._ask_validated(
                "Password (minimum 8 characters, with a letter and a number)",
                validate_password,
                secret=True,
            )
            confirmation = self._read_password("Confirm password: ")
            if password != confirmation:
                self._error("The passwords do not match. Please try again.")
                continue
            break

        try:
            customer = self.app.auth.register_customer(
                name, address, phone, email, password
            )
        except TaxiError as exc:
            self._error(str(exc))
            return

        self._success(
            f"Account created. Your customer ID is {customer.customer_id}."
        )
        self._customer_dashboard(customer)

    def _customer_dashboard(self, customer: Customer) -> None:
        while True:
            bookings = self.app.booking_service.list_customer_bookings(
                customer.customer_id
            )
            upcoming = self._upcoming(bookings)
            completed = sum(
                1 for booking in bookings if booking.status is BookingStatus.COMPLETED
            )
            cancelled = sum(
                1 for booking in bookings if booking.status is BookingStatus.CANCELLED
            )
            self._section(
                "Customer Portal",
                f"{customer.name}  |  {customer.email}  |  {customer.customer_id}",
            )
            print(
                f"  Upcoming trips: {len(upcoming)}   "
                f"Completed: {completed}   Cancelled: {cancelled}"
            )
            choice = self._menu(
                "Customer Menu",
                [
                    "Book a taxi",
                    "View my bookings",
                    "Update a booking",
                    "Cancel a booking",
                    "Logout",
                ],
            )
            if choice == 1:
                self._book_taxi(customer)
            elif choice == 2:
                self._view_customer_bookings(customer)
            elif choice == 3:
                self._update_customer_booking(customer)
            elif choice == 4:
                self._cancel_customer_booking(customer)
            else:
                self._info("You have been logged out.")
                return

    def _book_taxi(self, customer: Customer) -> None:
        self._section("Book a Taxi")
        pickup = self._ask_validated(
            "Pickup location", lambda value: validate_location(value, "Pickup location")
        )
        while True:
            dropoff = self._ask_validated(
                "Drop-off location",
                lambda value: validate_location(value, "Drop-off location"),
            )
            if str(dropoff).casefold() != str(pickup).casefold():
                break
            self._error("Pickup and drop-off locations must be different.")

        while True:
            trip_date = self._ask_validated(
                "Travel date (YYYY-MM-DD)", parse_date
            )
            trip_time = self._ask_validated(
                "Pickup time (HH:MM, 24-hour)", parse_time
            )
            try:
                booking = self.app.booking_service.create_booking(
                    customer.customer_id,
                    pickup,
                    dropoff,
                    trip_date,
                    trip_time,
                )
                break
            except ValidationError as exc:
                self._error(str(exc))
                self._info("Please re-enter the date and time.")
            except TaxiError as exc:
                self._error(str(exc))
                return

        self._success(f"Booking {booking.booking_id} created.")
        self._print_booking(booking)
        self._info("An administrator will assign a driver to your trip.")
        self._pause()

    def _view_customer_bookings(self, customer: Customer) -> None:
        bookings = self.app.booking_service.list_customer_bookings(
            customer.customer_id
        )
        self._section("My Bookings")
        if not bookings:
            self._info("You have not made any bookings yet.")
        else:
            self._table(
                ["Ref", "Date", "Time", "Pickup", "Drop-off", "Driver", "Status"],
                self._booking_rows(bookings, "customer"),
            )
        self._pause()

    def _update_customer_booking(self, customer: Customer) -> None:
        bookings = self._upcoming(
            self.app.booking_service.list_customer_bookings(customer.customer_id)
        )
        self._section("Update a Booking")
        if not bookings:
            self._info("You have no upcoming bookings that can be changed.")
            self._pause()
            return

        self._table(
            ["Ref", "Date", "Time", "Pickup", "Drop-off", "Driver", "Status"],
            self._booking_rows(bookings, "customer"),
        )
        reference = input(
            "\n  Booking reference (blank to go back): "
        ).strip().upper()
        if not reference:
            return
        booking = self._find_in_list(bookings, reference)
        if booking is None:
            self._error("That booking reference is not in your upcoming trips.")
            self._pause()
            return

        self._print_booking(booking)
        self._info("Press Enter on any field to keep its current value.")
        while True:
            new_pickup = self._ask_optional(
                "Pickup location", booking.pickup, validate_location
            )
            new_dropoff = self._ask_optional(
                "Drop-off location", booking.dropoff, validate_location
            )
            new_date = self._ask_optional(
                "Travel date (YYYY-MM-DD)", booking.date, parse_date
            )
            new_time = self._ask_optional(
                "Pickup time (HH:MM)", booking.time, parse_time
            )
            if all(
                value is None
                for value in (new_pickup, new_dropoff, new_date, new_time)
            ):
                self._info("No changes were made.")
                self._pause()
                return
            try:
                updated = self.app.booking_service.update_booking(
                    booking.booking_id,
                    customer.customer_id,
                    pickup=new_pickup,
                    dropoff=new_dropoff,
                    date_value=new_date,
                    time_value=new_time,
                )
            except TaxiError as exc:
                self._error(str(exc))
                if not self._confirm("Try different details?", default=True):
                    return
                continue
            self._success(f"Booking {updated.booking_id} updated.")
            self._print_booking(updated)
            self._pause()
            return

    def _cancel_customer_booking(self, customer: Customer) -> None:
        bookings = self._upcoming(
            self.app.booking_service.list_customer_bookings(customer.customer_id)
        )
        self._section("Cancel a Booking")
        if not bookings:
            self._info("You have no upcoming bookings that can be cancelled.")
            self._pause()
            return

        self._table(
            ["Ref", "Date", "Time", "Pickup", "Drop-off", "Driver", "Status"],
            self._booking_rows(bookings, "customer"),
        )
        reference = input(
            "\n  Booking reference (blank to go back): "
        ).strip().upper()
        if not reference:
            return
        booking = self._find_in_list(bookings, reference)
        if booking is None:
            self._error("That booking reference is not in your upcoming trips.")
            self._pause()
            return

        self._print_booking(booking)
        if not self._confirm(
            f"Cancel booking {booking.booking_id}?", default=False
        ):
            self._info("Cancellation aborted.")
            self._pause()
            return
        try:
            cancelled = self.app.booking_service.cancel_booking(
                booking.booking_id, customer.customer_id
            )
        except TaxiError as exc:
            self._error(str(exc))
            self._pause()
            return
        self._success(f"Booking {cancelled.booking_id} cancelled.")
        if cancelled.driver_id:
            self._info(
                f"{self._driver_name(cancelled.driver_id)} has been released "
                "from this trip."
            )
        self._pause()

    # ------------------------------------------------------------------
    # Driver area
    # ------------------------------------------------------------------
    def _driver_login(self) -> None:
        self._section("Driver Login")
        while True:
            username = input(
                "  Driver username (blank to go back): "
            ).strip()
            if not username:
                return
            password = self._read_password()
            try:
                driver = self.app.auth.login_driver(username, password)
            except TaxiError as exc:
                self._error(str(exc))
                if not self._confirm("Try again?", default=True):
                    return
                continue
            self._success(f"Welcome, {driver.name}!")
            self._driver_dashboard(driver)
            return

    def _driver_dashboard(self, driver: Driver) -> None:
        while True:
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
            self._section(
                "Driver Portal",
                f"{driver.name}  |  {driver.driver_id}  |  {driver.phone}",
            )
            print(
                f"  Upcoming trips: {len(upcoming)}   "
                f"Completed trips: {len(completed)}"
            )
            choice = self._menu(
                "Driver Menu",
                [
                    "View my upcoming trips",
                    "View my completed trips",
                    "Mark a trip as completed",
                    "Logout",
                ],
            )
            if choice == 1:
                self._view_driver_trips(upcoming, "My Upcoming Trips")
            elif choice == 2:
                self._view_driver_trips(completed, "My Completed Trips")
            elif choice == 3:
                self._complete_driver_trip(driver, upcoming)
            else:
                self._info("You have been logged out.")
                return

    def _view_driver_trips(
        self, bookings: list[Booking], title: str
    ) -> None:
        self._section(title)
        if not bookings:
            self._info("There are no trips to display.")
        else:
            self._table(
                [
                    "Ref",
                    "Customer",
                    "Date",
                    "Time",
                    "Pickup",
                    "Drop-off",
                    "Status",
                ],
                self._booking_rows(bookings, "driver"),
            )
        self._pause()

    def _complete_driver_trip(
        self, driver: Driver, upcoming: list[Booking]
    ) -> None:
        self._section("Mark a Trip as Completed")
        if not upcoming:
            self._info("You have no upcoming assigned trips.")
            self._pause()
            return
        self._table(
            [
                "Ref",
                "Customer",
                "Date",
                "Time",
                "Pickup",
                "Drop-off",
                "Status",
            ],
            self._booking_rows(upcoming, "driver"),
        )
        reference = input(
            "\n  Booking reference (blank to go back): "
        ).strip().upper()
        if not reference:
            return
        booking = self._find_in_list(upcoming, reference)
        if booking is None:
            self._error("That booking is not in your upcoming trips.")
            self._pause()
            return
        self._print_booking(booking, show_customer=True)
        if not self._confirm(
            f"Mark booking {booking.booking_id} as completed?"
        ):
            self._info("No change was made.")
            self._pause()
            return
        try:
            completed = self.app.booking_service.complete_booking(
                booking.booking_id, driver.driver_id
            )
        except TaxiError as exc:
            self._error(str(exc))
            self._pause()
            return
        self._success(f"Booking {completed.booking_id} marked as completed.")
        self._pause()

    # ------------------------------------------------------------------
    # Administrator area
    # ------------------------------------------------------------------
    def _admin_login(self) -> None:
        self._section("Administrator Login")
        while True:
            username = input(
                "  Administrator username (blank to go back): "
            ).strip()
            if not username:
                return
            password = self._read_password()
            try:
                admin = self.app.auth.login_admin(username, password)
            except TaxiError as exc:
                self._error(str(exc))
                if not self._confirm("Try again?", default=True):
                    return
                continue
            self._success(f"Welcome, {admin.name}!")
            self._admin_dashboard(admin)
            return

    def _admin_dashboard(self, admin: Admin) -> None:
        while True:
            bookings = self.app.admin_service.list_all_bookings()
            drivers = self.app.admin_service.list_drivers()
            now = self.app.booking_service.now()
            active_upcoming = [
                booking
                for booking in bookings
                if booking.status.is_active and booking.scheduled_at > now
            ]
            assigned = sum(
                1 for booking in bookings if booking.status is BookingStatus.ASSIGNED
            )
            pending = sum(
                1 for booking in active_upcoming
                if booking.status is BookingStatus.PENDING
            )
            self._section(
                "Administrator Portal",
                f"{admin.name}  |  {admin.admin_id}",
            )
            print(
                f"  Bookings: {len(bookings)}   "
                f"Assignable: {len(active_upcoming)}   "
                f"Pending: {pending}   Assigned: {assigned}   "
                f"Drivers: {len(drivers)}"
            )
            choice = self._menu(
                "Administrator Menu",
                [
                    "View all bookings",
                    "Assign or reassign a driver",
                    "Unassign a driver",
                    "View driver schedules",
                    "Logout",
                ],
            )
            if choice == 1:
                self._view_admin_bookings()
            elif choice == 2:
                self._assign_driver_flow()
            elif choice == 3:
                self._unassign_driver_flow()
            elif choice == 4:
                self._view_driver_schedules()
            else:
                self._info("You have been logged out.")
                return

    def _view_admin_bookings(self) -> None:
        bookings = self.app.admin_service.list_all_bookings()
        self._section("All Bookings")
        if not bookings:
            self._info("There are no bookings in the system yet.")
        else:
            self._table(
                [
                    "Ref",
                    "Customer",
                    "Date",
                    "Time",
                    "Pickup",
                    "Drop-off",
                    "Driver",
                    "Status",
                ],
                self._booking_rows(bookings, "admin"),
            )
            counts = {
                status: sum(1 for booking in bookings if booking.status is status)
                for status in BookingStatus
            }
            print(
                "\n  "
                + "   ".join(
                    f"{status.value}: {counts[status]}" for status in BookingStatus
                )
            )
        self._pause()

    def _assign_driver_flow(self) -> None:
        self._section("Assign a Driver")
        bookings = self.app.admin_service.list_assignable_bookings()
        if not bookings:
            self._info("There are no upcoming bookings available for assignment.")
            self._pause()
            return

        self._table(
            [
                "Ref",
                "Customer",
                "Date",
                "Time",
                "Pickup",
                "Drop-off",
                "Driver",
                "Status",
            ],
            self._booking_rows(bookings, "admin"),
        )
        reference = input(
            "\n  Booking reference (blank to go back): "
        ).strip().upper()
        if not reference:
            return
        booking = self._find_in_list(bookings, reference)
        if booking is None:
            self._error("That booking is not available for assignment.")
            self._pause()
            return

        try:
            available = self.app.admin_service.list_available_drivers(
                booking.booking_id
            )
        except TaxiError as exc:
            self._error(str(exc))
            self._pause()
            return
        if booking.status is BookingStatus.ASSIGNED:
            available = [
                driver
                for driver in available
                if driver.driver_id != booking.driver_id
            ]

        self._print_booking(booking, show_customer=True)
        if not available:
            self._error(
                "No active driver is free for this time slot. "
                "Ask the customer to choose another time or use another driver."
            )
            self._pause()
            return

        print("\n  Drivers available for this time slot:")
        self._table(
            ["ID", "Driver", "Phone", "Upcoming trips"],
            [
                [
                    driver.driver_id,
                    driver.name,
                    driver.phone,
                    len(
                        self.app.booking_service.list_upcoming_for_driver(
                            driver.driver_id
                        )
                    ),
                ]
                for driver in available
            ],
        )
        driver_lookup = {driver.driver_id: driver for driver in available}
        while True:
            driver_id = input(
                "\n  Driver ID to assign (blank to go back): "
            ).strip().upper()
            if not driver_id:
                return
            if driver_id in driver_lookup:
                break
            self._error("Choose one of the driver IDs shown above.")
        driver = driver_lookup[driver_id]

        action = (
            f"Reassign {booking.booking_id} to {driver.name}?"
            if booking.driver_id
            else f"Assign {driver.name} to booking {booking.booking_id}?"
        )
        if not self._confirm(action, default=True):
            self._info("Assignment cancelled.")
            self._pause()
            return
        try:
            assigned = self.app.admin_service.assign_driver(
                booking.booking_id, driver.driver_id
            )
        except TaxiError as exc:
            self._error(str(exc))
            self._pause()
            return
        self._success(
            f"Booking {assigned.booking_id} assigned to {driver.name}."
        )
        self._pause()

    def _unassign_driver_flow(self) -> None:
        self._section("Unassign a Driver")
        bookings = [
            booking
            for booking in self.app.admin_service.list_assignable_bookings()
            if booking.status is BookingStatus.ASSIGNED
        ]
        if not bookings:
            self._info("There are no assigned upcoming bookings.")
            self._pause()
            return
        self._table(
            [
                "Ref",
                "Customer",
                "Date",
                "Time",
                "Pickup",
                "Drop-off",
                "Driver",
                "Status",
            ],
            self._booking_rows(bookings, "admin"),
        )
        reference = input(
            "\n  Booking reference (blank to go back): "
        ).strip().upper()
        if not reference:
            return
        booking = self._find_in_list(bookings, reference)
        if booking is None:
            self._error("That booking is not an assigned upcoming booking.")
            self._pause()
            return
        self._print_booking(booking, show_customer=True)
        if not self._confirm(
            f"Unassign {self._driver_name(booking.driver_id)} from "
            f"booking {booking.booking_id}?"
        ):
            self._info("No change was made.")
            self._pause()
            return
        try:
            unassigned = self.app.admin_service.unassign_driver(
                booking.booking_id
            )
        except TaxiError as exc:
            self._error(str(exc))
            self._pause()
            return
        self._success(
            f"Booking {unassigned.booking_id} is now pending and ready to be "
            "assigned again."
        )
        self._pause()

    def _view_driver_schedules(self) -> None:
        self._section("Driver Schedules")
        drivers = self.app.admin_service.list_drivers()
        if not drivers:
            self._info("There are no driver accounts.")
            self._pause()
            return
        self._table(
            ["ID", "Driver", "Phone", "Status", "Upcoming trips"],
            [
                [
                    driver.driver_id,
                    driver.name,
                    driver.phone,
                    "Active" if driver.active else "Inactive",
                    len(
                        self.app.booking_service.list_upcoming_for_driver(
                            driver.driver_id
                        )
                    ),
                ]
                for driver in drivers
            ],
        )
        driver_id = input(
            "\n  Driver ID to view schedule (blank to go back): "
        ).strip().upper()
        if not driver_id:
            return
        selected = next(
            (driver for driver in drivers if driver.driver_id == driver_id), None
        )
        if selected is None:
            self._error("That driver ID was not found.")
            self._pause()
            return
        trips = self.app.admin_service.driver_schedule(selected.driver_id)
        self._section(
            f"Schedule for {selected.name} ({selected.driver_id})",
            f"Phone: {selected.phone}  |  "
            f"Account: {'active' if selected.active else 'inactive'}",
        )
        if not trips:
            self._info("This driver has no trips.")
        else:
            self._table(
                [
                    "Ref",
                    "Customer",
                    "Date",
                    "Time",
                    "Pickup",
                    "Drop-off",
                    "Status",
                ],
                self._booking_rows(trips, "driver"),
            )
        self._pause()
