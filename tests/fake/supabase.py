# Faux client Supabase en mémoire pour les tests
DB = {}
STORE = {}
class _Res:
    def __init__(s, data): s.data = data
class _Q:
    def __init__(s, op, payload=None): s.op, s.payload, s.fid = op, payload, None
    def select(s, *_): return s
    def eq(s, col, v): s.fid = v; return s
    def execute(s):
        if s.op == "select":
            return _Res([{"data": DB[s.fid]["data"]}] if s.fid in DB else [])
        if s.op == "upsert":
            DB[s.payload["form_id"]] = dict(s.payload); return _Res([s.payload])
        if s.op == "update":
            DB.setdefault(s.fid, {}).update(s.payload); return _Res([])
class _T:
    def select(s, *a): return _Q("select")
    def upsert(s, p): return _Q("upsert", p)
    def update(s, p): return _Q("update", p)
class _B:
    def upload(s, path, data, opts=None): STORE[path] = data
    def download(s, path): return STORE[path]
class _Storage:
    def from_(s, name): return _B()
class Client:
    def table(s, n): return _T()
    storage = _Storage()
def create_client(url, key): return Client()
