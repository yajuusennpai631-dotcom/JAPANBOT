from pathlib import Path

import aiosqlite


SCHEMA_VERSION = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS citizens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discord_user_id TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'suspended', 'withdrawn')),
    registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS parties (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    abbreviation TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    founded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'dissolved'))
);

CREATE TABLE IF NOT EXISTS party_memberships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    party_id INTEGER NOT NULL REFERENCES parties(id),
    citizen_id INTEGER NOT NULL REFERENCES citizens(id),
    role TEXT NOT NULL DEFAULT 'member',
    joined_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    left_at TEXT,
    CHECK (left_at IS NULL OR left_at >= joined_at)
);

CREATE TABLE IF NOT EXISTS chambers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    chamber_type TEXT NOT NULL UNIQUE
        CHECK (chamber_type IN ('lower', 'upper')),
    seat_count INTEGER NOT NULL CHECK (seat_count > 0),
    term_months INTEGER NOT NULL CHECK (term_months > 0)
);

CREATE TABLE IF NOT EXISTS legislators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    citizen_id INTEGER NOT NULL REFERENCES citizens(id),
    chamber_id INTEGER NOT NULL REFERENCES chambers(id),
    party_id INTEGER REFERENCES parties(id),
    constituency TEXT,
    term_start TEXT NOT NULL,
    term_end TEXT,
    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'resigned', 'expired', 'removed')),
    CHECK (term_end IS NULL OR term_end >= term_start)
);

CREATE TABLE IF NOT EXISTS elections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chamber_id INTEGER NOT NULL REFERENCES chambers(id),
    title TEXT NOT NULL,
    election_type TEXT NOT NULL
        CHECK (election_type IN ('general', 'by_election', 'regular')),
    starts_at TEXT NOT NULL,
    ends_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'scheduled'
        CHECK (status IN ('scheduled', 'open', 'closed', 'counted', 'cancelled')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (ends_at > starts_at)
);

CREATE TABLE IF NOT EXISTS candidacies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    election_id INTEGER NOT NULL REFERENCES elections(id),
    citizen_id INTEGER NOT NULL REFERENCES citizens(id),
    party_id INTEGER REFERENCES parties(id),
    constituency TEXT,
    approved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (election_id, citizen_id)
);

CREATE TABLE IF NOT EXISTS election_ballots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    election_id INTEGER NOT NULL REFERENCES elections(id),
    voter_citizen_id INTEGER NOT NULL REFERENCES citizens(id),
    candidacy_id INTEGER NOT NULL REFERENCES candidacies(id),
    cast_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (election_id, voter_citizen_id)
);

CREATE TABLE IF NOT EXISTS bills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_number TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL,
    proposer_legislator_id INTEGER NOT NULL REFERENCES legislators(id),
    introduced_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'introduced'
        CHECK (status IN ('draft', 'introduced', 'committee', 'plenary',
                          'passed', 'rejected', 'withdrawn', 'promulgated')),
    current_chamber_id INTEGER REFERENCES chambers(id)
);

CREATE TABLE IF NOT EXISTS committees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chamber_id INTEGER NOT NULL REFERENCES chambers(id),
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    UNIQUE (chamber_id, name)
);

CREATE TABLE IF NOT EXISTS committee_members (
    committee_id INTEGER NOT NULL REFERENCES committees(id),
    legislator_id INTEGER NOT NULL REFERENCES legislators(id),
    role TEXT NOT NULL DEFAULT 'member',
    PRIMARY KEY (committee_id, legislator_id)
);

CREATE TABLE IF NOT EXISTS bill_votes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_id INTEGER NOT NULL REFERENCES bills(id),
    legislator_id INTEGER NOT NULL REFERENCES legislators(id),
    chamber_id INTEGER NOT NULL REFERENCES chambers(id),
    vote TEXT NOT NULL CHECK (vote IN ('for', 'against', 'abstain')),
    cast_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (bill_id, legislator_id)
);

CREATE TABLE IF NOT EXISTS cabinets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    prime_minister_legislator_id INTEGER NOT NULL REFERENCES legislators(id),
    formed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    dissolved_at TEXT,
    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'dissolved')),
    CHECK (dissolved_at IS NULL OR dissolved_at >= formed_at)
);

