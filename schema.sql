-- =============================================================================
-- Personalized Travel Itinerary & Real-Time Trip Disruption Management System
-- PostgreSQL & SQLite compatible relational schema
-- =============================================================================

CREATE TABLE IF NOT EXISTS traveller (
    traveller_id INTEGER PRIMARY KEY AUTOINCREMENT,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    phone VARCHAR(40),
    role VARCHAR(20) NOT NULL DEFAULT 'TRAVELLER' CHECK (role IN ('TRAVELLER', 'ADMIN')),
    budget_min NUMERIC(12, 2) DEFAULT 500.00,
    budget_max NUMERIC(12, 2) DEFAULT 5000.00,
    travel_style VARCHAR(60) DEFAULT 'BALANCED',
    food_preferences VARCHAR(255) DEFAULT 'NONE',
    accessibility_needs VARCHAR(255) DEFAULT 'NONE',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS destination (
    destination_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(150) NOT NULL,
    city VARCHAR(120) NOT NULL,
    country VARCHAR(120) NOT NULL,
    region VARCHAR(100),
    best_season VARCHAR(60) NOT NULL,
    avg_daily_budget NUMERIC(10, 2) NOT NULL CHECK (avg_daily_budget >= 0),
    interests VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    sample_hotels TEXT,
    transport_options TEXT,
    image_url VARCHAR(500),
    latitude NUMERIC(9, 6),
    longitude NUMERIC(9, 6)
);
CREATE INDEX IF NOT EXISTS idx_destination_city_country ON destination (city, country);

CREATE TABLE IF NOT EXISTS attraction (
    attraction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    destination_id INTEGER NOT NULL REFERENCES destination (destination_id) ON DELETE CASCADE,
    name VARCHAR(150) NOT NULL,
    category VARCHAR(80) NOT NULL,
    estimated_cost NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    duration_hours NUMERIC(4, 2) NOT NULL DEFAULT 2.00,
    description TEXT
);
CREATE INDEX IF NOT EXISTS idx_attraction_destination ON attraction (destination_id);

CREATE TABLE IF NOT EXISTS trip (
    trip_id INTEGER PRIMARY KEY AUTOINCREMENT,
    traveller_id INTEGER NOT NULL REFERENCES traveller (traveller_id) ON DELETE CASCADE,
    destination_id INTEGER NOT NULL REFERENCES destination (destination_id),
    title VARCHAR(200) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    budget NUMERIC(12, 2) NOT NULL CHECK (budget >= 0),
    status VARCHAR(20) NOT NULL DEFAULT 'PLANNED' CHECK (status IN ('PLANNED', 'ACTIVE', 'COMPLETED', 'CANCELLED')),
    notes TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (end_date >= start_date)
);
CREATE INDEX IF NOT EXISTS idx_trip_traveller ON trip (traveller_id);
CREATE INDEX IF NOT EXISTS idx_trip_dates ON trip (start_date, end_date);
CREATE INDEX IF NOT EXISTS idx_trip_status ON trip (status);

CREATE TABLE IF NOT EXISTS itinerary (
    itinerary_id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL UNIQUE REFERENCES trip (trip_id) ON DELETE CASCADE,
    completeness_pct NUMERIC(5, 2) NOT NULL DEFAULT 0.00,
    is_consistent BOOLEAN NOT NULL DEFAULT TRUE,
    last_validated_at TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_itinerary_trip ON itinerary (trip_id);

CREATE TABLE IF NOT EXISTS itinerary_item (
    item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    itinerary_id INTEGER NOT NULL REFERENCES itinerary (itinerary_id) ON DELETE CASCADE,
    trip_id INTEGER NOT NULL REFERENCES trip (trip_id) ON DELETE CASCADE,
    item_type VARCHAR(20) NOT NULL CHECK (item_type IN ('FLIGHT', 'HOTEL', 'ACTIVITY', 'TRANSFER')),
    title VARCHAR(200) NOT NULL,
    location VARCHAR(150) NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    day_number INTEGER NOT NULL CHECK (day_number >= 1),
    estimated_cost NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    notes TEXT,
    CHECK (end_time > start_time)
);
CREATE INDEX IF NOT EXISTS idx_item_itinerary ON itinerary_item (itinerary_id);
CREATE INDEX IF NOT EXISTS idx_item_trip_time ON itinerary_item (trip_id, start_time, end_time);

CREATE TABLE IF NOT EXISTS cancellation_policy (
    policy_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(120) NOT NULL,
    booking_type VARCHAR(20) NOT NULL CHECK (booking_type IN ('FLIGHT', 'HOTEL', 'ACTIVITY')),
    full_refund_hours_before INTEGER NOT NULL DEFAULT 48,
    partial_refund_pct NUMERIC(5, 2) NOT NULL DEFAULT 50.00,
    partial_window_hours INTEGER NOT NULL DEFAULT 48,
    description TEXT
);

CREATE TABLE IF NOT EXISTS booking (
    booking_id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL REFERENCES trip (trip_id) ON DELETE CASCADE,
    traveller_id INTEGER NOT NULL REFERENCES traveller (traveller_id) ON DELETE CASCADE,
    policy_id INTEGER REFERENCES cancellation_policy (policy_id),
    booking_type VARCHAR(20) NOT NULL CHECK (booking_type IN ('FLIGHT', 'HOTEL', 'ACTIVITY')),
    provider_name VARCHAR(100) NOT NULL,
    provider_reference VARCHAR(100) NOT NULL,
    provider_confirmed_snapshot TEXT,
    title VARCHAR(200) NOT NULL,
    location VARCHAR(150) NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    currency VARCHAR(10) NOT NULL DEFAULT 'USD',
    booking_status VARCHAR(20) NOT NULL DEFAULT 'DRAFT' CHECK (
        booking_status IN ('DRAFT', 'PENDING', 'CONFIRMED', 'MODIFIED', 'FAILED', 'CANCELLED', 'DISRUPTED', 'REBOOKED', 'COMPLETED')
    ),
    cancellation_deadline TIMESTAMP NOT NULL,
    replaced_by_booking_id INTEGER REFERENCES booking (booking_id),
    -- Polymorphic type-specific attributes (Single Table Inheritance)
    flight_number VARCHAR(30),
    origin_airport VARCHAR(20),
    destination_airport VARCHAR(20),
    seat_class VARCHAR(30),
    hotel_name VARCHAR(150),
    room_type VARCHAR(80),
    check_in_date DATE,
    check_out_date DATE,
    activity_name VARCHAR(150),
    venue VARCHAR(150),
    participants INTEGER DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (end_time >= start_time)
);
CREATE INDEX IF NOT EXISTS idx_booking_trip ON booking (trip_id);
CREATE INDEX IF NOT EXISTS idx_booking_traveller ON booking (traveller_id);
CREATE INDEX IF NOT EXISTS idx_booking_status ON booking (booking_status);
CREATE INDEX IF NOT EXISTS idx_booking_dates ON booking (start_time, end_time);

CREATE TABLE IF NOT EXISTS booking_status_history (
    history_id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id INTEGER NOT NULL REFERENCES booking (booking_id) ON DELETE CASCADE,
    from_status VARCHAR(20),
    to_status VARCHAR(20) NOT NULL,
    reason VARCHAR(255),
    changed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_history_booking ON booking_status_history (booking_id);

CREATE TABLE IF NOT EXISTS payment (
    payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id INTEGER NOT NULL REFERENCES booking (booking_id) ON DELETE CASCADE,
    amount NUMERIC(12, 2) NOT NULL,
    refund_amount NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    payment_method VARCHAR(50) NOT NULL DEFAULT 'CARD_SIMULATED',
    payment_status VARCHAR(30) NOT NULL DEFAULT 'PAID' CHECK (payment_status IN ('PENDING', 'PAID', 'REFUNDED', 'PARTIALLY_REFUNDED', 'FAILED')),
    transaction_ref VARCHAR(100) NOT NULL,
    paid_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_payment_booking ON payment (booking_id);

CREATE TABLE IF NOT EXISTS disruption (
    disruption_id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL REFERENCES trip (trip_id) ON DELETE CASCADE,
    booking_id INTEGER NOT NULL REFERENCES booking (booking_id) ON DELETE CASCADE,
    disruption_type VARCHAR(30) NOT NULL CHECK (disruption_type IN ('FLIGHT_DELAY', 'FLIGHT_CANCELLED', 'HOTEL_UNAVAILABLE')),
    delay_minutes INTEGER NOT NULL DEFAULT 0 CHECK (delay_minutes >= 0),
    severity VARCHAR(20) NOT NULL DEFAULT 'MEDIUM' CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    description TEXT NOT NULL,
    source VARCHAR(50) NOT NULL DEFAULT 'POLL_FEED',
    is_resolved BOOLEAN NOT NULL DEFAULT FALSE,
    detected_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_disruption_trip ON disruption (trip_id);
CREATE INDEX IF NOT EXISTS idx_disruption_booking ON disruption (booking_id);
CREATE INDEX IF NOT EXISTS idx_disruption_resolved ON disruption (is_resolved);

CREATE TABLE IF NOT EXISTS notification (
    notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
    traveller_id INTEGER NOT NULL REFERENCES traveller (traveller_id) ON DELETE CASCADE,
    disruption_id INTEGER REFERENCES disruption (disruption_id) ON DELETE SET NULL,
    channel VARCHAR(20) NOT NULL CHECK (channel IN ('IN_APP', 'EMAIL', 'SMS')),
    subject VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    delivery_status VARCHAR(20) NOT NULL DEFAULT 'SENT' CHECK (delivery_status IN ('SENT', 'DELIVERED', 'FAILED')),
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at TIMESTAMP,
    delivered_at TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_notification_traveller ON notification (traveller_id);
CREATE INDEX IF NOT EXISTS idx_notification_status ON notification (delivery_status);

CREATE TABLE IF NOT EXISTS rebooking_request (
    rebooking_id INTEGER PRIMARY KEY AUTOINCREMENT,
    disruption_id INTEGER NOT NULL REFERENCES disruption (disruption_id) ON DELETE CASCADE,
    booking_id INTEGER NOT NULL REFERENCES booking (booking_id) ON DELETE CASCADE,
    traveller_id INTEGER NOT NULL REFERENCES traveller (traveller_id) ON DELETE CASCADE,
    strategy_used VARCHAR(40) NOT NULL DEFAULT 'CHEAPEST',
    rebooking_status VARCHAR(20) NOT NULL DEFAULT 'REQUESTED' CHECK (
        rebooking_status IN ('REQUESTED', 'OPTIONS_OFFERED', 'ACCEPTED', 'CONFIRMED', 'FAILED')
    ),
    offered_options_json TEXT,
    selected_option_json TEXT,
    new_booking_id INTEGER REFERENCES booking (booking_id),
    steps_taken INTEGER NOT NULL DEFAULT 1,
    requested_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_rebooking_disruption ON rebooking_request (disruption_id);
CREATE INDEX IF NOT EXISTS idx_rebooking_status ON rebooking_request (rebooking_status);

CREATE TABLE IF NOT EXISTS expense (
    expense_id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL REFERENCES trip (trip_id) ON DELETE CASCADE,
    traveller_id INTEGER NOT NULL REFERENCES traveller (traveller_id) ON DELETE CASCADE,
    category VARCHAR(40) NOT NULL CHECK (category IN ('FLIGHT', 'HOTEL', 'FOOD', 'ACTIVITY', 'TRANSFER', 'OTHER')),
    description VARCHAR(255) NOT NULL,
    planned_amount NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    actual_amount NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    expense_date DATE NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_expense_trip ON expense (trip_id);

CREATE TABLE IF NOT EXISTS change_request_log (
    change_id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL REFERENCES trip (trip_id) ON DELETE CASCADE,
    booking_id INTEGER REFERENCES booking (booking_id) ON DELETE SET NULL,
    change_type VARCHAR(50) NOT NULL,
    success BOOLEAN NOT NULL,
    message VARCHAR(255),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_change_log_trip ON change_request_log (trip_id);

CREATE TABLE IF NOT EXISTS health_check_log (
    check_id INTEGER PRIMARY KEY AUTOINCREMENT,
    status VARCHAR(20) NOT NULL CHECK (status IN ('UP', 'DOWN')),
    response_time_ms NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    checked_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_health_checked_at ON health_check_log (checked_at);
