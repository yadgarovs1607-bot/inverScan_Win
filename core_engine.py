import atexit
import csv
import gzip
import io
import json
import os
import re
import sqlite3
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import openpyxl
import requests

_HTTP = requests.Session()

try:
    from python_calamine import CalamineWorkbook
    HAS_CALAMINE = True
except ImportError:
    HAS_CALAMINE = False


IS_FROZEN = getattr(sys, "frozen", False)
if IS_FROZEN:
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    EXE_DIR = Path(sys.executable).resolve().parent
    if os.name == "nt":
        DATA_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "InverScan"
    else:
        DATA_DIR = Path.home() / ".inverscan"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
else:
    BUNDLE_DIR = Path(__file__).resolve().parent
    EXE_DIR = BUNDLE_DIR
    DATA_DIR = BUNDLE_DIR

DB_PATH = DATA_DIR / "scanner_local.db"
EXPORTS_DIR = DATA_DIR / "exports"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)


def _resolve_config_path() -> Path:
    for cand in (DATA_DIR / "config.json", EXE_DIR / "config.json", BUNDLE_DIR / "config.json"):
        if cand.exists():
            return cand
    return BUNDLE_DIR / "config.json"


CONFIG_PATH = _resolve_config_path()


def load_config() -> dict:
    p = _resolve_config_path()
    if p.exists():
        cfg = json.loads(p.read_text(encoding="utf-8"))
    else:
        cfg = {
            "branches": [f"S{i:02d}" for i in range(1, 22)],
            "cloud_upload_url": "https://inverscan-bot.onrender.com/api/upload",
            "upload_secret": "INVER_SECRET_2026",
            "max_single_qty": 9999,
            "min_barcode_len": 4,
            "max_barcode_len": 18,
        }
    if int(cfg.get("max_single_qty") or 0) <= 5000:
        cfg["max_single_qty"] = 9999
    return cfg


def load_ui_prefs() -> dict:
    p = DATA_DIR / "ui_prefs.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"dark_mode": False}


