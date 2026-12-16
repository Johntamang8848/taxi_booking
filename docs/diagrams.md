# CityCab UML diagrams

The diagrams below use [Mermaid](https://mermaid.js.org/). Paste a block into
GitHub, the Mermaid Live Editor (<https://mermaid.live>) or a Mermaid-enabled
editor to render it as an image for the report.

---

## 1. Use-case diagram

```mermaid
flowchart LR
    Customer(["Customer"]):::actor
    Driver(["Driver"]):::actor
    Admin(["Administrator"]):::actor

    subgraph CityCab["CityCab Taxi Booking System"]
        Register(("Register as customer"))
        Login(("Log in"))
        Book(("Book a taxi"))
        ViewOwn(("View own bookings"))
        Update(("Update booking"))
        Cancel(("Cancel booking"))
        ViewTrips(("View assigned trips"))
        Complete(("Mark trip completed"))
        ViewAll(("View all bookings"))
        Assign(("Assign or reassign driver"))
        Unassign(("Unassign driver"))
        Schedule(("View driver schedules"))
    end

    Customer --> Register
    Customer --> Login
    Customer --> Book
    Customer --> ViewOwn
    Customer --> Update
    Customer --> Cancel

    Driver --> Login
    Driver --> ViewTrips
    Driver --> Complete

    Admin --> Login
    Admin --> ViewAll
    Admin --> Assign
    Admin --> Unassign
    Admin --> Schedule

    Book -.->|"includes"| Login
    Update -.->|"extends"| ViewOwn
    Cancel -.->|"extends"| ViewOwn
    Assign -.->|"includes"| Schedule
    Complete -.->|"includes"| ViewTrips

    classDef actor fill:#F2B134,stroke:#102A43,stroke-width:2px,color:#102A43;
```

**Actors and goals**

- **Customer:** register, log in, book a taxi, review bookings, change or cancel
  an upcoming trip.
- **Driver:** log in, view trips assigned to them, mark an assigned trip as
  completed.
- **Administrator:** log in, inspect every booking and driver schedule, assign a
  free driver, reassign, or unassign an upcoming trip.

---

## 2. Activity diagram — booking, assignment and completion

```mermaid
flowchart TD
    Start([Start]) --> Role{Who is using<br/>the system?}

    Role -->|Customer| LoginC[Enter email and password]
    LoginC --> ValidC{Valid customer<br/>credentials?}
    ValidC -->|No| ErrorC[Show error message]
    ErrorC --> LoginC
    ValidC -->|Yes| Choose{Choose action}

    Choose -->|Book| Details[Enter pickup, drop-off,<br/>date and time]
    Details --> Validate{Valid and<br/>in the future?}
    Validate -->|No| Details
    Validate -->|Yes| SaveBooking[Save booking as Pending]
    SaveBooking --> MyBookings[View own bookings]

    Choose -->|Update or cancel| Select[Select an active,<br/>upcoming booking]
    Select --> OwnBooking{Belongs to this<br/>customer?}
    OwnBooking -->|No| Deny[Refuse action]
    OwnBooking -->|Yes| Change{Update or cancel?}
    Change -->|Update| NewTime[Enter new route and time]
    NewTime --> FutureCheck{Still in the<br/>future?}
    FutureCheck -->|No| NewTime
    FutureCheck -->|Yes| DriverCheck{Already assigned<br/>to a driver?}
    DriverCheck -->|Yes| FreeCheck{New time free in<br/>that driver's schedule?}
    FreeCheck -->|No| Conflict[Show conflict and<br/>ask for another time]
    Conflict --> NewTime
    FreeCheck -->|Yes| SaveEdit[Save changes]
    DriverCheck -->|No| SaveEdit
    Change -->|Cancel| CancelBooking[Set status to Cancelled]
    CancelBooking --> MyBookings

    Role -->|Administrator| LoginA[Enter username and password]
    LoginA --> ValidA{Valid administrator<br/>credentials?}
    ValidA -->|No| ErrorA[Show error message]
    ErrorA --> LoginA
    ValidA -->|Yes| AllBookings[View all bookings]
    AllBookings --> Pick[Select an active,<br/>upcoming booking]
    Pick --> Available[Find active drivers with<br/>no overlapping trip]
    Available --> AnyDriver{Any driver<br/>available?}
    AnyDriver -->|No| NoDriver[Explain that no driver<br/>is free for the slot]
    AnyDriver -->|Yes| AssignDriver[Assign selected driver]
    AssignDriver --> Assigned[Status becomes Assigned]

    Role -->|Driver| LoginD[Enter username and password]
    LoginD --> ValidD{Valid driver<br/>credentials?}
    ValidD -->|No| ErrorD[Show error message]
    ErrorD --> LoginD
    ValidD -->|Yes| Trips[View assigned trips]
    Trips --> Finish{Mark trip<br/>completed?}
    Finish -->|No| Trips
    Finish -->|Yes| Completed[Status becomes Completed]

    SaveEdit --> End([End])
    MyBookings --> End
    Deny --> End
    Assigned --> End
    NoDriver --> End
    Completed --> End
```

The key decision is **FreeCheck**: the requested interval
`[start, start + 60 minutes)` is compared with every active booking for the
chosen driver. The assignment is only saved when no intervals overlap.
Back-to-back trips are allowed because touching endpoints do not overlap.

---

## 3. Class diagram

```mermaid
classDiagram
    direction LR

    class Customer {
        +str customer_id
        +str name
        +str address
        +str phone
        +str email
        +str password_hash
        +datetime created_at
    }

    class Driver {
        +str driver_id
        +str name
        +str phone
        +str email
        +str username
        +str password_hash
        +bool active
        +datetime created_at
        +label() str
    }

    class Admin {
        +str admin_id
        +str name
        +str phone
        +str email
        +str username
        +str password_hash
        +datetime created_at
    }

    class Booking {
        +str booking_id
        +str customer_id
        +str pickup
        +str dropoff
        +date date
        +time time
        +str driver_id
        +BookingStatus status
        +datetime created_at
        +datetime updated_at
        +scheduled_at() datetime
        +route() str
        +ends_at(minutes) datetime
    }

    class BookingStatus {
        <<enumeration>>
        PENDING
        ASSIGNED
        COMPLETED
        CANCELLED
        +is_active() bool
    }

    class AuthService {
        +register_customer(name, address, phone, email, password) Customer
        +login_customer(email, password) Customer
        +login_driver(username, password) Driver
        +login_admin(username, password) Admin
    }

    class BookingService {
        +int trip_duration_minutes
        +get_booking(booking_id) Booking
        +list_customer_bookings(customer_id) list
        +list_upcoming_for_driver(driver_id) list
        +list_all_for_driver(driver_id) list
        +driver_conflicts(driver_id, start, exclude_booking_id) list
        +is_driver_available(driver_id, start, exclude_booking_id) bool
        +create_booking(customer_id, pickup, dropoff, date, time) Booking
        +update_booking(booking_id, customer_id, ...) Booking
        +cancel_booking(booking_id, customer_id) Booking
        +complete_booking(booking_id, driver_id) Booking
    }

    class AdminService {
        +list_all_bookings() list
        +list_drivers() list
        +list_assignable_bookings() list
        +list_available_drivers(booking_id) list
        +assign_driver(booking_id, driver_id) Booking
        +unassign_driver(booking_id) Booking
        +driver_schedule(driver_id) list
    }

    class TaxiApplication {
        +Path data_dir
        +StoragePaths paths
        +CustomerRepository customers
        +DriverRepository drivers
        +AdminRepository admins
        +BookingRepository bookings
        +AuthService auth
        +BookingService booking_service
        +AdminService admin_service
    }

    class CsvRepository~T~ {
        <<abstract>>
        +Path path
        +list_all() list
        +get(entity_id) T
        +count() int
        +add(entity) T
        +update(entity) T
        +delete(entity_id) bool
        +from_row(row) T
        +to_row(entity) dict
        -_generate_id(existing_ids) str
        -_write_rows(rows) None
    }

    class CustomerRepository {
        +get_by_email(email) Customer
    }
    class DriverRepository {
        +get_by_username(username) Driver
        +list_active() list
    }
    class AdminRepository {
        +get_by_username(username) Admin
    }
    class BookingRepository {
        +list_for_customer(customer_id) list
        +list_for_driver(driver_id) list
    }

    Customer "1" --> "*" Booking : places
    Driver "1" --> "*" Booking : is assigned to
    Booking --> BookingStatus : has

    TaxiApplication *-- AuthService
    TaxiApplication *-- BookingService
    TaxiApplication *-- AdminService
    TaxiApplication *-- CustomerRepository
    TaxiApplication *-- DriverRepository
    TaxiApplication *-- AdminRepository
    TaxiApplication *-- BookingRepository

    AuthService ..> CustomerRepository
    AuthService ..> DriverRepository
    AuthService ..> AdminRepository
    BookingService ..> BookingRepository
    BookingService ..> CustomerRepository
    BookingService ..> DriverRepository
    AdminService ..> BookingService
    AdminService ..> DriverRepository
    AdminService ..> BookingRepository

    CsvRepository <|-- CustomerRepository
    CsvRepository <|-- DriverRepository
    CsvRepository <|-- AdminRepository
    CsvRepository <|-- BookingRepository
```

The presentation classes (`ConsoleUI`, `TaxiGUI` and its screen mixins) are
intentionally omitted to keep the diagram readable. Both call the three service
objects through `TaxiApplication` and never touch the repositories directly.

---

## 4. Booking state diagram

```mermaid
stateDiagram-v2
    [*] --> Pending : customer creates a future booking
    Pending --> Assigned : administrator assigns a free driver
    Assigned --> Pending : administrator unassigns
    Assigned --> Assigned : administrator reassigns to another free driver
    Pending --> Cancelled : customer cancels
    Assigned --> Cancelled : customer cancels
    Assigned --> Completed : assigned driver marks trip completed
    Completed --> [*]
    Cancelled --> [*]
```

Only `Pending` and `Assigned` are active states. Cancelled and completed trips
remain in the data file for history but no longer block a driver’s schedule.

---

## 5. Physical data model

```mermaid
erDiagram
    CUSTOMER ||--o{ BOOKING : places
    DRIVER |o--o{ BOOKING : "is assigned to"

    CUSTOMER {
        string customer_id PK
        string name
        string address
        string phone
        string email UK
        string password_hash
        datetime created_at
    }

    DRIVER {
        string driver_id PK
        string name
        string phone
        string email
        string username UK
        string password_hash
        boolean active
        datetime created_at
    }

    ADMIN {
        string admin_id PK
        string name
        string phone
        string email
        string username UK
        string password_hash
        datetime created_at
    }

    BOOKING {
        string booking_id PK
        string customer_id FK
        string pickup
        string dropoff
        date date
        time time
        string driver_id FK
        enum status
        datetime created_at
        datetime updated_at
    }
```

Each entity is one CSV file; the diagram shows the logical relationships that
the CSV columns represent.
