
# C4 Level 2 - Container Diagram
## Flight Booking System (Group 17)

This diagram shows the main containers inside the
Flight Booking System, how they communicate, and the
external system that the Backend API uses.

```mermaid
flowchart TB

    customer["«Person»<br/><b>Customer</b>"]
    admin["«Person»<br/><b>Airline Administrator</b>"]
    manager["«Person»<br/><b>System Manager</b>"]

    subgraph boundary["Flight Booking System «Software System»"]

        web["«Container»<br/><b>Web Application</b><br/>[HTML / CSS / JavaScript]<br/><br/>Customer interface,<br/>admin dashboard and account provisioning."]

        api["«Container»<br/><b>Backend API</b><br/>[Python / FastAPI]<br/><br/>Authentication, authorization,<br/>flight search, booking logic,<br/>seat holding, payment simulation,<br/>notifications and refunds."]

        db[("«Container: Database»<br/><b>Database</b><br/>[SQLite]<br/><br/>Users, roles, airports,<br/>aircraft, flights, seats,<br/>bookings, payments,<br/>tickets and notifications.")]

    end

    airline["«External System»<br/><b>Airline Flight Data System</b><br/><br/>Flight schedules and prices<br/>from the airline companies.<br/>Simulated in this project."]

    customer -->|"HTTPS"| web
    admin -->|"HTTPS"| web
    manager -->|"Creates administrator accounts<br/>[HTTPS]"| web

    web -->|"HTTPS / JSON"| api

    api -->|"SQL / Database transactions"| db
    api -->|"Requests flight schedules<br/>[JSON, simulated]"| airline

    classDef person fill:#08427b,stroke:#052e56,color:#fff
    classDef container fill:#438dd5,stroke:#2e6295,color:#fff
    classDef database fill:#1168bd,stroke:#0b4884,color:#fff

    class customer,admin,manager person
    class web,api container
    classDef external fill:#999999,stroke:#6b6b6b,color:#fff
    class db database
    class airline external

    style boundary fill:#ffffff,stroke:#444444,stroke-dasharray:6 4,color:#08427b
```