def save_ui_prefs(prefs: dict) -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        (DATA_DIR / "ui_prefs.json").write_text(
            json.dumps(prefs, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception:
        pass


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def _safe_add_column(conn: sqlite3.Connection, table: str, col_def: str) -> None:
    try:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_def}")
    except sqlite3.OperationalError:
        pass


def init_db() -> None:
    conn = get_db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS products (
            barcode TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            article TEXT DEFAULT '',
            department TEXT DEFAULT '',
            purchase_group TEXT DEFAULT '',
            category TEXT DEFAULT '',
            product_type TEXT DEFAULT '',
            lsp REAL DEFAULT 0,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_products_article ON products(article);

        CREATE TABLE IF NOT EXISTS sessions (
            session_id TEXT PRIMARY KEY,
            branch TEXT NOT NULL,
            scan_date TEXT NOT NULL,
            employee TEXT NOT NULL,
            shelf TEXT NOT NULL,
            zone TEXT DEFAULT 'ZAL',
            loc_prefix TEXT DEFAULT 'A',
            loc_num INTEGER DEFAULT 1,
            target_dept TEXT DEFAULT 'Все отделы',
            created_at TEXT NOT NULL,
            status TEXT DEFAULT 'active'
        );

        CREATE TABLE IF NOT EXISTS scan_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            location TEXT DEFAULT '',
            barcode TEXT NOT NULL,
            quantity REAL NOT NULL DEFAULT 1,
            is_known INTEGER NOT NULL DEFAULT 1,
            product_name TEXT DEFAULT '',
            article TEXT DEFAULT '',
            department TEXT DEFAULT '',
            product_type TEXT DEFAULT '',
            lsp REAL DEFAULT 0,
            scanned_at TEXT NOT NULL,
            FOREIGN KEY(session_id) REFERENCES sessions(session_id)
        );
        CREATE INDEX IF NOT EXISTS idx_scan_session ON scan_items(session_id);
        CREATE INDEX IF NOT EXISTS idx_scan_barcode ON scan_items(barcode);

        CREATE TABLE IF NOT EXISTS app_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """
    )
    _safe_add_column(conn, "sessions", "zone TEXT DEFAULT 'ZAL'")
    _safe_add_column(conn, "sessions", "loc_prefix TEXT DEFAULT 'A'")
    _safe_add_column(conn, "sessions", "loc_num INTEGER DEFAULT 1")
    _safe_add_column(conn, "sessions", "target_dept TEXT DEFAULT 'Все отделы'")
    _safe_add_column(conn, "scan_items", "location TEXT DEFAULT ''")
    conn.commit()
    conn.close()


def clean_barcode(raw) -> str:
    if raw is None:
        return ""
    text = str(raw).strip()
    if re.fullmatch(r"\d+\.0+", text):
        text = text.split(".")[0]
    return re.sub(r"\s+", "", text)


_RU_TO_EN_TABLE = str.maketrans(
    "йцукенгшщзхъфывапролджэячсмитьбюЙЦУКЕНГШЩЗХЪФЫВАПРОЛДЖЭЯЧСМИТЬБЮёЁ",
    "qwertyuiop[]asdfghjkl;'zxcvbnm,.QWERTYUIOP{}ASDFGHJKL:\"ZXCVBNM<>`~",
)


def normalize_scanner_layout(raw: str) -> str:
    """Автоматически исправляет код со сканера при включённой русской раскладке (RU -> EN)."""
    text = re.sub(r"\s+", "", str(raw or "")).strip()
    if not text:
        return ""
    if re.search(r"[А-Яа-яЁё]", text):
        return text.translate(_RU_TO_EN_TABLE)
    return text


def parse_pack_qr_candidates(raw: str) -> List[str]:
    """
    Парсит QR-код упаковки: L<артикул>801..802..803...
    Автоматически исправляет русскую раскладку (например ДС14908ЬС001801 -> LC14908MC001801).
    Примеры:
      LC14908MC001801 -> ['C14908MC001', 'C14908MC001801']
      L00014802       -> ['00014', '00014802']
    """
    raw_clean = re.sub(r"\s+", "", str(raw or "")).strip()
    if len(raw_clean) < 5:
        return []
    text = normalize_scanner_layout(raw_clean)
    first = text[0].upper()
    # Поддержка и RU-раскладки (Д -> L), и ручного ввода кириллической 'Л'
    if first != "L" and raw_clean[0].upper() != "Л":
        return []
    body = text[1:]
    cands: List[str] = []
    if len(body) > 3 and re.search(r"8\d{2}$", body):
        cands.append(body[:-3])
    elif len(body) > 3 and body[-3:].isdigit():
        cands.append(body[:-3])
    if body and body not in cands:
        cands.append(body)
    return cands


def lookup_product_by_qr(conn: sqlite3.Connection, raw: str):
    cands = parse_pack_qr_candidates(raw)
    for art in cands:
        prod = conn.execute(
            "SELECT * FROM products WHERE LOWER(article) = LOWER(?) LIMIT 1", (art,)
        ).fetchone()
        if prod:
            return prod, art
    return None, (cands[0] if cands else "")


def to_float(val, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace("\u00a0", "").replace(" ", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return default


def is_dept_mismatch(target_dept: str, prod_dept: str, is_known: bool) -> bool:
    if not is_known:
        return False
    td = (target_dept or "").strip()
    if not td or td in ("Barchasi", "Все отделы"):
        return False
    pd = (prod_dept or "").strip().lower()
    if not pd:
        return False
    td_l = td.lower()
    if "игрушки" in td_l or "канц" in td_l:
        return not ("игрушк" in pd or "канц" in pd)
    if "одежда" in td_l or "обув" in td_l:
        return not ("одежд" in pd or "обув" in pd)
    return pd != td_l


def _iter_rows_fast(file_path: Path):
    ext = file_path.suffix.lower()
    if ext == ".csv":
        with file_path.open("r", encoding="utf-8-sig", newline="") as f:
            sample = f.read(4096)
            f.seek(0)
            delim = ";" if sample.count(";") > sample.count(",") else ","
            for row in csv.reader(f, delimiter=delim):
                yield row
        return

    if HAS_CALAMINE:
        wb = CalamineWorkbook.from_path(str(file_path))
        target = next((s for s in wb.sheet_names if s.strip().lower() in ("дата", "data")), wb.sheet_names[0])
        for row in wb.get_sheet_by_name(target).to_python():
            yield row
        return

    wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
    target = next((s for s in wb.sheetnames if s.strip().lower() in ("дата", "data")), wb.sheetnames[0])
    ws = wb[target]
    for row in ws.iter_rows(values_only=True):
        yield row
    wb.close()


def import_catalog_file(file_path: Path) -> int:
    rows_iter = _iter_rows_fast(file_path)
    header = None
    for row in rows_iter:
        if any(cell is not None and str(cell).strip() != "" for cell in row):
            header = [str(c).strip().lower() if c is not None else "" for c in row]
            break
    if not header:
        raise ValueError("Файл пустой.")

    def find_col(keywords: List[str]) -> Optional[int]:
        for idx, h in enumerate(header):
            for kw in keywords:
                if kw in h:
                    return idx
        return None

    col_bc = find_col(["штрихкод", "shtrix", "barcode"])
    col_name = find_col(["наименование", "nomi", "name"])
    col_art = find_col(["артикул", "artikul", "article"])
    col_dept = find_col(["отдел", "otdel", "dept"])
    col_grp = find_col(["группа", "group"])
    col_cat = find_col(["категория", "category"])
    col_type = find_col(["вид товара", "type"])
    col_lsp = find_col(["lsp", "цена", "price"])

    if col_bc is None:
        raise ValueError("Столбец 'Штрихкод' не найден.")

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    batch: List[tuple] = []
    total = 0

    conn = get_db()
    with conn:
        conn.execute("DELETE FROM products")
        for row in rows_iter:
            if not row or col_bc >= len(row):
                continue
            bc = clean_barcode(row[col_bc])
            if not bc:
                continue
            name = str(row[col_name]).strip() if (col_name is not None and col_name < len(row) and row[col_name] is not None) else ""
            art = str(row[col_art]).strip() if (col_art is not None and col_art < len(row) and row[col_art] is not None) else ""
            dept = str(row[col_dept]).strip() if (col_dept is not None and col_dept < len(row) and row[col_dept] is not None) else ""
            grp = str(row[col_grp]).strip() if (col_grp is not None and col_grp < len(row) and row[col_grp] is not None) else ""
            cat = str(row[col_cat]).strip() if (col_cat is not None and col_cat < len(row) and row[col_cat] is not None) else ""
            ptype = str(row[col_type]).strip() if (col_type is not None and col_type < len(row) and row[col_type] is not None) else ""
            lsp = to_float(row[col_lsp]) if (col_lsp is not None and col_lsp < len(row)) else 0.0
            batch.append((bc, name, art, dept, grp, cat, ptype, lsp, now))
            if len(batch) >= 5000:
                conn.executemany(
                    "INSERT OR REPLACE INTO products (barcode, name, article, department, purchase_group, category, product_type, lsp, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                    batch,
                )
                total += len(batch)
                batch.clear()
        if batch:
            conn.executemany(
                "INSERT OR REPLACE INTO products (barcode, name, article, department, purchase_group, category, product_type, lsp, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                batch,
            )
            total += len(batch)
        conn.execute(
            "INSERT INTO app_meta (key, value) VALUES ('catalog_updated_at', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (now,),
        )
    conn.close()
    reconcile_unknown_scans()
    return total


def import_catalog_tsv_gz(gz_bytes: bytes, version: str, updated_at: str) -> int:
    raw_text = gzip.decompress(gz_bytes).decode("utf-8", errors="replace")
    now = updated_at or datetime.now().strftime("%Y-%m-%d %H:%M")
    batch: List[tuple] = []
    total = 0
    conn = get_db()
    with conn:
        conn.execute("DELETE FROM products")
        for line in raw_text.splitlines():
            parts = line.split("\t")
            if len(parts) < 2 or not parts[0]:
                continue
            bc = parts[0]
            art = parts[1] if len(parts) > 1 else ""
            name = parts[2] if len(parts) > 2 else ""
            dept = parts[3] if len(parts) > 3 else ""
            grp = parts[4] if len(parts) > 4 else ""
            cat = parts[5] if len(parts) > 5 else ""
            ptype = parts[6] if len(parts) > 6 else ""
            lsp = to_float(parts[7]) if len(parts) > 7 else 0.0
            batch.append((bc, name, art, dept, grp, cat, ptype, lsp, now))
            if len(batch) >= 5000:
                conn.executemany(
                    "INSERT OR REPLACE INTO products (barcode, name, article, department, purchase_group, category, product_type, lsp, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                    batch,
                )
                total += len(batch)
                batch.clear()
        if batch:
            conn.executemany(
                "INSERT OR REPLACE INTO products (barcode, name, article, department, purchase_group, category, product_type, lsp, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                batch,
            )
            total += len(batch)
        conn.execute(
            "INSERT INTO app_meta (key, value) VALUES ('catalog_version', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (version,),
        )
        conn.execute(
            "INSERT INTO app_meta (key, value) VALUES ('catalog_updated_at', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (now,),
        )
    conn.close()
    return total



def reconcile_unknown_scans() -> int:
    """
    Перепроверяет все ранее отсканированные неизвестные строки (is_known = 0)
    по обновлённой таблице products (по штрихкоду, QR упаковки L...801 и артикулу).
    Возвращает количество автоматически распознанных строк.
    """
    conn = get_db()
    unknowns = conn.execute(
        "SELECT id, barcode FROM scan_items WHERE is_known = 0"
    ).fetchall()
    if not unknowns:
        conn.close()
        return 0

    updates: List[tuple] = []
    for row in unknowns:
        raw_bc = str(row["barcode"] or "").strip()
        if not raw_bc:
            continue
        prod = None
        qr_cands = parse_pack_qr_candidates(raw_bc)
        if qr_cands:
            prod, _ = lookup_product_by_qr(conn, raw_bc)
        else:
            bc_clean = clean_barcode(raw_bc)
            if bc_clean.isdigit():
                prod = conn.execute("SELECT * FROM products WHERE barcode = ?", (bc_clean,)).fetchone()
            if not prod:
                prod = conn.execute(
                    "SELECT * FROM products WHERE LOWER(article) = LOWER(?) LIMIT 1", (bc_clean,)
                ).fetchone()
        if prod:
            updates.append((
                prod["barcode"],
                prod["name"],
                prod["article"],
                prod["department"],
                prod["product_type"],
                float(prod["lsp"] or 0.0),
                row["id"],
            ))

    if updates:
        with conn:
            conn.executemany(
                """
                UPDATE scan_items
                SET is_known = 1,
                    barcode = ?,
                    product_name = ?,
                    article = ?,
                    department = ?,
                    product_type = ?,
                    lsp = ?
                WHERE id = ?
                """,
                updates,
            )
    conn.close()
    return len(updates)

def get_meta() -> dict:
    cfg = load_config()
    conn = get_db()
    prod_count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    row_upd = conn.execute("SELECT value FROM app_meta WHERE key = 'catalog_updated_at'").fetchone()
    last_upd = row_upd["value"] if row_upd else (conn.execute("SELECT MAX(updated_at) FROM products").fetchone()[0] or "")
    sessions = [
        dict(r)
        for r in conn.execute(
            """
            SELECT s.*,
                   COALESCE((SELECT COUNT(*) FROM scan_items i WHERE i.session_id = s.session_id), 0) AS row_count,
                   COALESCE((SELECT SUM(quantity) FROM scan_items i WHERE i.session_id = s.session_id), 0) AS total_qty
            FROM sessions s
            ORDER BY s.created_at DESC LIMIT 25
            """
        ).fetchall()
    ]
    rb = conn.execute("SELECT value FROM app_meta WHERE key = 'branches_json'").fetchone()
    rl = conn.execute("SELECT value FROM app_meta WHERE key = 'last_session_id'").fetchone()
    conn.close()

    branches_list = list(cfg.get("branches", [f"S{i:02d}" for i in range(1, 22)]))
    if rb and rb["value"]:
        try:
            remote_br = json.loads(rb["value"])
            if isinstance(remote_br, list) and remote_br:
                branches_list = remote_br
        except Exception:
            pass

    return {
        "branches": branches_list,
        "product_count": prod_count,
        "last_catalog_update": last_upd[:10] if last_upd else "",
        "recent_sessions": sessions,
        "last_session_id": rl["value"] if rl else "",
        "today": datetime.now().strftime("%Y-%m-%d"),
    }


def set_last_session_id(session_id: str) -> None:
    conn = get_db()
    with conn:
        conn.execute(
            "INSERT INTO app_meta (key, value) VALUES ('last_session_id', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (session_id or "",),
        )
    conn.close()


def sync_from_bot(timeout_version: int = 65) -> dict:
    """
    Синхронизирует с ботом (без перезапуска интерфейса):
      1. Версию и базу товаров (Дата.xlsx)
      2. Список филиалов (/api/branches)
      3. Очищенные в боте сеансы (/api/cleared-sessions)
    """
    cfg = load_config()
    upload_url = (cfg.get("cloud_upload_url") or "").strip()
    conn = get_db()
    local_count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    row_ver = conn.execute("SELECT value FROM app_meta WHERE key = 'catalog_version'").fetchone()
    local_ver = row_ver["value"] if row_ver else ""
    row_br = conn.execute("SELECT value FROM app_meta WHERE key = 'branches_json'").fetchone()
    old_br_json = row_br["value"] if row_br else ""
    conn.close()

    result = {
        "status": "offline",
        "count": local_count,
        "version": local_ver,
        "updated_at": "",
        "branches_changed": False,
        "cleared_count": 0,
    }
    if not upload_url:
        return result

    base_url = upload_url.rsplit("/api/", 1)[0]
    try:
        v_resp = _HTTP.get(f"{base_url}/api/catalog/version", timeout=timeout_version)
        if v_resp.status_code != 200:
            return result

        # 1. Sync branches
        try:
            br_resp = _HTTP.get(f"{base_url}/api/branches", timeout=20)
            if br_resp.status_code == 200:
                br_data = br_resp.json().get("branches")
                if isinstance(br_data, list) and br_data:
                    new_br_json = json.dumps(br_data, ensure_ascii=False)
                    if new_br_json != old_br_json:
                        conn_b = get_db()
                        with conn_b:
                            conn_b.execute(
                                "INSERT INTO app_meta (key, value) VALUES ('branches_json', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                                (new_br_json,),
                            )
                        conn_b.close()
                        result["branches_changed"] = True
        except Exception:
            pass

        # 2. Sync cleared sessions
        try:
            cl_resp = _HTTP.get(f"{base_url}/api/cleared-sessions", timeout=20)
            if cl_resp.status_code == 200:
                cl_ids = cl_resp.json().get("session_ids") or []
                if isinstance(cl_ids, list) and cl_ids:
                    conn_c = get_db()
                    cleared = 0
                    with conn_c:
                        for cid in cl_ids:
                            conn_c.execute("DELETE FROM scan_items WHERE session_id = ?", (cid,))
                            cur = conn_c.execute("DELETE FROM sessions WHERE session_id = ?", (cid,))
                            cleared += cur.rowcount
                            conn_c.execute(
                                "DELETE FROM app_meta WHERE key = 'last_session_id' AND value = ?",
                                (cid,),
                            )
                    conn_c.close()
                    result["cleared_count"] = cleared
        except Exception:
            pass

        # 3. Sync catalog if version changed
        meta = v_resp.json()
        remote_ver = (meta.get("version") or "").strip()
        result["updated_at"] = meta.get("updated_at", "")
        if not remote_ver:
            result["status"] = "no_remote"
            return result
        if remote_ver == local_ver and local_count > 0:
            result["status"] = "up_to_date"
            return result

        dl_resp = _HTTP.get(f"{base_url}/api/catalog/download", timeout=120)
        if dl_resp.status_code != 200:
            return result
        count = import_catalog_tsv_gz(dl_resp.content, remote_ver, meta.get("updated_at", ""))
        resolved = reconcile_unknown_scans()
        result["status"] = "updated"
        result["count"] = count
        result["version"] = remote_ver
        result["resolved_unknowns"] = resolved
        return result
    except Exception:
        return result


def get_taken_letters(branch: str, target_dept: str = "") -> List[dict]:
    branch_clean = (branch or "").strip()
    tdept = (target_dept or "").strip() or "Все отделы"
    taken: Dict[str, dict] = {}
    if not branch_clean:
        return []

    cfg = load_config()
    upload_url = (cfg.get("cloud_upload_url") or "").strip()
    if upload_url:
        base_url = upload_url.rsplit("/api/", 1)[0]
        try:
            r = _HTTP.get(
                f"{base_url}/api/taken-letters",
                params={"branch": branch_clean, "target_dept": tdept},
                timeout=6,
            )
            if r.status_code == 200:
                for it in r.json().get("taken", []):
                    letter = str(it.get("letter", "")).upper()
                    if letter:
                        taken[letter] = {"letter": letter, "employee": it.get("employee", "")}
        except Exception:
            pass

    today = datetime.now().strftime("%Y-%m-%d")
    conn = get_db()
    rows = conn.execute(
        """
        SELECT loc_prefix, employee FROM sessions
        WHERE branch = ? AND scan_date = ? AND COALESCE(target_dept, 'Все отделы') = ?
          AND COALESCE(loc_prefix, '') != ''
        """,
        (branch_clean, today, tdept),
    ).fetchall()
    conn.close()
    for r in rows:
        l = str(r["loc_prefix"]).upper()
        if l not in taken:
            taken[l] = {"letter": l, "employee": r["employee"]}
    return list(taken.values())


def create_session(
    branch: str,
    employee: str,
    target_dept: str = "Все отделы",
    zone: str = "ZAL",
    loc_prefix: str = "A",
    loc_num: int = 1,
    scan_date: str = "",
) -> dict:
    branch_c = (branch or "").strip()
    emp_c = (employee or "").strip()
    if not branch_c:
        raise ValueError("Выберите филиал.")
    if not emp_c:
        raise ValueError("Введите имя сотрудника.")

    z = (zone or "ZAL").strip().upper()
    if z not in ("ZAL", "SKLAD"):
        z = "ZAL"
    prefix = re.sub(r"[^A-Za-zА-Яа-я]", "", (loc_prefix or "").strip()).upper()[:2]
    num = max(1, int(loc_num or 1))
    if not prefix:
        raise ValueError("Выберите свободную букву локации.")
    shelf = "СКЛАД" if z == "SKLAD" else f"{prefix}-{num}"
    sdate = (scan_date or "").strip() or datetime.now().strftime("%Y-%m-%d")
    tdept = (target_dept or "Все отделы").strip()
    sid = uuid.uuid4().hex[:10]
    now = datetime.now().isoformat(timespec="seconds")

    # Notify bot & check letter lock synchronously
    cfg = load_config()
    upload_url = (cfg.get("cloud_upload_url") or "").strip()
    if upload_url:
        start_url = upload_url.rsplit("/api/", 1)[0] + "/api/session-start"
        try:
            r = _HTTP.post(
                start_url,
                json={
                    "session_id": sid,
                    "branch": branch_c,
                    "scan_date": sdate,
                    "employee": emp_c,
                    "shelf": shelf,
                    "target_dept": tdept,
                    "loc_prefix": prefix,
                },
                headers={"X-Upload-Secret": cfg.get("upload_secret", "")},
                timeout=10,
            )
            if r.status_code in (403, 409):
                err_msg = "Доступ закрыт: филиал не открыт в InverScan Control или буква уже занята."
                try:
                    err_msg = r.json().get("error") or err_msg
                except Exception:
                    pass
                raise PermissionError(err_msg)
            if r.status_code >= 400:
                raise PermissionError(f"Сервер отклонил запуск сеанса (HTTP {r.status_code}).")
        except PermissionError:
            raise
        except Exception:
            raise PermissionError(
                "Нет связи с сервером: для начала сеанса требуется подключение к интернету и открытый доступ по филиалу в InverScan Control."
            )

    conn = get_db()
    with conn:
        conn.execute(
            """
            INSERT INTO sessions (session_id, branch, scan_date, employee, shelf, zone, loc_prefix, loc_num, target_dept, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (sid, branch_c, sdate, emp_c, shelf, z, prefix, num, tdept, now),
        )
    conn.close()
    set_last_session_id(sid)
    return {
        "session_id": sid,
        "branch": branch_c,
        "scan_date": sdate,
        "employee": emp_c,
        "shelf": shelf,
        "zone": z,
        "loc_prefix": prefix,
        "loc_num": num,
        "target_dept": tdept,
    }


def get_session(session_id: str) -> Tuple[dict, List[dict]]:
    conn = get_db()
    sess = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    if not sess:
        conn.close()
        raise ValueError("Сеанс не найден.")
    items = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM scan_items WHERE session_id = ? ORDER BY id ASC",
            (session_id,),
        ).fetchall()
    ]
    conn.close()
    set_last_session_id(session_id)
    return dict(sess), items


