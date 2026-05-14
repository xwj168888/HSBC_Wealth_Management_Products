#!/usr/bin/env python3
"""
Simple HTTP server for the HSBC structured products web app.
- Serves static files from the project directory
- POST /api/import-all: accepts master PDF, runs full pipeline, returns results
- GET /api/status: returns current product counts

Usage: python server.py [port]
Default port: 8080
"""

import http.server
import json
import os
import sys
import tempfile
import cgi
import io
from datetime import date
from pathlib import Path

PROJECT_DIR = Path(r"f:\claude-code-project\2026\汇丰中国结构性存款产品项目")
INDEX_HTML = PROJECT_DIR / "index.html"
PRODUCTS_JSON = PROJECT_DIR / "products_data.json"


class APIHandler(http.server.SimpleHTTPRequestHandler):
    """Custom handler that serves static files and provides API endpoints."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PROJECT_DIR), **kwargs)

    def do_GET(self):
        """Serve static files or API status."""
        if self.path == '/api/status':
            self.send_json(self.get_status())
            return
        super().do_GET()

    def do_POST(self):
        """Handle API endpoints."""
        if self.path == '/api/import-all':
            self.handle_import_all()
            return
        self.send_error(404)

    def handle_import_all(self):
        """Receive master PDF, run full pipeline, return results."""
        try:
            # Parse multipart form data
            content_type = self.headers.get('Content-Type', '')
            if 'multipart/form-data' not in content_type:
                self.send_json({'error': 'Expected multipart/form-data'}, status=400)
                return

            # Read the uploaded file
            form = cgi.FieldStorage(
                fp=self.rfile,
                headers=self.headers,
                environ={'REQUEST_METHOD': 'POST',
                         'CONTENT_TYPE': content_type}
            )

            file_item = form['file'] if 'file' in form else None
            if not file_item or not file_item.filename:
                self.send_json({'error': 'No file uploaded'}, status=400)
                return

            # Save to temp file
            suffix = os.path.splitext(file_item.filename)[1] or '.pdf'
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(file_item.file.read())
                tmp_path = tmp.name

            # Also save as the master catalog for future use
            master_path = PROJECT_DIR / "product.pdf"
            import shutil
            shutil.copy(tmp_path, str(master_path))
            print(f"Saved master catalog: {master_path}")

            # Run pipeline
            print("Starting full pipeline...")
            import full_pipeline
            result = full_pipeline.main(catalog_path=master_path, download=True)
            print("Pipeline complete")

            # Read current stats
            status = self.get_status()
            status['success'] = True
            status['message'] = f'导入完成: {status["available"]} 个可投资产品'

            self.send_json(status)

            # Cleanup temp file
            try:
                os.unlink(tmp_path)
            except Exception:
                pass

        except Exception as e:
            import traceback
            traceback.print_exc()
            self.send_json({'error': str(e)}, status=500)

    def get_status(self):
        """Get current product counts."""
        try:
            with open(PRODUCTS_JSON, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return {
                'total': data.get('total', 0),
                'available': data.get('available', 0),
                'unavailable': data.get('unavailable', 0),
                'generated': data.get('generated', ''),
            }
        except Exception:
            return {'total': 0, 'available': 0, 'unavailable': 0, 'generated': ''}

    def send_json(self, data, status=200):
        """Send JSON response."""
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', len(body))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        """Suppress default logging for cleaner output."""
        if '/api/' in str(args[0]) or args[0].startswith('POST'):
            print(f"[API] {args[0]}")
        else:
            super().log_message(format, *args)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    server = http.server.HTTPServer(('0.0.0.0', port), APIHandler)
    print(f"=" * 60)
    print(f"汇丰中国结构性存款产品 - Web Server")
    print(f"Open: http://localhost:{port}/")
    print(f"API:  http://localhost:{port}/api/status")
    print(f"API:  POST http://localhost:{port}/api/import-all")
    print(f"Press Ctrl+C to stop")
    print(f"=" * 60)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")


if __name__ == '__main__':
    main()
