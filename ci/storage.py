"""Storage for users, OTPs and analysis history.

GoogleSheetsStorage uses three worksheets (USERS, OTP_LOG, ANALYSIS_HISTORY) through gspread.
LocalStorage keeps the same tables in a JSON file, so the app can run without Google Sheets
during development and testing.
"""
import json
import os
import threading

TABLES = {
    "USERS": ["user_id", "full_name", "email", "created_at", "last_login"],
    "OTP_LOG": ["otp_id", "email", "otp_hash", "purpose", "created_at", "expires_at", "attempts", "is_used"],
    "ANALYSIS_HISTORY": [
        "analysis_id", "email", "video_id", "video_title", "channel", "published", "thumbnail",
        "views", "likes", "comments", "lvr", "cvr", "n",
        "pos_pct", "neu_pct", "neg_pct", "pos_n", "neu_n", "neg_n",
        "tb_pos_pct", "tb_neu_pct", "tb_neg_pct", "nss", "overall",
        "mean_compound", "mean_polarity", "mean_subjectivity", "mean_hybrid",
        "agreement_pct", "kappa", "kappa_strength", "top_words", "analysed_at",
    ],
}


class BaseStorage:
    def all(self, table):  # pragma: no cover - interface
        raise NotImplementedError

    def append(self, table, row: dict):  # pragma: no cover
        raise NotImplementedError

    def update(self, table, key_col, key, changes: dict):  # pragma: no cover
        raise NotImplementedError

    # ---- helpers shared by both back ends ----
    def find(self, table, **match):
        return [r for r in self.all(table) if all(str(r.get(k, "")) == str(v) for k, v in match.items())]

    def get_user(self, email):
        rows = self.find("USERS", email=email.lower())
        return rows[0] if rows else None

    def history(self, email):
        rows = self.find("ANALYSIS_HISTORY", email=email.lower())
        return sorted(rows, key=lambda r: r.get("analysed_at", ""), reverse=True)

    def get_analysis(self, email, analysis_id):
        rows = self.find("ANALYSIS_HISTORY", email=email.lower(), analysis_id=analysis_id)
        return rows[0] if rows else None


class LocalStorage(BaseStorage):
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not os.path.exists(path):
            self._save({t: [] for t in TABLES})

    def _load(self):
        with open(self.path, encoding="utf-8") as f:
            return json.load(f)

    def _save(self, data):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, self.path)

    def all(self, table):
        with self.lock:
            return list(self._load()[table])

    def append(self, table, row):
        with self.lock:
            data = self._load()
            data[table].append({c: row.get(c, "") for c in TABLES[table]})
            self._save(data)

    def update(self, table, key_col, key, changes):
        with self.lock:
            data = self._load()
            for r in data[table]:
                if str(r.get(key_col)) == str(key):
                    r.update(changes)
            self._save(data)


class GoogleSheetsStorage(BaseStorage):
    def __init__(self, sheet_id, credentials):
        import gspread
        from google.oauth2.service_account import Credentials

        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        if credentials.strip().startswith("{"):
            creds = Credentials.from_service_account_info(json.loads(credentials), scopes=scopes)
        else:
            creds = Credentials.from_service_account_file(credentials, scopes=scopes)
        self.book = gspread.authorize(creds).open_by_key(sheet_id)
        self.sheets = {}
        existing = {ws.title: ws for ws in self.book.worksheets()}
        for name, cols in TABLES.items():
            ws = existing.get(name) or self.book.add_worksheet(title=name, rows=1000, cols=len(cols))
            if ws.row_values(1) != cols:
                ws.update(range_name="A1", values=[cols])
            self.sheets[name] = ws

    def all(self, table):
        return self.sheets[table].get_all_records(expected_headers=TABLES[table], numericise_ignore=["all"])

    def append(self, table, row):
        self.sheets[table].append_row([row.get(c, "") for c in TABLES[table]], value_input_option="RAW")

    def update(self, table, key_col, key, changes):
        ws = self.sheets[table]
        cols = TABLES[table]
        cell = ws.find(str(key), in_column=cols.index(key_col) + 1)
        if cell is None:
            return
        for col, val in changes.items():
            ws.update_cell(cell.row, cols.index(col) + 1, val)


def make_storage(config, instance_path):
    if config.get("GOOGLE_SHEET_ID"):
        return GoogleSheetsStorage(config["GOOGLE_SHEET_ID"], config["GOOGLE_CREDENTIALS"])
    return LocalStorage(os.path.join(instance_path, "local_db.json"))
