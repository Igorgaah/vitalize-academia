"""Servidor isolado de QA. As rotas /__qa nunca são registradas em serve.py."""
import sys
import os
import argparse
import json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from flask import request,send_file
from app import create_app
from waitress import serve

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--db',required=True);parser.add_argument('--port',type=int,default=5055);parser.add_argument('--axe');parser.add_argument('--results',required=True);parser.add_argument('--pid',required=True)
    args=parser.parse_args()
    app=create_app({'DATABASE':str(Path(args.db).resolve()),'DEMO':True,'SECRET_KEY':'isolated-ui-qa-only'})
    if args.axe:
        @app.get('/__qa/axe.js')
        def axe():return send_file(str(Path(args.axe).resolve()),mimetype='application/javascript')
        @app.get('/__qa/runner.js')
        def runner():return send_file(str(Path(__file__).parent/'axe_runner.js'),mimetype='application/javascript')
        @app.post('/__qa/results')
        def results():
            result=request.get_json();destination=Path(args.results);destination.mkdir(parents=True,exist_ok=True)
            name=str(result.get('view','unknown')).replace('/','_')
            (destination/(name+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
            return {'saved':True}
        @app.after_request
        def instrument(response):
            if request.path=='/' and response.status_code==200:
                response.direct_passthrough=False
                body=response.get_data(as_text=True).replace('</body>','<aside aria-label="Verificação de acessibilidade"><button id="qa-run" class="secondary">Auditar tela</button><output id="qa-results" aria-live="polite"></output></aside><script src="/__qa/axe.js"></script><script src="/__qa/runner.js"></script></body>')
                response.set_data(body)
            return response
    Path(args.pid).write_text(str(os.getpid()),encoding='ascii')
    print(f'QA local: http://127.0.0.1:{args.port}',flush=True)
    serve(app,host='127.0.0.1',port=args.port,threads=16,expose_tracebacks=False)
