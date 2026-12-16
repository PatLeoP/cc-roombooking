"""Isolated real HTTP server for browser acceptance; never opens application data."""
from pathlib import Path
import tempfile
import uvicorn
from booking_app.config import Settings
from booking_app.main import create_app

if __name__ == '__main__':
    Path('.cache').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='browser-', dir='.cache') as folder:
        app = create_app(Settings(environment='test', sqlite_path=str(Path(folder) / 'bookings.sqlite')))
        uvicorn.run(app, host='127.0.0.1', port=8765, proxy_headers=False)
