# ERD - Data Model

## 1. Overview

This Entity Relationship Diagram (ERD) represents the database structure of the Flight Booking System.

It defines the main entities, their attributes, primary keys, foreign keys, and relationships.

The database supports customer accounts, administrator accounts, airports, aircraft, flights, seats, bookings, simulated payments, electronic tickets, and simulated booking confirmation notifications.

## 2. Entity Relationship Diagram

```mermaid
erDiagram

    USER ||--o{ BOOKING : makes
    USER ||--o{ SESSION : "logs in with"

    AIRPORT ||--o{ FLIGHT : "origin airport"
    AIRPORT ||--o{ FLIGHT : "destination airport"

    AIRCRAFT ||--o{ FLIGHT : operates

    FLIGHT ||--o{ SEAT : contains
    FLIGHT ||--o{ BOOKING : "booked on"

    SEAT ||--o{ BOOKING : "reserved through"

    BOOKING ||--o| PAYMENT : has
    BOOKING ||--o| TICKET : generates
    BOOKING ||--o| NOTIFICATION : "confirmed by"

    USER {
        int id PK
        string name
        string email UK
        string password_hash
        string role
        boolean is_active
        datetime created_at
    }

    SESSION {
        string token_hash PK
        int user_id FK
        datetime expires_at
    }

    AIRPORT {
        int id PK
        string code UK
        string city
    }

    AIRCRAFT {
        int id PK
        string registration UK
        string model
        int capacity
    }

    FLIGHT {
        int id PK
        string flight_number
        int origin_id FK
        int destination_id FK
        int aircraft_id FK
        datetime departure_time
        datetime arrival_time
        int price_fils
        string status
    }

    SEAT {
        int id PK
        int flight_id FK
        string seat_number
        string status
        datetime hold_expires_at
    }

    BOOKING {
        int id PK
        int user_id FK
        int flight_id FK
        int seat_id FK
        datetime created_at
        datetime hold_expires_at
        string status
        decimal total_amount
        decimal refund_amount
    }

    PAYMENT {
        int id PK
        int booking_id FK
        decimal amount
        string status
        datetime payment_date
    }

    TICKET {
        int id PK
        int booking_id FK
        string ticket_number UK
        datetime issued_at
    }

    NOTIFICATION {
        int id PK
        int booking_id FK
        string message
        datetime created_at
    }
```

## 3. Entity Descriptions

| Entity | Description |
|---|---|
| USER | Stores customer, administrator, and system manager account information. |
| SESSION | Stores the hash of each active login token and its expiry time (FR-03). |
| AIRPORT | Stores airport details, including airport code and city. |
| AIRCRAFT | Stores the registration, model, and passenger capacity of each aircraft. |
| FLIGHT | Stores flight schedules, prices, airport references, and aircraft information. |
| SEAT | Stores seats belonging to a specific flight and their availability status. |
| BOOKING | Stores customer reservations, booking status, temporary seat holds, and refund information. |
| PAYMENT | Stores simulated payment transaction information and payment status. |
| TICKET | Stores electronic ticket information issued after successful payment. |
| NOTIFICATION | Stores the simulated booking confirmation that the customer can view (FR-14). |

## 4. Important Database Rules and Constraints

### USER
- Each user has a unique email address.
- The `role` attribute identifies the account type: CUSTOMER, ADMIN, or SYSTEM_MANAGER.
- Customers can register through the system.
- Administrator accounts are created and configured by the System Manager.
- A user with `is_active` set to false cannot log in.

### SESSION
- Each session belongs to one user and expires 8 hours after login.
- Only the hash of the token is stored. Logging out deletes the session.
- Changing an administrator's password or deactivating the account deletes its sessions.

### AIRPORT
- Each airport has a unique code of three letters.
- An airport cannot be deleted while a flight uses it as origin or destination.

### AIRCRAFT
- Each aircraft has a unique registration. Two aircraft can have the same model.
- The capacity must be between 1 and 600 seats.
- An aircraft cannot be deleted, and its capacity cannot be changed, while a flight uses it.

