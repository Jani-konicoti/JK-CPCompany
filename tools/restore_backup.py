#!/usr/bin/env python3
"""Restore an operator-owned RC4 backup into a NEW directory; never overwrite data."""
import argparse,contextlib,json,os,re,shutil,sqlite3,sys,tempfile,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from office import git
from management import MAX_BACKUP

def restore(archive,destination):
    destination=Path(destination).absolute()
    if destination.exists() or destination.is_symlink():raise ValueError('Destinazione già esistente')
    destination.parent.mkdir(parents=True,exist_ok=True)
    archive=Path(archive)
    if archive.stat().st_size>MAX_BACKUP:raise ValueError('Archivio troppo grande')
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(dir=destination.parent,prefix='.office-restore-') as tmp:
        names=z.namelist()
        if len(set(names))!=len(names) or sum(x.file_size for x in z.infolist())>MAX_BACKUP:raise ValueError('Archivio non valido o troppo grande')
        manifest=json.loads(z.read('manifest.json'));projects=manifest['projects']
        if manifest['format']!=1 or manifest['mode'] not in ('demo','live') or not isinstance(projects,list):raise ValueError('Manifest non valido')
        if any(type(x['id']) is not int or x['id']<1 or x['file']!=f"{x['id']}.bundle" or not re.fullmatch('[a-f0-9]{40}',x['sha']) for x in projects):raise ValueError('Progetto non valido')
        expected={'manifest.json','office.sqlite3',*(x['file'] for x in projects)}
        if set(names)!=expected or len(expected)!=len(projects)+2:raise ValueError('File inattesi')
        base=Path(tmp)/'data';base.mkdir(mode=0o700);(base/'repos').mkdir(mode=0o700)
        db=base/'office.sqlite3';db.write_bytes(z.read('office.sqlite3'));os.chmod(db,0o600)
        with contextlib.closing(sqlite3.connect(db)) as c, c:
            if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Database danneggiato')
            if c.execute("SELECT value FROM settings WHERE key='mode'").fetchone()[0]!=manifest['mode']:raise ValueError('Modalità incoerente')
            if {r[0] for r in c.execute('SELECT id FROM projects')}!={x['id'] for x in projects}:raise ValueError('Progetti incoerenti')
            # Missing draft workspaces cannot be resumed. Quota setting is preserved.
            c.execute("UPDATE tasks SET status='blocked',result='Backup ripristinato: bozza non inclusa. Riprovare dal commit integrato.' WHERE status='running'")
            c.execute("UPDATE tasks SET run_id='',resume_draft=0 WHERE status!='done'")
            c.execute('DELETE FROM backups');c.execute("UPDATE settings SET value='0' WHERE key IN ('auto_backup','backup_attempt')")
        for item in projects:
            f=Path(tmp)/item['file'];f.write_bytes(z.read(item['file']));repo=base/'repos'/str(item['id']);git(base,'clone','--no-recurse-submodules','-b','ai-office-integration',str(f),str(repo),timeout=120)
            if git(repo,'rev-parse','HEAD')!=item['sha']:raise ValueError('Commit non corrispondente al manifest')
            git(repo,'remote','remove','origin')
        # Atomic publication of the new directory, without overwriting existing data.
        if destination.exists() or destination.is_symlink():raise ValueError('Destinazione già esistente')
        # Reserve final name, then replace only our own empty directory.
        destination.mkdir(mode=0o700)
        try:os.replace(base,destination)
        except Exception:destination.rmdir();raise
        return manifest['mode']

if __name__=='__main__':
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive');p.add_argument('destination');p.add_argument('--trusted-backup',action='store_true',required=True,help='Confermo che il backup proviene dal mio controller');a=p.parse_args();print('Ripristino completato, modalità:',restore(a.archive,a.destination))