CREATE TABLE IF NOT EXISTS ministers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cabinet_id INTEGER NOT NULL REFERENCES cabinets(id),
    legislator_id INTEGER NOT NULL REFERENCES legislators(id),
    portfolio TEXT NOT NULL,
    appointed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    dismissed_at TEXT,
    UNIQUE (cabinet_id, portfolio),
    CHECK (dismissed_at IS NULL OR dismissed_at >= appointed_at)
);

CREATE TABLE IF NOT EXISTS court_cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_number TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    court_level TEXT NOT NULL
        CHECK (court_level IN ('supreme', 'high', 'district', 'summary')),
    filed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'filed'
        CHECK (status IN ('filed', 'hearing', 'deliberation', 'decided', 'dismissed')),
    decision TEXT,
    decided_at TEXT
);

CREATE TABLE IF NOT EXISTS case_judges (
    case_id INTEGER NOT NULL REFERENCES court_cases(id),
    citizen_id INTEGER NOT NULL REFERENCES citizens(id),
    role TEXT NOT NULL DEFAULT 'judge',
    PRIMARY KEY (case_id, citizen_id)
);

CREATE TABLE IF NOT EXISTS local_governments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    government_type TEXT NOT NULL
        CHECK (government_type IN ('prefecture', 'municipality')),
    parent_id INTEGER REFERENCES local_governments(id),
    governor_citizen_id INTEGER REFERENCES citizens(id),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_citizen_id INTEGER REFERENCES citizens(id),
    actor_discord_user_id TEXT,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT,
    details TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_party_memberships_active_citizen
    ON party_memberships(citizen_id) WHERE left_at IS NULL;
CREATE INDEX IF NOT EXISTS idx_party_memberships_party_active
    ON party_memberships(party_id, left_at);

CREATE INDEX IF NOT EXISTS idx_legislators_chamber_status
    ON legislators(chamber_id, status);
CREATE INDEX IF NOT EXISTS idx_elections_status_dates
    ON elections(status, starts_at, ends_at);
CREATE INDEX IF NOT EXISTS idx_ballots_election
    ON election_ballots(election_id);
CREATE INDEX IF NOT EXISTS idx_bills_status
    ON bills(status);
CREATE INDEX IF NOT EXISTS idx_bill_votes_bill
    ON bill_votes(bill_id);
CREATE INDEX IF NOT EXISTS idx_court_cases_status
    ON court_cases(status);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created
    ON audit_logs(created_at);

CREATE TRIGGER IF NOT EXISTS prevent_audit_log_update
BEFORE UPDATE ON audit_logs
BEGIN
    SELECT RAISE(ABORT, 'audit logs are immutable');
END;

CREATE TRIGGER IF NOT EXISTS prevent_audit_log_delete
BEFORE DELETE ON audit_logs
BEGIN
    SELECT RAISE(ABORT, 'audit logs are immutable');
END;

CREATE TRIGGER IF NOT EXISTS prevent_ballot_update
BEFORE UPDATE ON election_ballots
BEGIN
    SELECT RAISE(ABORT, 'election ballots are immutable');
END;

CREATE TRIGGER IF NOT EXISTS prevent_ballot_delete
BEFORE DELETE ON election_ballots
BEGIN
    SELECT RAISE(ABORT, 'election ballots are immutable');
END;
"""


async def initialize_database(database_path: str) -> aiosqlite.Connection:
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = await aiosqlite.connect(path)
    connection.row_factory = aiosqlite.Row
    await connection.execute("PRAGMA journal_mode=WAL")
    await connection.execute("PRAGMA foreign_keys=ON")
    await connection.execute("PRAGMA busy_timeout=5000")

    try:
        await connection.executescript(SCHEMA)
        async with connection.execute(
            "SELECT 1 FROM schema_migrations WHERE version = ?",
            (SCHEMA_VERSION,),
        ) as cursor:
            migration_applied = await cursor.fetchone()

        if migration_applied is None:
            await connection.executemany(
                """
                INSERT OR IGNORE INTO chambers (name, chamber_type, seat_count, term_months)
                VALUES (?, ?, ?, ?)
                """,
                [
                    ("衆議院", "lower", 465, 48),
                    ("参議院", "upper", 248, 72),
                ],
            )
            await connection.execute(
                "INSERT INTO schema_migrations (version) VALUES (?)",
                (SCHEMA_VERSION,),
            )

        await connection.commit()
    except Exception:
        await connection.rollback()
        await connection.close()
        raise

    return connection
