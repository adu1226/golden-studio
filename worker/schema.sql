CREATE TABLE IF NOT EXISTS bookings (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  email TEXT NOT NULL,
  phone TEXT NOT NULL,
  address TEXT NOT NULL,
  event TEXT NOT NULL,
  date TEXT NOT NULL,
  message TEXT DEFAULT '',
  package TEXT DEFAULT 'Essential',
  payment_status TEXT DEFAULT 'pending',
  created_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'waiting'
);
