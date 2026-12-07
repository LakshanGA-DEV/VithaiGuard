"""Check complete package file coverage and SHA-256 before execution."""
import hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def files():
    return {p.relative_to(ROOT).as_posix():p for p in ROOT.rglob('*') if p.is_file() and p.name!='SHA256SUMS.txt' and not any(x in ('__pycache__','.venv') for x in p.relative_to(ROOT).parts) and p.suffix!='.pyc'}
def main():
    expected={}
    for line in (ROOT/'SHA256SUMS.txt').read_text().splitlines():
        h,k=line.split('  ',1)
        if k in expected:raise ValueError('duplicate manifest entry '+k)
        expected[k]=h
    actual=files()
    if set(actual)!=set(expected):raise ValueError('coverage mismatch: missing='+str(sorted(set(expected)-set(actual)))+' extra='+str(sorted(set(actual)-set(expected))))
    mismatches=[k for k,p in actual.items() if hashlib.sha256(p.read_bytes()).hexdigest()!=expected[k]]
    if mismatches:raise ValueError('checksum mismatch: '+str(mismatches))
    print(f'PASS: {len(actual)}/{len(expected)} file checksums; complete coverage')
if __name__=='__main__':main()
