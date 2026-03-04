import sqlite3


def get_connection(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    _ensure_schema(conn)
    return conn


def _ensure_schema(conn: sqlite3.Connection):
    conn.execute('''
        CREATE TABLE IF NOT EXISTS processed_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_hash TEXT UNIQUE NOT NULL,
            filename TEXT NOT NULL,
            instagram_id TEXT,
            status TEXT DEFAULT 'downloaded',
            transcription TEXT,
            analysis_json TEXT,
            note_path TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()


def file_exists(conn: sqlite3.Connection, file_hash: str) -> bool:
    cur = conn.execute(
        'SELECT 1 FROM processed_files WHERE file_hash = ?',
        (file_hash,)
    )
    return cur.fetchone() is not None


def get_file_status(conn: sqlite3.Connection, file_hash: str) -> str | None:
    cur = conn.execute(
        'SELECT status FROM processed_files WHERE file_hash = ?',
        (file_hash,)
    )
    row = cur.fetchone()
    return row['status'] if row else None


def insert_file(conn: sqlite3.Connection, file_hash: str, filename: str, instagram_id: str = None):
    conn.execute(
        '''INSERT OR IGNORE INTO processed_files (file_hash, filename, instagram_id)
           VALUES (?, ?, ?)''',
        (file_hash, filename, instagram_id)
    )
    conn.commit()


def update_status(conn: sqlite3.Connection, file_hash: str, status: str, **kwargs):
    """Update file status and optional fields (transcription, analysis_json, note_path)."""
    sets = ['status = ?', 'updated_at = CURRENT_TIMESTAMP']
    params = [status]

    for field in ('transcription', 'analysis_json', 'note_path'):
        if field in kwargs:
            sets.append(f'{field} = ?')
            params.append(kwargs[field])

    params.append(file_hash)
    conn.execute(
        f'UPDATE processed_files SET {", ".join(sets)} WHERE file_hash = ?',
        params
    )
    conn.commit()


def get_pending_files(conn: sqlite3.Connection, target_status: str = 'downloaded') -> list[dict]:
    """Get files that still need processing (at a given status stage)."""
    cur = conn.execute(
        'SELECT * FROM processed_files WHERE status = ?',
        (target_status,)
    )
    return [dict(row) for row in cur.fetchall()]