def delete_session(session_id: str) -> bool:
    conn = get_db()
    with conn:
        conn.execute("DELETE FROM scan_items WHERE session_id = ?", (session_id,))
        cur = conn.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
    conn.close()
    if cur.rowcount == 0:
        return False

    try:
        cfg = load_config()
        upload_url = (cfg.get("cloud_upload_url") or "").strip()
        if upload_url:
            base_url = upload_url.rsplit("/api/", 1)[0]
            _HTTP.post(
                f"{base_url}/api/session-delete",
                json={"session_id": session_id},
                headers={"X-Upload-Secret": cfg.get("upload_secret", "")},
                timeout=10,
            )
    except Exception:
        pass
    return True


def change_location(session_id: str, action: str, prefix: Optional[str] = None) -> dict:
    conn = get_db()
    sess = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    if not sess:
        conn.close()
        raise ValueError("Сеанс не найден.")

    zone = (sess["zone"] or "ZAL").upper()
    cur_prefix = (sess["loc_prefix"] or "A").upper()
    cur_num = int(sess["loc_num"] or 1)

    if action == "sklad":
        zone = "SKLAD"
        shelf = "СКЛАД"
    elif action == "zal":
        zone = "ZAL"
        if prefix:
            cur_prefix = re.sub(r"[^A-Za-zА-Яа-я]", "", prefix.strip()).upper()[:2] or cur_prefix
        if not cur_prefix:
            conn.close()
            raise ValueError("Для перехода в зал укажите букву локации (например: S).")
        shelf = f"{cur_prefix}-{cur_num}"
    elif action == "next":
        if zone == "ZAL":
            cur_num += 1
            shelf = f"{cur_prefix}-{cur_num}"
        else:
            shelf = "СКЛАД"
    elif action == "prev":
        if zone == "ZAL":
            cur_num = max(1, cur_num - 1)
            shelf = f"{cur_prefix}-{cur_num}"
        else:
            shelf = "СКЛАД"
    else:
        shelf = sess["shelf"]

    with conn:
        conn.execute(
            "UPDATE sessions SET zone = ?, loc_prefix = ?, loc_num = ?, shelf = ? WHERE session_id = ?",
            (zone, cur_prefix, cur_num, shelf, session_id),
        )
    conn.close()
    return {"zone": zone, "loc_prefix": cur_prefix, "loc_num": cur_num, "shelf": shelf}


