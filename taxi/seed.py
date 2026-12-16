"""Create the default administrator and driver accounts.

The brief requires drivers and administrators to log in but does not describe
how their accounts are created.  This module seeds a small set of realistic
accounts on the first run.  Existing data is never overwritten.
"""

from __future__ import annotations

from datetime import datetime
from typing import Callable

from .config import (
    DEFAULT_ADMIN_PASSWORD,
    DEFAULT_ADMIN_USERNAME,
    DEFAULT_DRIVER_PASSWORD,
)
from .models import Admin, Driver
from .repositories import AdminRepository, DriverRepository
from .security import hash_password

_SEED_DRIVERS = (
    {
        "name": "Daniel Brooks",
        "phone": "07700 900101",
        "email": "daniel.brooks@citycab.example",
        "username": "driver1",
    },
    {
        "name": "Aisha Patel",
        "phone": "07700 900102",
        "email": "aisha.patel@citycab.example",
        "username": "driver2",
    },
    {
        "name": "Marcus Lee",
        "phone": "07700 900103",
        "email": "marcus.lee@citycab.example",
        "username": "driver3",
    },
)


def seed_default_accounts(
    drivers: DriverRepository,
    admins: AdminRepository,
    *,
    clock: Callable[[], datetime] = datetime.now,
) -> bool:
    """Seed missing account groups.  Returns True if anything was created."""

    created = False
    now = clock()

    if not admins.list_all():
        admins.add(
            Admin(
                admin_id="",
                name="CityCab Administrator",
                phone="01234 567890",
                email="admin@citycab.example",
                username=DEFAULT_ADMIN_USERNAME,
                password_hash=hash_password(DEFAULT_ADMIN_PASSWORD),
                created_at=now,
            )
        )
        created = True

    if not drivers.list_all():
        for details in _SEED_DRIVERS:
            drivers.add(
                Driver(
                    driver_id="",
                    name=details["name"],
                    phone=details["phone"],
                    email=details["email"],
                    username=details["username"],
                    password_hash=hash_password(DEFAULT_DRIVER_PASSWORD),
                    active=True,
                    created_at=now,
                )
            )
        created = True

    return created
