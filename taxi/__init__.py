"""CityCab - a taxi booking system for the CIS093-1 assignment.

The package is split into layers:

* ``models``       - domain entities (Customer, Driver, Admin, Booking)
* ``repositories`` - CSV text-file persistence
* ``services``     - authentication and business rules
* ``console_ui``   - the required text-based interface
* ``gui``          - optional Tkinter interface

Only the Python standard library is used.
"""

from .app import TaxiApplication, create_app

__all__ = ["TaxiApplication", "create_app"]
