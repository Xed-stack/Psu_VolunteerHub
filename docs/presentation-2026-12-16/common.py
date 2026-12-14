import sys,os,secrets,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
sys.path.insert(0,str(root))
def init(folder):
    dbfile=folder/'demo.db'
    os.environ.update(APP_ENV='development',DATABASE_URL='sqlite:///'+dbfile.as_posix(),PRIVATE_UPLOAD_FOLDER=str(folder/'uploads'),MAIL_SUPPRESS_SEND='true',SECRET_KEY=secrets.token_hex(32),MAIL_SERVER='127.0.0.1',MAIL_PORT='1')
    from app import create_app
    from app.models import db
    app=create_app('development')
    with app.app_context():
        assert Path(db.engine.url.database).resolve()==dbfile and Path(app.config['PRIVATE_UPLOAD_FOLDER'])==folder/'uploads'
    app.config.update(DEBUG=False,MAIL_SUPPRESS_SEND=True)
    return app
if __name__=='__main__':
    base=here/'base'
    base.mkdir()
    app=init(base)
    with app.app_context():
        from app.seed_2026 import *
        print(seed_year_2026(str(base/'demo.db')))

