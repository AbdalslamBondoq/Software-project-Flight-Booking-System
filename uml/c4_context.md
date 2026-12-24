# C4 Level 1 - System Context

## Flight Booking System (Group 17)

This diagram shows the Flight Booking System as a black box, its users, the external system it depends on, and their interactions.

```mermaid
flowchart TD
    Customer["«Person»<br/><b>Customer</b><br/>Searches flights, books seats, makes payments and manages bookings."]
    Admin["«Person»<br/><b>Airline Administrator</b><br/>Manages flights, airports and aircraft."]
    Manager["«Person»<br/><b>System Manager</b><br/>Creates and configures administrator accounts in advance."]
    System["«Software System»<br/><b>Flight Booking System</b><br/>Customers book flights, airline administrators manage flight data, and the system manager creates administrator accounts."]
    Airline["«External System»<br/><b>Airline Flight Data System</b><br/>Owned by the airline companies. Provides flight schedules and prices. Simulated in this project."]

    Customer -->|Searches, books, pays and manages bookings| System
    Admin -->|Manages flights, airports and aircraft| System
    Manager -->|Creates administrator accounts| System
    System -->|Requests flight schedules and prices| Airline

    classDef person fill:#0b4075,stroke:#082d50,color:#fff
    classDef software fill:#1168bd,stroke:#0b4884,color:#fff
    class Customer,Admin,Manager person
    classDef external fill:#999999,stroke:#6b6b6b,color:#fff
    class System software
    class Airline external
```

## External System

| External system | Owner | What it provides | How it is handled in this project |
|---|---|---|---|
| Airline Flight Data System | Airline companies | Flight numbers, routes, departure and arrival times, and prices | Simulated. The backend reads sample airline data instead of calling a real airline. |

Payment processing and booking notifications are simulated inside the Flight Booking System, so they are not shown as external systems.
