# Isi file WSGI di tab "Web" PythonAnywhere (ganti USERNAME dengan username PythonAnywhere Anda).
import sys

PROJECT = "/home/USERNAME/adf-concept"
if PROJECT not in sys.path:
    sys.path.insert(0, PROJECT)

from app import app as application  # noqa: E402
