"""Servidor WSGI para a demonstração e ensaios HTTP locais."""
import os
from waitress import serve
from app import create_app

if __name__=='__main__':
    port=int(os.environ.get('PORT','5000'))
    print(f'Vitalize disponível em http://127.0.0.1:{port}',flush=True)
    serve(create_app(),host='127.0.0.1',port=port,threads=16,
          max_request_body_size=16384,expose_tracebacks=False)