### FLIGHT
- Each flight has one origin airport and one destination airport.
- Each flight operates using one aircraft.
- The origin and destination airports must be different.
- Flight departure time must be earlier than arrival time.
- Departure and arrival times are stored in UTC, so flights between time zones are compared correctly.
- The combination of `flight_number` and `departure_time` must be unique. The import uses it to detect a flight that already exists.
- The price must be greater than zero. It is stored as whole fils (1 JOD = 1000 fils) in the `price_fils` column, so amounts are never rounded.
- A flight number is an airline code of two characters, with at least one letter, followed by one to four digits, such as FB101.
- Flight status can be SCHEDULED, DELAYED, or CANCELLED. A new flight is SCHEDULED.
- A flight that has bookings cannot be deleted, and its aircraft cannot be changed. The administrator can set its status to CANCELLED instead.

### SEAT
- Each seat belongs to one flight.
- Adding a flight creates one AVAILABLE seat for each place in the aircraft capacity, in the same database transaction. Seats are numbered in rows of six: 1A to 1F, then 2A, and so on.
- Deleting a flight that has no bookings also deletes its seats. Changing its aircraft creates its seats again.
- The combination of `flight_id` and `seat_number` must be unique.
- Seat status can be AVAILABLE, HELD, or BOOKED.
- A temporary seat hold expires after 10 minutes if payment is not completed.

### BOOKING
- Each booking belongs to one customer.
- Each booking is associated with one flight and one seat.
- Booking status can be PENDING, CONFIRMED, CANCELLED, EXPIRED, or COMPLETED.
- A booking must not be confirmed if its temporary seat hold has expired.
- The system must prevent multiple active bookings for the same seat on the same flight.

### PAYMENT
- Each payment belongs to one booking.
- Payment status can be PENDING, SUCCESSFUL, FAILED, or REFUNDED.
- Payment processing and refunds are simulated.
- A booking can be confirmed only after successful payment.

### TICKET
- Each ticket belongs to one booking.
- A ticket is generated only after successful payment.
- Each ticket has a unique ticket number.

### NOTIFICATION
- Each notification belongs to one booking.
- A notification is recorded only after the booking is confirmed.
- Notifications are simulated and are not sent as real emails.

## 5. Cancellation and Refund Policy

- Customers can cancel confirmed bookings before flight departure.
- If cancellation occurs 14 days or more before departure, the customer receives a 50% refund.
- If cancellation occurs less than 14 days before departure, no refund is provided.
- The refund amount is stored in the `refund_amount` attribute of BOOKING.
- The payment status is updated according to the refund result.

## 6. Relationship and Cardinality Explanation

| Relationship | Cardinality | Explanation |
|---|---|---|
| USER - BOOKING | One-to-Many | One user can create multiple bookings. |
| USER - SESSION | One-to-Many | One user can be logged in on several devices. |
| AIRPORT - FLIGHT (Origin) | One-to-Many | One airport can be the origin of multiple flights. |
| AIRPORT - FLIGHT (Destination) | One-to-Many | One airport can be the destination of multiple flights. |
| AIRCRAFT - FLIGHT | One-to-Many | One aircraft can operate multiple flights over time. |
| FLIGHT - SEAT | One-to-Many | One flight contains multiple seats. |
| FLIGHT - BOOKING | One-to-Many | One flight can have multiple bookings. |
| SEAT - BOOKING | One-to-Many | A seat can have multiple historical bookings over time, but only one active booking at a time. |
| BOOKING - PAYMENT | One-to-Zero-or-One | A booking may have no payment initially or one payment record. |
| BOOKING - TICKET | One-to-Zero-or-One | A booking may have no ticket until payment succeeds. |
| BOOKING - NOTIFICATION | One-to-Zero-or-One | A booking has a confirmation notification only after it is confirmed. |

## 7. Additional Implementation Notes

- Foreign keys must enforce referential integrity between related entities.
- The system should use database transactions when holding or confirming seats to prevent double booking.
- The 10-minute expiration rule must be checked before confirming a booking.
- A database-level constraint or transactional validation must prevent multiple active bookings for the same flight seat.
- Passwords must be stored as secure hashes, never as plain text.
- Payment and notification functionality are simulated and do not require real external payment or email services.
