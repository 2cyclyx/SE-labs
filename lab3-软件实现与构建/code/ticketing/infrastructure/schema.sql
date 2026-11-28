-- 活动票务与报名系统 —— SQLite 数据库结构
-- 与实验二类图的对应关系见 README；时间统一以本地时间的 ISO-8601 文本存储。

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS organizations (
    org_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL,
    qualification   TEXT    NOT NULL DEFAULT '',
    status          TEXT    NOT NULL DEFAULT 'ACTIVE'
);

CREATE TABLE IF NOT EXISTS users (
    user_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    phone           TEXT    NOT NULL UNIQUE,
    password_hash   TEXT    NOT NULL,
    name            TEXT    NOT NULL,
    role            TEXT    NOT NULL
                    CHECK (role IN ('PARTICIPANT', 'ORGANIZER', 'VERIFIER', 'ADMIN')),
    org_id          INTEGER REFERENCES organizations(org_id),
    status          TEXT    NOT NULL DEFAULT 'ACTIVE',
    fail_count      INTEGER NOT NULL DEFAULT 0,
    locked_until    TEXT
);

CREATE TABLE IF NOT EXISTS activities (
    activity_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    org_id          INTEGER NOT NULL REFERENCES organizations(org_id),
    title           TEXT    NOT NULL,
    description     TEXT    NOT NULL DEFAULT '',
    cover           TEXT    NOT NULL DEFAULT '',
    status          TEXT    NOT NULL
                    CHECK (status IN ('DRAFT', 'PENDING', 'PUBLISHED', 'FINISHED', 'CANCELLED')),
    reject_reason   TEXT    NOT NULL DEFAULT '',
    owner_id        INTEGER NOT NULL REFERENCES users(user_id),
    created_at      TEXT    NOT NULL,
    updated_at      TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_activities_status ON activities(status);

CREATE TABLE IF NOT EXISTS sessions (
    session_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    activity_id     INTEGER NOT NULL REFERENCES activities(activity_id) ON DELETE CASCADE,
    start_time      TEXT    NOT NULL,
    end_time        TEXT    NOT NULL,
    venue           TEXT    NOT NULL,
    capacity        INTEGER NOT NULL CHECK (capacity > 0),
    reg_start_time  TEXT    NOT NULL,
    reg_deadline    TEXT    NOT NULL,
    status          TEXT    NOT NULL
                    CHECK (status IN ('NOT_STARTED', 'REGISTERING', 'REG_CLOSED',
                                      'ONGOING', 'FINISHED', 'CANCELLED'))
);

CREATE INDEX IF NOT EXISTS ix_sessions_activity ON sessions(activity_id);

CREATE TABLE IF NOT EXISTS ticket_types (
    ticket_type_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      INTEGER NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    name            TEXT    NOT NULL,
    price_cents     INTEGER NOT NULL DEFAULT 0 CHECK (price_cents >= 0),
    quota           INTEGER NOT NULL CHECK (quota > 0),
    required_fields TEXT    NOT NULL DEFAULT '',
    status          TEXT    NOT NULL DEFAULT 'ON_SALE'
                    CHECK (status IN ('NOT_ON_SALE', 'ON_SALE', 'SOLD_OUT', 'SUSPENDED')),
    UNIQUE (session_id, name)
);

CREATE TABLE IF NOT EXISTS registrations (
    reg_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(user_id),
    session_id      INTEGER NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    ticket_type_id  INTEGER NOT NULL REFERENCES ticket_types(ticket_type_id),
    status          TEXT    NOT NULL
                    CHECK (status IN ('CONFIRMED', 'CHECKED_IN', 'CANCELLED', 'ABSENT', 'EXPIRED')),
    created_at      TEXT    NOT NULL,
    checked_in_at   TEXT,
    checked_in_by   INTEGER REFERENCES users(user_id),
    cancelled_at    TEXT,
    request_no      TEXT    NOT NULL UNIQUE
);

-- 同一用户在同一场次只能有一条有效报名
CREATE UNIQUE INDEX IF NOT EXISTS ux_registration_active
    ON registrations(user_id, session_id)
    WHERE status IN ('CONFIRMED', 'CHECKED_IN');

CREATE INDEX IF NOT EXISTS ix_registrations_session ON registrations(session_id, status);

CREATE TABLE IF NOT EXISTS waitlist_entries (
    wait_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(user_id),
    session_id      INTEGER NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    ticket_type_id  INTEGER NOT NULL REFERENCES ticket_types(ticket_type_id),
    queue_no        INTEGER NOT NULL,
    status          TEXT    NOT NULL
                    CHECK (status IN ('WAITING', 'PROMOTED', 'EXPIRED', 'CANCELLED')),
    notified_at     TEXT,
    confirm_deadline TEXT,
    created_at      TEXT    NOT NULL,
    UNIQUE (session_id, queue_no)
);

-- 同一用户在同一场次只能有一条有效候补
CREATE UNIQUE INDEX IF NOT EXISTS ux_waitlist_active
    ON waitlist_entries(user_id, session_id)
    WHERE status = 'WAITING';

CREATE TABLE IF NOT EXISTS session_verifiers (
    verifier_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(user_id),
    session_id      INTEGER NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    invite_token    TEXT    NOT NULL,
    status          TEXT    NOT NULL
                    CHECK (status IN ('INVITED', 'ACTIVE', 'EXPIRED')),
    expire_at       TEXT    NOT NULL,
    UNIQUE (session_id, user_id)
);

CREATE TABLE IF NOT EXISTS notifications (
    notify_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(user_id),
    type            TEXT    NOT NULL,
    target_id       INTEGER,
    channel         TEXT    NOT NULL DEFAULT 'INBOX',
    status          TEXT    NOT NULL DEFAULT 'PENDING',
    sent_at         TEXT,
    created_at      TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_notifications_user ON notifications(user_id, status);

CREATE TABLE IF NOT EXISTS operation_logs (
    log_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    operator_id     INTEGER REFERENCES users(user_id),
    action          TEXT    NOT NULL,
    target_type     TEXT    NOT NULL,
    target_id       INTEGER,
    result          TEXT    NOT NULL DEFAULT 'SUCCESS',
    created_at      TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_logs_created ON operation_logs(created_at);
