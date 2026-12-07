"""Independent read-only SQLite recovery evidence checker. Not backup/restore service.
Trusted QA fixture paths only. Compare against a separately captured expected snapshot;
never treat a candidate's self-reported checksum as independent evidence.
"""
import sqlite3,hashlib,json,base64
from pathlib import Path
from contextlib import closing

class RecoveryMismatch(ValueError):pass

def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def typed(v):
 if isinstance(v,bytes):return {'type':'blob','base64':base64.b64encode(v).decode()}
 if type(v) not in (str,int,float,type(None)):raise RecoveryMismatch('unsupported sqlite value')
 return {'type':type(v).__name__,'value':v}
def q(s):return '"'+s.replace('"','""')+'"'

def capture(path):
 path=Path(path)
 if not path.is_file() or path.is_symlink():raise RecoveryMismatch('not a regular fixture file')
 if path.stat().st_size>64*1024*1024:raise RecoveryMismatch('QA fixture too large')
 # mode=ro avoids creating missing DBs; a consistent read transaction includes WAL.
 with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=3,isolation_level=None)) as db:
  db.execute('PRAGMA query_only=ON');db.execute('PRAGMA trusted_schema=OFF');db.execute('PRAGMA foreign_keys=ON');db.execute('BEGIN')
  if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:raise RecoveryMismatch('integrity check')
  if db.execute('PRAGMA foreign_key_check').fetchone():raise RecoveryMismatch('foreign key violation')
  schema=db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name").fetchall()
  if any(r[0]=='table' and r[3] and 'CREATE VIRTUAL TABLE' in r[3].upper() for r in schema):raise RecoveryMismatch('unsupported virtual table')
  tables={}
  for typ,name,_,sql in schema:
   if typ!='table':continue
   cur=db.execute('SELECT * FROM '+q(name));cols=[d[0] for d in cur.description]; rows=cur.fetchmany(100001)
   if len(rows)>100000:raise RecoveryMismatch('fixture row limit')
   rowhash=sorted(digest([typed(v) for v in row]) for row in rows)
   tables[name]={'columns':cols,'count':len(rows),'rows_sha256':digest(rowhash)}
  meta=db.execute('SELECT schema_version,db_mode FROM db_metadata').fetchall()
  if meta!=[('0.2.1-provisional','SYNTHETIC_ISOLATED')]:raise RecoveryMismatch('not expected synthetic baseline')
  snapshot={'schema_sha256':digest(schema),'schema_objects':[[r[0],r[1]] for r in schema],'tables':tables,'user_version':db.execute('PRAGMA user_version').fetchone()[0],'application_id':db.execute('PRAGMA application_id').fetchone()[0],'metadata':[list(x) for x in meta]}
  db.rollback();return snapshot

def compare(expected,actual):
 differences=[]
 for key in ('schema_sha256','schema_objects','user_version','application_id','metadata'):
  if expected[key]!=actual[key]:differences.append(key)
 for name in sorted(set(expected['tables'])|set(actual['tables'])):
  if expected['tables'].get(name)!=actual['tables'].get(name):differences.append('table:'+name)
 if differences:raise RecoveryMismatch('snapshot mismatch: '+', '.join(differences))
 return True

def verify(path,expected):return compare(expected,capture(path))

if __name__=='__main__':
 import argparse,sys
 p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
 for name in ('capture','compare'):
  sub=s.add_parser(name);sub.add_argument('database');sub.add_argument('snapshot')
 args=p.parse_args()
 try:
  if args.command=='capture':Path(args.snapshot).write_text(json.dumps(capture(args.database),indent=2)+'\n');print('Captured independent QA snapshot')
  else:verify(args.database,json.loads(Path(args.snapshot).read_text()));print('PASS: expected logical snapshot matched')
 except (RecoveryMismatch,sqlite3.DatabaseError,OSError,ValueError) as e:print('FAIL:',e,file=sys.stderr);sys.exit(1)
