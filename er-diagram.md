# ER-диаграмма системы бронирования авиабилетов (3NF)

```mermaid
erDiagram
    flights {
        uuid id PK
        varchar flight_number "NOT NULL"
        char3 origin "NOT NULL, IATA-код"
        char3 destination "NOT NULL, IATA-код"
        timestamptz departure_time "NOT NULL"
        timestamptz arrival_time "NOT NULL"
        int total_seats "NOT NULL, CHECK > 0"
        int available_seats "NOT NULL, CHECK >= 0"
        decimal price "NOT NULL, CHECK > 0"
        flight_status status "NOT NULL, DEFAULT SCHEDULED"
    }

    seat_reservations {
        uuid id PK
        uuid flight_id FK "NOT NULL"
        uuid booking_id UK "NOT NULL, UNIQUE"
        int seat_count "NOT NULL, CHECK > 0"
        reservation_status status "NOT NULL, DEFAULT ACTIVE"
        timestamptz created_at "NOT NULL, DEFAULT now()"
    }

    bookings {
        uuid id PK
        uuid user_id "NOT NULL"
        uuid flight_id "NOT NULL, логическая ссылка"
        varchar passenger_name "NOT NULL"
        varchar passenger_email "NOT NULL"
        int seat_count "NOT NULL, CHECK > 0"
        decimal total_price "NOT NULL, CHECK > 0"
        booking_status status "NOT NULL, DEFAULT CONFIRMED"
        timestamptz created_at "NOT NULL, DEFAULT now()"
    }

    flights ||--o{ seat_reservations : "has"
    bookings ||--o| seat_reservations : "reserves via booking_id"
```

## Базы данных

- **Flight DB** (Flight Service): таблицы `flights`, `seat_reservations`
- **Booking DB** (Booking Service): таблица `bookings`

## Ограничения целостности

- `flights`: UNIQUE(flight_number, CAST(departure_time AS DATE))
- `flights`: CHECK(available_seats >= 0), CHECK(total_seats > 0), CHECK(price > 0)
- `seat_reservations`: CHECK(seat_count > 0), UNIQUE(booking_id)
- `bookings`: CHECK(seat_count > 0), CHECK(total_price > 0)

## Enum-типы

- `flight_status`: SCHEDULED, DEPARTED, CANCELLED, COMPLETED
- `reservation_status`: ACTIVE, RELEASED, EXPIRED
- `booking_status`: CONFIRMED, CANCELLED
