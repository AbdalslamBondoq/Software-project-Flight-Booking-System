# Flight Search Specification

This document describes how flight search, filtering, and sorting work (FR-04, FR-05, NFR-02). The user steps are in UC-03 and UC-04 of the [use case descriptions](../uml/use_case_description.md).

## Search Inputs

| Input | Required | Rule |
|---|---|---|
| Origin | Yes | An airport in the system. |
| Destination | Yes | An airport in the system that is different from the origin. |
| Travel date | Yes | Today or later. It is compared with the departure date in UTC, because flight times are stored and displayed in UTC. |

## Which Flights Are Returned

- A flight is returned when its origin, destination, and departure date match the search.
- Cancelled flights and flights that have already departed are not returned.
- Delayed flights are returned with their status.
- A flight with no available seats is returned and marked as full, so the customer knows that it exists.

## Displayed Information

Each result shows the flight number, origin, destination, departure and arrival times, duration, aircraft model, price, status, and number of available seats. Only seats with status `AVAILABLE` are counted.

## Filters and Sorting

| Option | Values | Default |
|---|---|---|
| Maximum price | Any price greater than zero, in JOD | No limit |
| Departure time | From and to a time of day, both included | The whole day |
| Sort by | Departure time, price from low to high, price from high to low | Departure time |

Filters work together: a flight must match all of them. Flights with the same price are ordered by departure time.

## Messages

| Case | Message |
|---|---|
| No flight matches the search | No flights were found for this route and date. |
| Flights match the search but not the filters | No flights match these filters. Change or clear them. |

## Access

Only a logged-in customer can search. The customer can read the list of airports but cannot change it.

## Response Time

Results must appear within 3 seconds of submitting the search, with 1,000 flights in the database (NFR-02). The test creates 1,000 flights with their seats and measures the time from submitting the search in the browser until the results are displayed.