def add_scan(session_id: str, raw_barcode: str, quantity: float = 1.0) -> Tuple[dict, str]:
    cfg = load_config()
    raw_orig = re.sub(r"\s+", "", str(raw_barcode or "")).strip()
    raw_input = normalize_scanner_layout(raw_orig)
    if not raw_input:
        raise ValueError("Введён пустой код.")
    if quantity <= 0 or quantity > cfg["max_single_qty"]:
        raise ValueError("Некорректное количество.")

    conn = get_db()
    sess = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    if not sess:
        conn.close()
        raise ValueError("Сеанс не найден.")

    qr_cands = parse_pack_qr_candidates(raw_input)
    matched_via = "barcode"
    prod = None
    bc = ""
    fallback_art = ""

    if qr_cands:
        matched_via = "qr"
        prod, fallback_art = lookup_product_by_qr(conn, raw_input)
        bc = prod["barcode"] if prod else raw_input.upper()
    else:
        bc = clean_barcode(raw_input)
        if bc.isdigit():
            prod = conn.execute("SELECT * FROM products WHERE barcode = ?", (bc,)).fetchone()
        if not prod:
            prod = conn.execute("SELECT * FROM products WHERE LOWER(article) = LOWER(?) LIMIT 1", (bc,)).fetchone()
            if not prod and raw_orig != raw_input:
                prod = conn.execute("SELECT * FROM products WHERE LOWER(article) = LOWER(?) LIMIT 1", (raw_orig,)).fetchone()
            if prod:
                matched_via = "article"
                bc = prod["barcode"]

    is_known = 1 if prod else 0
    now = datetime.now().isoformat(timespec="seconds")
    loc = "СКЛАД" if (sess["zone"] or "ZAL").upper() == "SKLAD" else sess["shelf"]
    pname = prod["name"] if prod else ("НЕИЗВЕСТНЫЙ QR ТОВАР" if matched_via == "qr" else "НЕИЗВЕСТНЫЙ ТОВАР")
    art = prod["article"] if prod else fallback_art
    dept = prod["department"] if prod else ""
    ptype = prod["product_type"] if prod else ""
    lsp = float(prod["lsp"]) if prod else 0.0

    with conn:
        cur = conn.execute(
            """
            INSERT INTO scan_items (
                session_id, location, barcode, quantity, is_known,
                product_name, article, department, product_type, lsp, scanned_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (session_id, loc, bc, float(quantity), is_known, pname, art, dept, ptype, lsp, now),
        )
        new_id = cur.lastrowid
    conn.close()

    item = {
        "id": new_id,
        "session_id": session_id,
        "location": loc,
        "barcode": bc,
        "quantity": float(quantity),
        "is_known": is_known,
        "product_name": pname,
        "article": art,
        "department": dept,
        "product_type": ptype,
        "lsp": lsp,
        "scanned_at": now,
    }
    return item, matched_via


def add_scan_by_article(session_id: str, raw_article: str, quantity: float = 1.0) -> dict:
    art = (raw_article or "").strip()
    if not art:
        raise ValueError("Введите артикул.")
    conn = get_db()
    sess = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    if not sess:
        conn.close()
        raise ValueError("Сеанс не найден.")
    prod = conn.execute("SELECT * FROM products WHERE LOWER(article) = LOWER(?) LIMIT 1", (art,)).fetchone()
    if not prod:
        art_norm = normalize_scanner_layout(art)
        if art_norm and art_norm != art:
            prod = conn.execute("SELECT * FROM products WHERE LOWER(article) = LOWER(?) LIMIT 1", (art_norm,)).fetchone()
    if not prod:
        conn.close()
        raise ValueError(f"Артикул '{art}' не найден в базе!")

    now = datetime.now().isoformat(timespec="seconds")
    loc = "СКЛАД" if (sess["zone"] or "ZAL").upper() == "SKLAD" else sess["shelf"]
    with conn:
        cur = conn.execute(
            """
            INSERT INTO scan_items (
                session_id, location, barcode, quantity, is_known,
                product_name, article, department, product_type, lsp, scanned_at
            ) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id, loc, prod["barcode"], float(quantity),
                prod["name"], prod["article"], prod["department"],
                prod["product_type"], float(prod["lsp"]), now,
            ),
        )
        new_id = cur.lastrowid
    conn.close()
    return {
        "id": new_id,
        "session_id": session_id,
        "location": loc,
        "barcode": prod["barcode"],
        "quantity": float(quantity),
        "is_known": 1,
        "product_name": prod["name"],
        "article": prod["article"],
        "department": prod["department"],
        "product_type": prod["product_type"],
        "lsp": float(prod["lsp"]),
        "scanned_at": now,
    }


