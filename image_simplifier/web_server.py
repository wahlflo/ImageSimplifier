"""Local web server that provides the graphical user interface."""

import json
import secrets
from collections import OrderedDict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qsl, urlsplit

from image_simplifier.png_codec import decode_png, encode_png
from image_simplifier.random_palette import create_random_palette
from image_simplifier.raster_image import RasterImage
from image_simplifier.simplifier import SimplifiedImage, SimplifierSettings, simplify

HOST = "127.0.0.1"
MAX_UPLOAD_BYTES = 100 * 1024 * 1024
MAX_STORED_IMAGES = 4

_STATIC_DIRECTORY = Path(__file__).parent / "static"
_STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}


class UnknownImageError(LookupError):
    """Raised when an image was never uploaded or has been discarded."""


class ImageSession:
    """Keeps recently uploaded images and the most recent simplification."""

    def __init__(self) -> None:
        self._images: OrderedDict[str, RasterImage] = OrderedDict()
        self._latest_key: tuple[str, SimplifierSettings] | None = None
        self._latest_result: SimplifiedImage | None = None
        self._lock = Lock()

    def add(self, image: RasterImage) -> str:
        """Store an image and return its id."""
        image_id = secrets.token_hex(8)
        with self._lock:
            self._images[image_id] = image
            if len(self._images) > MAX_STORED_IMAGES:
                self._images.popitem(last=False)
        return image_id

    def simplify(self, image_id: str, settings: SimplifierSettings) -> SimplifiedImage:
        """Simplify a stored image; repeated calls reuse the latest result."""
        key = (image_id, settings)
        with self._lock:
            if image_id not in self._images:
                raise UnknownImageError("Please open the image again.")
            if self._latest_result is None or self._latest_key != key:
                self._latest_result = simplify(self._images[image_id], settings)
                self._latest_key = key
            return self._latest_result


class SimplifierServer(ThreadingHTTPServer):
    """HTTP server that is only reachable from this computer."""

    daemon_threads = True

    def __init__(self, port: int = 0) -> None:
        super().__init__((HOST, port), _RequestHandler)
        self.session = ImageSession()

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self.server_port}/"


class _RequestHandler(BaseHTTPRequestHandler):
    server: SimplifierServer

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path in _STATIC_FILES:
            self._send_static_file(url.path)
        elif url.path == "/api/result.png":
            self._send_result(dict(parse_qsl(url.query)))
        else:
            self._send_error_message(HTTPStatus.NOT_FOUND, "Not found.")

    def do_POST(self) -> None:
        if urlsplit(self.path).path == "/api/images":
            self._receive_image()
        else:
            self._send_error_message(HTTPStatus.NOT_FOUND, "Not found.")

    def log_message(self, format: str, *args: object) -> None:
        """Keep the console clean."""

    def _receive_image(self) -> None:
        size = int(self.headers.get("Content-Length", 0))
        if size > MAX_UPLOAD_BYTES:
            self.close_connection = True
            self._send_error_message(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "The file is too large."
            )
            return
        try:
            image = decode_png(self.rfile.read(size))
        except ValueError as error:
            self._send_error_message(HTTPStatus.BAD_REQUEST, str(error))
            return
        self._send_json(HTTPStatus.CREATED, {"id": self.server.session.add(image)})

    def _send_result(self, query: dict[str, str]) -> None:
        try:
            settings = _parse_settings(query)
            seed = int(query["seed"]) if "seed" in query else None
            result = self.server.session.simplify(query.get("id", ""), settings)
        except ValueError as error:
            self._send_error_message(HTTPStatus.BAD_REQUEST, str(error))
            return
        except UnknownImageError as error:
            self._send_error_message(HTTPStatus.NOT_FOUND, str(error))
            return

        palette = None
        if seed is not None:
            palette = create_random_palette(result.color_count, seed)
        self._send(
            HTTPStatus.OK,
            "image/png",
            encode_png(result.render(palette)),
            {"X-Color-Count": str(result.color_count)},
        )

    def _send_static_file(self, path: str) -> None:
        file_name, content_type = _STATIC_FILES[path]
        content = (_STATIC_DIRECTORY / file_name).read_bytes()
        self._send(HTTPStatus.OK, content_type, content)

    def _send_error_message(self, status: HTTPStatus, message: str) -> None:
        self._send_json(status, {"error": message})

    def _send_json(self, status: HTTPStatus, content: dict[str, str]) -> None:
        self._send(status, "application/json", json.dumps(content).encode())

    def _send(
        self,
        status: HTTPStatus,
        content_type: str,
        body: bytes,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)


def _parse_settings(query: dict[str, str]) -> SimplifierSettings:
    defaults = SimplifierSettings()
    return SimplifierSettings(
        tolerance=float(query.get("tolerance", defaults.tolerance)),
        edge_reach=int(query.get("edge_reach", defaults.edge_reach)),
        min_region_size=int(query.get("min_region_size", defaults.min_region_size)),
        alpha_threshold=int(query.get("alpha_threshold", defaults.alpha_threshold)),
    )
