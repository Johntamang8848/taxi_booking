"""Optional demonstration data for screenshots and quick evaluation."""

from __future__ import annotations

from datetime import timedelta

from .app import TaxiApplication
from .config import DEMO_CUSTOMER_EMAIL, DEMO_CUSTOMER_PASSWORD
from .errors import TaxiError
from .models import Customer


def seed_demo_data(app: TaxiApplication) -> tuple[Customer, int]:
    """Create a demo customer and two future bookings if they do not exist.

    The operation is idempotent: running it again will not duplicate records.
    It returns the demo customer and the number of bookings created.
    """

    customer = app.customers.get_by_email(DEMO_CUSTOMER_EMAIL)
    if customer is None:
        customer = app.auth.register_customer(
            name="Jane Doe",
            address="14 Maple Avenue, Bedford, MK40 1AA",
            phone="07700 900201",
            email=DEMO_CUSTOMER_EMAIL,
            password=DEMO_CUSTOMER_PASSWORD,
        )

    if app.booking_service.list_customer_bookings(customer.customer_id):
        return customer, 0

    now = app.clock()
    first_date = now.date() + timedelta(days=1)
    second_date = now.date() + timedelta(days=2)

    first = app.booking_service.create_booking(
        customer.customer_id,
        "Bedford Railway Station",
        "Luton Airport Terminal",
        first_date,
        "09:30",
    )
    app.booking_service.create_booking(
        customer.customer_id,
        "Bedford High Street",
        "Milton Keynes Central",
        second_date,
        "14:00",
    )

    # Assign the first demo trip to an available driver where possible.
    try:
        available = app.admin_service.list_available_drivers(first.booking_id)
        if available:
            app.admin_service.assign_driver(
                first.booking_id, available[0].driver_id
            )
    except TaxiError:
        # A busy or unusual existing schedule should not break the demo.
        pass

    return customer, 2
