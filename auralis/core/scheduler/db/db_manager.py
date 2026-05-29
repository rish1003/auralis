from pathlib import Path
import sqlite3


class DBManager:
    def __init__(self, path="auralis.db"):
        self.base_dir = Path(__file__).resolve().parents[3]
        db_path = Path(path)
        if not db_path.is_absolute():
            db_path = self.base_dir / db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path))
        self.conn.row_factory = sqlite3.Row
        self._load_schema()

    def _load_schema(self):
        schema_path = Path(__file__).resolve().with_name("schema.sql")
        with schema_path.open("r", encoding="utf-8") as f:
            schema = f.read()
            cur = self.conn.cursor()
            cur.executescript(schema)
            self.conn.commit()

    def get_connection(self):
        return self.conn

    def close(self):
        if self.conn:
            self.conn.close()
