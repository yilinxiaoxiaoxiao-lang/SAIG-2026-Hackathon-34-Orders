import csv, io, logging, re, sqlite3, sys
from contextlib import closing
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
SHARED_PARENT = ROOT.parents[1]
if str(SHARED_PARENT) not in sys.path:
    sys.path.insert(0, str(SHARED_PARENT))

from shared.sagi_db import (
    connect_db as sagi_connect_db,
    init_db as sagi_init_db,
    log_audit as sagi_log_audit,
    register_file_asset as sagi_register_file_asset,
    sha256_bytes,
    sync_directory_files as sagi_sync_directory_files,
)

ORDER_CODE = '#25'
DB = ROOT / 'data/registry.db'
DEFAULT_DB = DB
KEYS='work_title filename author model_used prompt_summary material_source license_type explicit_mark_status implicit_mark_status produce_id compliance_status notes'.split()
HEAD='编号 作品名称 文件名 作者/责任人 生成模型 提示词摘要 素材来源 授权类型 显式标识 隐式标识 生成编号 合规状态 备注 登记时间'.split()
STATES=['完全合规','待补显式标识','待补隐式标识','风险待核查']


def connect():
    db=sqlite3.connect(DB, timeout=10.0)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA busy_timeout=5000;')
    return db


def _is_default_db() -> bool:
    try:
        return Path(DB).resolve() == DEFAULT_DB.resolve()
    except Exception:
        return False


def sync_existing_assets() -> int:
    """Idempotently ensure `file_assets` / `audit_events` exist and index real project assets."""
    sagi_init_db(DB)
    if not _is_default_db():
        return 0
    targets = [
        ('sample_images', 'sample_image'),
        ('market_corpus', 'market_corpus'),
        ('demo_inputs', 'demo_input'),
    ]
    for sub, cat in (
        ('data/marked_outputs', 'marked_output'),
        ('data/verified_uploads', 'verified_upload'),
        ('data/similarity_uploads', 'similarity_upload'),
    ):
        if (ROOT / sub).is_dir():
            targets.append((sub, cat))
    return sagi_sync_directory_files(
        DB,
        order_code=ORDER_CODE,
        base_dir=ROOT,
        targets=targets,
        allowed_exts={'.png', '.jpg', '.jpeg', '.webp', '.bmp', '.json', '.csv', '.xlsx', '.pdf'},
    )


def _safe_filename(name: str, default_ext: str = '.png') -> str:
    base = Path(name or 'asset').name
    stem = re.sub(r'[^0-9A-Za-z\u4e00-\u9fff._-]+', '_', Path(base).stem).strip('._') or 'asset'
    ext = Path(base).suffix.lower()
    if not ext or len(ext) > 8 or not re.fullmatch(r'\.[a-z0-9]+', ext):
        ext = default_ext
    return f"{stem[:48]}{ext}"


def record_audit(event_type: str, summary: str, payload: dict | None = None) -> None:
    try:
        sagi_log_audit(DB, order_code=ORDER_CODE, event_type=event_type, summary=summary, payload=payload or {})
    except Exception:
        logging.getLogger(__name__).warning('Failed to record audit event', exc_info=True)


def record_media_asset(
    folder_name: str,
    filename: str,
    raw_bytes: bytes,
    *,
    event_type: str,
    summary: str,
    meta: dict | None = None,
) -> None:
    try:
        digest = sha256_bytes(raw_bytes)
        payload = {'filename': filename, 'sha256': digest, 'size_bytes': len(raw_bytes), **(meta or {})}
        if _is_default_db() and raw_bytes:
            out_dir = ROOT / 'data' / folder_name
            out_dir.mkdir(parents=True, exist_ok=True)
            safe = _safe_filename(filename)
            out_path = out_dir / f"{digest[:16]}_{safe}"
            if not out_path.is_file() or out_path.stat().st_size != len(raw_bytes):
                out_path.write_bytes(raw_bytes)
            sagi_register_file_asset(
                DB,
                order_code=ORDER_CODE,
                file_path=out_path,
                base_dir=ROOT,
                category=folder_name.rstrip('s'),
                meta=payload,
            )
        else:
            sagi_init_db(DB)
        sagi_log_audit(DB, order_code=ORDER_CODE, event_type=event_type, summary=summary, payload=payload)
    except Exception:
        logging.getLogger(__name__).warning('Failed to record media asset', exc_info=True)


