"""Point d'entrée du site en ligne : Railway lance « gunicorn main:app »."""
from app import create_app

app = create_app()