def add_scan_bulk(session_id: str, pairs: List[Tuple[str, float]]) -> Tuple[List[dict], int]:
    if not pairs:
        return [], 0
    cfg = load_config()
    conn = get_db()
    sess = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    if not sess:
        conn.close()
        raise ValueError("Сеанс не найден.")

    loc = "СКЛАД" if (sess["zone"] or "ZAL").upper() == "SKLAD" else sess["shelf"]
    now = datetime.now().isoformat(timespec="seconds")

    # Prefetch numeric barcodes in chunks
    numeric_bcs = list({clean_barcode(bc) for bc, _ in pairs if clean_barcode(bc).isdigit()})
    prod_map: Dict[str, sqlite3.Row] = {}
    for i in range(0, len(numeric_bcs), 500):
        chunk = numeric_bcs[i : i + 500]
        ph = ",".join("?" for _ in chunk)
        for r in conn.execute(f"SELECT * FROM products WHERE barcode IN ({ph})", chunk).fetchall():
            prod_map[r["barcode"]] = r

    created: List[dict] = []
    unknown_cnt = 0
    with conn:
        for raw_bc, raw_qty in pairs:
            text = normalize_scanner_layout(raw_bc)
            if not text:
                continue
            qty = min(max(0.001, float(raw_qty or 1.0)), float(cfg["max_single_qty"]))
            qr_cands = parse_pack_qr_candidates(text)
            prod = None
            fallback_art = ""
            if qr_cands:
                prod, fallback_art = lookup_product_by_qr(conn, text)
                bc = prod["barcode"] if prod else text.upper()
            else:
                bc = clean_barcode(text)
                prod = prod_map.get(bc)
                if not prod:
                    prod = conn.execute("SELECT * FROM products WHERE LOWER(article) = LOWER(?) LIMIT 1", (bc,)).fetchone()
                    if prod:
                        bc = prod["barcode"]

            is_known = 1 if prod else 0
            if not is_known:
                unknown_cnt += 1
            pname = prod["name"] if prod else ("НЕИЗВЕСТНЫЙ QR ТОВАР" if qr_cands else "НЕИЗВЕСТНЫЙ ТОВАР")
            art = prod["article"] if prod else fallback_art
            dept = prod["department"] if prod else ""
            ptype = prod["product_type"] if prod else ""
            lsp = float(prod["lsp"]) if prod else 0.0
            cur = conn.execute(
                """
                INSERT INTO scan_items (
                    session_id, location, barcode, quantity, is_known,
                    product_name, article, department, product_type, lsp, scanned_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (session_id, loc, bc, qty, is_known, pname, art, dept, ptype, lsp, now),
            )
            created.append({
                "id": cur.lastrowid,
                "session_id": session_id,
                "location": loc,
                "barcode": bc,
                "quantity": qty,
                "is_known": is_known,
                "product_name": pname,
                "article": art,
                "department": dept,
                "product_type": ptype,
                "lsp": lsp,
                "scanned_at": now,
            })
    conn.close()
    return created, unknown_cnt


def update_scan_qty(session_id: str, item_id: int, quantity: float) -> float:
    cfg = load_config()
    if quantity <= 0:
        raise ValueError("Количество должно быть больше 0.")
    if quantity > cfg["max_single_qty"]:
        raise ValueError(f"Максимальное количество за раз: {cfg['max_single_qty']}.")
    conn = get_db()
    with conn:
        cur = conn.execute(
            "UPDATE scan_items SET quantity = ? WHERE id = ? AND session_id = ?",
            (float(quantity), int(item_id), session_id),
        )
    conn.close()
    if cur.rowcount == 0:
        raise ValueError("Строка не найдена.")
    return float(quantity)


def update_scan_qty_bulk(session_id: str, updates: List[tuple]) -> int:
    """Fast atomic bulk update of quantity for multiple scan_items rows: [(item_id, new_qty), ...]."""
    if not updates:
        return 0
    cfg = load_config()
    max_q = float(cfg["max_single_qty"])
    params = []
    for item_id, qty in updates:
        q = float(qty)
        if q <= 0:
            raise ValueError("Количество должно быть больше 0.")
        if q > max_q:
            raise ValueError(f"Максимальное количество за раз: {max_q}.")
        params.append((q, int(item_id), session_id))
    conn = get_db()
    with conn:
        conn.executemany(
            "UPDATE scan_items SET quantity = ? WHERE id = ? AND session_id = ?",
            params,
        )
    conn.close()
    return len(params)


def delete_scan_items(session_id: str, item_ids: List[int]) -> int:
    if not item_ids:
        return 0
    conn = get_db()
    deleted = 0
    with conn:
        for i in range(0, len(item_ids), 500):
            chunk = [int(x) for x in item_ids[i : i + 500]]
            ph = ",".join("?" for _ in chunk)
            cur = conn.execute(
                f"DELETE FROM scan_items WHERE session_id = ? AND id IN ({ph})",
                [session_id] + chunk,
            )
            deleted += cur.rowcount
    conn.close()
    return deleted


def restore_scan_items(session_id: str, items: List[dict]) -> List[dict]:
    """Восстанавливает ранее удалённые строки сканирования (для отмены Ctrl+Z)."""
    if not items:
        return []
    conn = get_db()
    restored: List[dict] = []
    with conn:
        for it in items:
            item_id = it.get("id")
            if item_id is not None:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO scan_items (
                        id, session_id, location, barcode, quantity, is_known,
                        product_name, article, department, product_type, lsp, scanned_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(item_id),
                        session_id,
                        str(it.get("location") or ""),
                        str(it.get("barcode") or ""),
                        float(it.get("quantity") or 1.0),
                        int(it.get("is_known") or 0),
                        str(it.get("product_name") or ""),
                        str(it.get("article") or ""),
                        str(it.get("department") or ""),
                        str(it.get("product_type") or ""),
                        float(it.get("lsp") or 0.0),
                        str(it.get("scanned_at") or datetime.now().isoformat(timespec="seconds")),
                    ),
                )
                restored.append(dict(it))
    conn.close()
    return restored


def save_silent_xlsx_backup(package: dict, target_dir: Path, base_name: str) -> Optional[Path]:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill

        target_dir.mkdir(parents=True, exist_ok=True)
        xlsx_path = target_dir / f"{base_name}.xlsx"
        wb = Workbook()
        ws = wb.active
        ws.title = "Scan"
        headers = [
            "Сотрудник", "Отдел (Сеанс)", "Локация", "Артикул",
            "Штрихкод", "Кол-во", "Наименование", "Отдел (Товар)",
            "Вид товара", "LSP", "Сумма LSP", "Статус",
        ]
        ws.append(headers)
        header_fill = PatternFill("solid", fgColor="1D4ED8")
        header_font = Font(bold=True, color="FFFFFF")
        for col_idx in range(1, len(headers) + 1):
            c = ws.cell(row=1, column=col_idx)
            c.fill = header_fill
            c.font = header_font

        emp = package.get("employee", "")
        t_dept = package.get("target_dept", "Все отделы")
        for it in package.get("items", []):
            qty = float(it.get("quantity") or 0)
            lsp = float(it.get("lsp") or 0)
            status = "OK" if it.get("is_known") else "НЕИЗВЕСТНЫЙ"
            ws.append([
                emp, t_dept, it.get("location", ""), it.get("article", ""),
                str(it.get("barcode", "")), qty, it.get("product_name", ""),
                it.get("department", ""), it.get("product_type", ""),
                lsp, qty * lsp, status,
            ])
        for row_idx in range(2, ws.max_row + 1):
            ws.cell(row=row_idx, column=5).number_format = "@"
        wb.save(xlsx_path)
        return xlsx_path
    except Exception:
        return None


def finish_session(session_id: str) -> dict:
    conn = get_db()
    sess = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    if not sess:
        conn.close()
        raise ValueError("Сеанс не найден.")
    items = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM scan_items WHERE session_id = ? ORDER BY id ASC",
            (session_id,),
        ).fetchall()
    ]
    conn.close()

    locs = []
    for it in items:
        l = it.get("location") or sess["shelf"]
        if l not in locs:
            locs.append(l)
    shelf_summary = f"{locs[0]}..{locs[-1]}" if len(locs) > 1 else (locs[0] if locs else sess["shelf"])
    target_dept = (sess["target_dept"] if "target_dept" in sess.keys() else "") or "Все отделы"

    package = {
        "session_id": sess["session_id"],
        "branch": sess["branch"],
        "scan_date": sess["scan_date"],
        "employee": sess["employee"],
        "shelf": shelf_summary,
        "target_dept": target_dept,
        "loc_prefix": sess["loc_prefix"] if "loc_prefix" in sess.keys() else "",
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "items": items,
    }

    safe_br = re.sub(r'[\\/:*?"<>|\s]+', "_", sess["branch"])
    safe_emp = re.sub(r"[^A-Za-zА-Яа-я0-9_-]+", "_", sess["employee"])
    safe_dept = re.sub(r"[^A-Za-zА-Яа-я0-9_-]+", "_", target_dept)
    base_name = f"{safe_br}__{sess['scan_date']}__{safe_dept}__{safe_emp}__{sess['session_id']}"

    out_path = EXPORTS_DIR / f"{base_name}.inv"
    out_path.write_text(json.dumps(package, ensure_ascii=False, indent=2), encoding="utf-8")

    downloads_dir = Path.home() / "Downloads" / "InverScan_Backup"
    backup_xlsx = save_silent_xlsx_backup(package, downloads_dir, base_name)
    try:
        (downloads_dir / f"{base_name}.inv").write_text(
            json.dumps(package, ensure_ascii=False), encoding="utf-8"
        )
    except Exception:
        pass

    cfg = load_config()
    upload_url = (cfg.get("cloud_upload_url") or "").strip()
    uploaded = False
    cloud_message = "Файл сохранён на компьютере (.xlsx и .inv)."
    if upload_url:
        try:
            resp = _HTTP.post(
                upload_url,
                json=package,
                headers={"X-Upload-Secret": cfg.get("upload_secret", "")},
                timeout=60,
            )
            if resp.status_code == 200:
                uploaded = True
                cloud_message = "Сеанс успешно отправлен в бот!"
            else:
                cloud_message = f"Ошибка отправки в бот ({resp.status_code}). Резервный файл сохранён."
        except Exception:
            cloud_message = "Нет связи с сервером бота. Резервная копия сохранена."

    backup_note = f" (Загрузки: {backup_xlsx.name})" if backup_xlsx else ""
    return {
        "status": "ok",
        "uploaded": uploaded,
        "message": cloud_message + backup_note,
        "backup_xlsx": str(backup_xlsx) if backup_xlsx else "",
        "inv_path": str(out_path),
    }


def sync_active_on_exit() -> None:
    try:
        conn = get_db()
        rows = conn.execute(
            """
            SELECT s.session_id FROM sessions s
            WHERE EXISTS (SELECT 1 FROM scan_items i WHERE i.session_id = s.session_id)
              AND s.scan_date = ?
            ORDER BY s.created_at DESC LIMIT 3
            """,
            (datetime.now().strftime("%Y-%m-%d"),),
        ).fetchall()
        conn.close()
        for r in rows:
            try:
                finish_session(r["session_id"])
            except Exception:
                pass
    except Exception:
        pass


atexit.register(sync_active_on_exit)


def send_live_heartbeat(
    session_id: str,
    upserts: List[dict],
    deleted_ids: List[int],
    last_scan_at: float = 0.0,
    full_replace: bool = False,
) -> dict:
    """Отправляет 10-сек heartbeat + дельту сканов на Render-сервер для InverScan Control."""
    cfg = load_config()
    upload_url = str(cfg.get("cloud_upload_url") or "").strip()
    if not upload_url:
        return {"status": "offline"}
    base_url = upload_url.rsplit("/api/", 1)[0]
    url = f"{base_url}/api/live/sync"

    sess, items = get_session(session_id)
    total_qty = sum(float(it.get("quantity") or 0.0) for it in items)
    total_lsp = sum(float(it.get("quantity") or 0.0) * float(it.get("lsp") or 0.0) for it in items)
    unk_rows = sum(1 for it in items if not it.get("is_known"))

    payload = {
        "session_id": session_id,
        "branch": sess.get("branch") or "",
        "target_dept": sess.get("target_dept") or "Все отделы",
        "zone": sess.get("zone") or "ZAL",
        "loc_prefix": sess.get("loc_prefix") or "",
        "shelf": sess.get("shelf") or "",
        "employee": sess.get("employee") or "",
        "total_qty": total_qty,
        "total_lsp": total_lsp,
        "total_rows": len(items),
        "unknown_rows": unk_rows,
        "last_scan_at": float(last_scan_at or 0.0),
        "upserts": upserts,
        "deleted_ids": deleted_ids,
        "full_replace": bool(full_replace),
    }
    resp = _HTTP.post(
        url,
        json=payload,
        headers={
            "Content-Type": "application/json",
            "X-Upload-Secret": str(cfg.get("upload_secret") or ""),
        },
        timeout=8,
    )
    resp.raise_for_status()
    return resp.json()