def init():
    DB.parent.mkdir(exist_ok=True)
    with closing(connect()) as db, db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS works(id INTEGER PRIMARY KEY,'+
                   ','.join(k+' TEXT' for k in KEYS)+",created_at TEXT DEFAULT (datetime('now','localtime')))")
        if not db.execute('SELECT 1 FROM works LIMIT 1').fetchone():
            for i,title in enumerate('楚简新读封面 汉江夜游海报 桂花茶礼盒 编钟展览邀请函 江城春日刊插图'.split()):
                n=i%4
                db.execute('INSERT INTO works('+','.join(KEYS)+') VALUES ('+','.join('?'*12)+')',
                    (title,f'MY-{i+1:03}.png','墨以·'+'林陈周吴许'[i]+'编辑',['通义万相','SDXL'][i%2],
                     '青绿水墨，留白排版，'+title,['自摄底图','采购图库','馆藏开放图','供稿方待确认','内部插画'][i],
                     ['原创自制','商业正版授权','CC0公有领域','待核实','企业自有版权'][i],
                     '未加显式' if n%2 else '已加显式','未写隐式' if n>=2 else '已写隐式',
                     '' if n>=2 else f'MYWH-DEMO-{i}',STATES[n],'示范记录'))
    try:
        synced = sync_existing_assets()
        if _is_default_db():
            sagi_log_audit(
                DB,
                order_code=ORDER_CODE,
                event_type='startup_sync',
                summary=f'启动同步完成：索引文件资产 {synced} 个',
                payload={'synced_files': synced},
            )
    except Exception:
        logging.getLogger(__name__).warning('Failed to sync file_assets on init', exc_info=True)


def query(q='',status=''):
    where=' OR '.join('instr(lower('+k+'),lower(?))' for k in KEYS)
    with closing(connect()) as db:
        return [dict(r) for r in db.execute(f'SELECT * FROM works WHERE ({where}) AND (?="" OR compliance_status=?) ORDER BY id DESC',[q]*len(KEYS)+[status,status])]


def save(body,item_id=None):
    with closing(connect()) as db, db:
        row=dict.fromkeys(KEYS,'')
        row.update(license_type='待核实',explicit_mark_status='待核验',implicit_mark_status='待核验',compliance_status=STATES[-1])
        if item_id is not None:
            old=db.execute('SELECT * FROM works WHERE id=?',(item_id,)).fetchone()
            if not old:
                raise KeyError
            row.update(dict(old))
        row.update(body)
        if not row['work_title'].strip() or row['compliance_status'] not in STATES:
            raise ValueError('请填写作品名称并选择有效状态')
        values=[row[k] for k in KEYS]
        if item_id is None:
            item_id=db.execute('INSERT INTO works('+','.join(KEYS)+') VALUES ('+','.join('?'*len(KEYS))+')',values).lastrowid
        else:
            db.execute('UPDATE works SET '+','.join(k+'=?' for k in KEYS)+' WHERE id=?',values+[item_id])
        return dict(db.execute('SELECT * FROM works WHERE id=?',(item_id,)).fetchone())


def export(kind,q,status):
    rows=query(q,status)
    def safe(v):
        return "'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v
    data=[HEAD]+[[safe(v) for v in r.values()] for r in rows]
    if kind=='csv':
        out=io.StringIO(newline='')
        csv.writer(out).writerows(data)
        return out.getvalue().encode('utf-8-sig')
    book=Workbook()
    sheet=book.active
    sheet.title='版权与素材来源台账'
    for line in data:
        sheet.append(line)
    sheet.freeze_panes='C2'
    sheet.auto_filter.ref=sheet.dimensions
    for cell in sheet[1]:
        cell.fill=PatternFill('solid',fgColor='124C49')
        cell.font=Font(color='FFFFFF',bold=True)
    for cell in sheet['L'][1:]:
        cell.fill=PatternFill('solid',fgColor=['BDEBD7','FFE1A1','FFE1A1','FFBEB2'][STATES.index(cell.value)])
    for i,col in enumerate(sheet.columns,1):
        sheet.column_dimensions[get_column_letter(i)].width=min(56,max(len(str(c.value).encode('gb18030')) for c in col)+5)
    sheet.append(['合计',len(rows)]+[f"{s} {sum(r['compliance_status']==s for r in rows)}" for s in STATES])
    out=io.BytesIO()
    book.save(out)
    return out.getvalue()
