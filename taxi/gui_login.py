"""Login and customer registration screens."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .config import (
    DEFAULT_ADMIN_PASSWORD,
    DEFAULT_ADMIN_USERNAME,
    DEFAULT_DRIVER_PASSWORD,
    DEFAULT_DRIVER_USERNAME,
    DEMO_CUSTOMER_EMAIL,
    DEMO_CUSTOMER_PASSWORD,
)
from .errors import TaxiError
from .gui_widgets import (
    AMBER,
    BACKGROUND,
    BORDER,
    DANGER,
    MUTED,
    NAVY,
    SUBTLE,
    SURFACE,
    TEXT,
    make_link,
)


class LoginScreens:
    """Mixin containing the login and registration pages."""

    # ------------------------------------------------------------------
    # Login
    # ------------------------------------------------------------------
    def show_login(self) -> None:
        self._reset_screen()
        self.current_user = None
        self.root.title("CityCab | Sign in")
        self.root.bind("<Return>", lambda _event: self._attempt_login())

        container = tk.Frame(self.root, bg=BACKGROUND)
        container.pack(fill="both", expand=True)
        self._build_brand_panel(container)

        right = tk.Frame(container, bg=BACKGROUND)
        right.pack(side="left", fill="both", expand=True)
        wrapper = tk.Frame(right, bg=BACKGROUND)
        wrapper.place(relx=0.5, rely=0.5, anchor="center")

        card = tk.Frame(
            wrapper,
            bg=SURFACE,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        card.pack()
        inner = tk.Frame(card, bg=SURFACE)
        inner.pack(padx=36, pady=30)

        tk.Label(
            inner,
            text="Welcome back",
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 23, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            inner,
            text="Log in to manage your taxi journeys.",
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 10),
            anchor="w",
        ).pack(fill="x", pady=(5, 18))

        tk.Label(
            inner,
            text="I am a",
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 9, "bold"),
            anchor="w",
        ).pack(fill="x")
        self.login_role_var = tk.StringVar(value="Customer")
        role_box = ttk.Combobox(
            inner,
            textvariable=self.login_role_var,
            values=["Customer", "Driver", "Administrator"],
            state="readonly",
            width=36,
            font=(self.font_family, 10),
        )
        role_box.pack(fill="x", pady=(4, 13))
        role_box.bind("<<ComboboxSelected>>", self._on_login_role_change)

        self.login_identifier_label = tk.Label(
            inner,
            text="Email address",
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 9, "bold"),
            anchor="w",
        )
        self.login_identifier_label.pack(fill="x")
        self.login_identifier_var = tk.StringVar()
        self.login_identifier_entry = ttk.Entry(
            inner,
            textvariable=self.login_identifier_var,
            width=38,
            font=(self.font_family, 10),
        )
        self.login_identifier_entry.pack(fill="x", pady=(4, 13))

        tk.Label(
            inner,
            text="Password",
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 9, "bold"),
            anchor="w",
        ).pack(fill="x")
        self.login_password_var = tk.StringVar()
        self.login_password_entry = ttk.Entry(
            inner,
            textvariable=self.login_password_var,
            width=38,
            font=(self.font_family, 10),
            show="\u2022",
        )
        self.login_password_entry.pack(fill="x", pady=(4, 5))

        self.login_show_password = tk.BooleanVar(value=False)
        tk.Checkbutton(
            inner,
            text="Show password",
            variable=self.login_show_password,
            command=self._toggle_login_password,
            bg=SURFACE,
            activebackground=SURFACE,
            fg=MUTED,
            activeforeground=TEXT,
            selectcolor=SURFACE,
            font=(self.font_family, 8),
            anchor="w",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        ).pack(fill="x", pady=(0, 8))

        self.login_error_var = tk.StringVar()
        tk.Label(
            inner,
            textvariable=self.login_error_var,
            bg=SURFACE,
            fg=DANGER,
            font=(self.font_family, 9),
            anchor="w",
            justify="left",
            wraplength=370,
            height=2,
        ).pack(fill="x")

        ttk.Button(
            inner,
            text="Log in",
            style="Accent.TButton",
            command=self._attempt_login,
        ).pack(fill="x", pady=(4, 10))

        divider = tk.Frame(inner, bg=BORDER, height=1)
        divider.pack(fill="x", pady=(2, 13))

        link_row = tk.Frame(inner, bg=SURFACE)
        link_row.pack(fill="x")
        tk.Label(
            link_row,
            text="New to CityCab?",
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 9),
        ).pack(side="left")
        make_link(
            link_row,
            " Create a customer account",
            self.show_register,
            bg=SURFACE,
            font=(self.font_family, 9, "underline"),
        ).pack(side="left")

        self.login_hint_var = tk.StringVar()
        tk.Label(
            inner,
            textvariable=self.login_hint_var,
            bg="#F7F9FB",
            fg=SUBTLE,
            font=(self.font_family, 8),
            justify="left",
            anchor="w",
            wraplength=360,
            padx=10,
            pady=8,
        ).pack(fill="x", pady=(14, 0))

        self._update_login_role()
        self.root.after(60, self.login_identifier_entry.focus_set)

    def _toggle_login_password(self) -> None:
        self.login_password_entry.configure(
            show="" if self.login_show_password.get() else "\u2022"
        )

    def _on_login_role_change(self, _event=None) -> None:
        self.login_identifier_var.set("")
        self.login_password_var.set("")
        self.login_error_var.set("")
        self._update_login_role()
        self.login_identifier_entry.focus_set()

    def _update_login_role(self) -> None:
        role = self.login_role_var.get()
        if role == "Customer":
            self.login_identifier_label.configure(text="Email address")
        else:
            self.login_identifier_label.configure(text="Username")

        if role == "Customer":
            if self.app.customers.get_by_email(DEMO_CUSTOMER_EMAIL):
                hint = (
                    f"Demo customer: {DEMO_CUSTOMER_EMAIL} / "
                    f"{DEMO_CUSTOMER_PASSWORD}"
                )
            else:
                hint = (
                    "No account yet? Use 'Create a customer account'. "
                    "New bookings are reviewed by an administrator."
                )
        elif role == "Driver":
            if self.app.drivers.get_by_username(DEFAULT_DRIVER_USERNAME):
                hint = (
                    f"Demo driver: {DEFAULT_DRIVER_USERNAME} / "
                    f"{DEFAULT_DRIVER_PASSWORD}"
                )
            else:
                hint = "Use the driver credentials provided by your administrator."
        else:
            if self.app.admins.get_by_username(DEFAULT_ADMIN_USERNAME):
                hint = (
                    f"Demo administrator: {DEFAULT_ADMIN_USERNAME} / "
                    f"{DEFAULT_ADMIN_PASSWORD}"
                )
            else:
                hint = "Use an administrator account configured for this system."
        self.login_hint_var.set(hint)

    def _attempt_login(self, _event=None) -> None:
        role = self.login_role_var.get()
        identifier = self.login_identifier_var.get().strip()
        password = self.login_password_var.get()
        self.login_error_var.set("")

        if not identifier or not password:
            self.login_error_var.set("Enter your credentials to continue.")
            return

        try:
            if role == "Customer":
                customer = self.app.auth.login_customer(identifier, password)
                self.show_customer_dashboard(customer)
            elif role == "Driver":
                driver = self.app.auth.login_driver(identifier, password)
                self.show_driver_dashboard(driver)
            else:
                admin = self.app.auth.login_admin(identifier, password)
                self.show_admin_dashboard(admin)
        except TaxiError as exc:
            self.login_error_var.set(str(exc))
            self.login_password_var.set("")
            self.login_password_entry.focus_set()

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------
    def show_register(self) -> None:
        self._reset_screen()
        self.current_user = None
        self.root.title("CityCab | Create an account")
        self.root.bind("<Return>", lambda _event: self._submit_registration())

        container = tk.Frame(self.root, bg=BACKGROUND)
        container.pack(fill="both", expand=True)
        self._build_brand_panel(container)

        right = tk.Frame(container, bg=BACKGROUND)
        right.pack(side="left", fill="both", expand=True)
        wrapper = tk.Frame(right, bg=BACKGROUND)
        wrapper.place(relx=0.5, rely=0.5, anchor="center")

        card = tk.Frame(
            wrapper,
            bg=SURFACE,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        card.pack()
        inner = tk.Frame(card, bg=SURFACE)
        inner.pack(padx=32, pady=25)

        make_link(
            inner,
            "< Back to login",
            self.show_login,
            bg=SURFACE,
            font=(self.font_family, 9, "underline"),
        ).pack(anchor="w")

        tk.Label(
            inner,
            text="Create your account",
            bg=SURFACE,
            fg=TEXT,
            font=(self.font_family, 21, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(9, 3))
        tk.Label(
            inner,
            text="Register once, then book and manage your taxi trips.",
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 9),
            anchor="w",
        ).pack(fill="x", pady=(0, 15))

        self.register_vars = {
            "name": tk.StringVar(),
            "phone": tk.StringVar(),
            "address": tk.StringVar(),
            "email": tk.StringVar(),
            "password": tk.StringVar(),
            "confirm": tk.StringVar(),
        }
        form = tk.Frame(inner, bg=SURFACE)
        form.pack(fill="x")
        form.grid_columnconfigure(0, weight=1, uniform="registration")
        form.grid_columnconfigure(1, weight=1, uniform="registration")

        self.register_name_entry = self._add_form_field(
            form, 0, 0, "Full name", self.register_vars["name"], padx=(0, 7)
        )
        self._add_form_field(
            form, 0, 1, "Phone number", self.register_vars["phone"], padx=(7, 0)
        )
        self._add_form_field(
            form, 1, 0, "Address", self.register_vars["address"], colspan=2
        )
        self._add_form_field(
            form, 2, 0, "Email address", self.register_vars["email"], colspan=2
        )
        self.register_password_entry = self._add_form_field(
            form,
            3,
            0,
            "Password",
            self.register_vars["password"],
            padx=(0, 7),
            show="\u2022",
            hint="At least 8 characters, including a letter and a number.",
        )
        self.register_confirm_entry = self._add_form_field(
            form,
            3,
            1,
            "Confirm password",
            self.register_vars["confirm"],
            padx=(7, 0),
            show="\u2022",
        )

        self.register_show_password = tk.BooleanVar(value=False)
        tk.Checkbutton(
            inner,
            text="Show passwords",
            variable=self.register_show_password,
            command=self._toggle_register_passwords,
            bg=SURFACE,
            activebackground=SURFACE,
            fg=MUTED,
            activeforeground=TEXT,
            selectcolor=SURFACE,
            font=(self.font_family, 8),
            anchor="w",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        ).pack(fill="x", pady=(0, 4))

        self.register_error_var = tk.StringVar()
        tk.Label(
            inner,
            textvariable=self.register_error_var,
            bg=SURFACE,
            fg=DANGER,
            font=(self.font_family, 9),
            anchor="w",
            justify="left",
            wraplength=470,
            height=2,
        ).pack(fill="x")

        ttk.Button(
            inner,
            text="Create account",
            style="Accent.TButton",
            command=self._submit_registration,
        ).pack(fill="x", pady=(3, 10))

        footer = tk.Frame(inner, bg=SURFACE)
        footer.pack(fill="x")
        tk.Label(
            footer,
            text="Already have an account?",
            bg=SURFACE,
            fg=MUTED,
            font=(self.font_family, 9),
        ).pack(side="left")
        make_link(
            footer,
            " Log in",
            self.show_login,
            bg=SURFACE,
            font=(self.font_family, 9, "underline"),
        ).pack(side="left")

        self.root.after(60, self.register_name_entry.focus_set)

    def _add_form_field(
        self,
        parent: tk.Frame,
        row: int,
        column: int,
        label: str,
        variable: tk.StringVar,
        *,
        colspan: int = 1,
        padx: tuple[int, int] = (0, 0),
        show: str = "",
        hint: str = "",
    ) -> ttk.Entry:
        wrapper = tk.Frame(parent, bg=SURFACE)
        wrapper.grid(
            row=row,
            column=column,
            columnspan=colspan,
            sticky="ew",
            padx=padx,
            pady=(0, 9),
        )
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
            show=show,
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
            ).pack(fill="x", pady=(2, 0))
        return entry

    def _toggle_register_passwords(self) -> None:
        show = "" if self.register_show_password.get() else "\u2022"
        self.register_password_entry.configure(show=show)
        self.register_confirm_entry.configure(show=show)

    def _submit_registration(self) -> None:
        values = {
            name: variable.get()
            for name, variable in self.register_vars.items()
            if name != "confirm"
        }
        confirm = self.register_vars["confirm"].get()
        self.register_error_var.set("")

        if values["password"] != confirm:
            self.register_error_var.set("The passwords do not match.")
            return

        try:
            customer = self.app.auth.register_customer(
                values["name"],
                values["address"],
                values["phone"],
                values["email"],
                values["password"],
            )
        except TaxiError as exc:
            self.register_error_var.set(str(exc))
            return

        self.show_customer_dashboard(customer)

    # ------------------------------------------------------------------
    # Shared brand panel
    # ------------------------------------------------------------------
    def _build_brand_panel(self, container: tk.Frame) -> None:
        panel = tk.Frame(container, bg=NAVY, width=400)
        panel.pack(side="left", fill="y")
        panel.pack_propagate(False)

        inner = tk.Frame(panel, bg=NAVY)
        inner.pack(fill="both", expand=True, padx=40, pady=34)

        tk.Label(
            inner,
            text="CIS093-1 PROJECT",
            bg=NAVY,
            fg=AMBER,
            font=(self.font_family, 8, "bold"),
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            inner,
            text="CityCab",
            bg=NAVY,
            fg="#FFFFFF",
            font=(self.font_family, 36, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(8, 0))
        tk.Label(
            inner,
            text="Taxi Booking System",
            bg=NAVY,
            fg="#BCCCDC",
            font=(self.font_family, 13),
            anchor="w",
        ).pack(fill="x", pady=(2, 15))

        accent = tk.Frame(inner, bg=AMBER, width=54, height=3)
        accent.pack(anchor="w")
        accent.pack_propagate(False)

        tk.Label(
            inner,
            text=(
                "A simple, reliable way to book a taxi, view assignments "
                "and keep every driver's schedule conflict-free."
            ),
            bg=NAVY,
            fg="#D9E2EC",
            font=(self.font_family, 10),
            justify="left",
            anchor="w",
            wraplength=300,
        ).pack(fill="x", pady=(18, 22))

        self._feature(
            inner,
            "Book and manage",
            "Customers book, update and cancel upcoming trips.",
        )
        self._feature(
            inner,
            "Clear schedules",
            "Drivers only see the journeys assigned to them.",
        )
        self._feature(
            inner,
            "No double-booking",
            "Admins are prevented from overlapping a driver's trips.",
        )

        spacer = tk.Frame(inner, bg=NAVY)
        spacer.pack(fill="both", expand=True)

        tk.Frame(inner, bg="#2C4A66", height=1).pack(fill="x", pady=(16, 12))
        tk.Label(
            inner,
            text="Mathematics and Concepts for Computational Thinking",
            bg=NAVY,
            fg="#BCCCDC",
            font=(self.font_family, 8),
            justify="left",
            anchor="w",
            wraplength=300,
        ).pack(fill="x")
        tk.Label(
            inner,
            text="Built with Python, text files and a Tkinter interface",
            bg=NAVY,
            fg="#829AB1",
            font=(self.font_family, 8),
            justify="left",
            anchor="w",
            wraplength=300,
        ).pack(fill="x", pady=(3, 0))

    def _feature(self, parent: tk.Frame, heading: str, description: str) -> None:
        row = tk.Frame(parent, bg=NAVY)
        row.pack(fill="x", pady=(0, 13))
        marker = tk.Frame(row, bg=AMBER, width=3)
        marker.pack(side="left", fill="y", padx=(0, 12))
        marker.pack_propagate(False)
        text = tk.Frame(row, bg=NAVY)
        text.pack(side="left", fill="x", expand=True)
        tk.Label(
            text,
            text=heading,
            bg=NAVY,
            fg="#FFFFFF",
            font=(self.font_family, 9, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            text,
            text=description,
            bg=NAVY,
            fg="#9FB3C8",
            font=(self.font_family, 8),
            justify="left",
            anchor="w",
            wraplength=255,
        ).pack(fill="x", pady=(2, 0))
