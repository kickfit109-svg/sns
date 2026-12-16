"""本番用エントリポイント: gunicorn 'reserve.wsgi:app'"""
from .app import create_app

app = create_app()
