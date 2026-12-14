from common import *
import threading, socket
from werkzeug.serving import make_server
from datetime import datetime
port=5020 if '--presentation' in sys.argv else 5010
for n in range(port,port+4):
    with socket.socket() as s:
        if s.connect_ex(('127.0.0.1',n))==0:
            sys.exit(f'Port {n} already in use. Check existing demo windows.')
folder=here/datetime.now().strftime('run-%Y%m%d-%H%M%S-%f')
shutil.copytree(here/(here/'snapshot.txt').read_text(),folder)
app=init(folder)
from app import create_app
servers=[]
for i,label in enumerate(['Coordinator','Director','Volunteer','Public']):
    n=port+i
    a=create_app('development') if i else app
    a.config.update(SESSION_COOKIE_NAME=f'psu_demo_{n}',REMEMBER_COOKIE_NAME=f'psu_remember_{n}',DEBUG=False,MAIL_SUPPRESS_SEND=True)
    servers.append(make_server('127.0.0.1',n,a,threaded=True))
    print(label,f'http://127.0.0.1:{n}/'+('auth/login' if i<3 else 'public/proposals/'+(here/'token.txt').read_text()),flush=True)
print('Keep open during the demo. Ctrl+C stops this run. Each launch starts fresh.',flush=True)
for server in servers[:-1]:
    threading.Thread(target=server.serve_forever,daemon=True).start()
servers[-1].serve_forever()

