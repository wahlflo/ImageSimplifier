import json
import unittest
from http.client import HTTPConnection, HTTPResponse
from threading import Thread

from image_simplifier.png_codec import decode_png, encode_png
from image_simplifier.web_server import HOST, MAX_STORED_IMAGES, SimplifierServer
from tests.image_factory import image_from_rows

COLORS = {"R": (200, 0, 0, 255), "B": (0, 0, 200, 255), ".": (0, 0, 0, 0)}
IMAGE = image_from_rows(["RRRRRRRRBBBBBBBB...."] * 2, COLORS)


class WebServerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.server = SimplifierServer()
        thread = Thread(target=self.server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request(
        self, method: str, path: str, body: bytes | None = None
    ) -> tuple[HTTPResponse, bytes]:
        connection = HTTPConnection(HOST, self.server.server_port, timeout=10)
        self.addCleanup(connection.close)
        connection.request(method, path, body)
        response = connection.getresponse()
        return response, response.read()

    def upload(self) -> str:
        response, body = self.request("POST", "/api/images", encode_png(IMAGE))
        self.assertEqual(response.status, 201)
        return json.loads(body)["id"]

    def test_user_interface_is_served(self) -> None:
        for path in ("/", "/app.js", "/style.css"):
            with self.subTest(path=path):
                response, body = self.request("GET", path)
                self.assertEqual(response.status, 200)
                self.assertTrue(body)

    def test_other_files_are_not_served(self) -> None:
        response, _ = self.request("GET", "/../web_server.py")
        self.assertEqual(response.status, 404)

    def test_result(self) -> None:
        response, body = self.request("GET", f"/api/result.png?id={self.upload()}")
        self.assertEqual(response.status, 200)
        self.assertEqual(response.headers["X-Color-Count"], "2")
        self.assertEqual(decode_png(body), IMAGE)

    def test_result_in_random_colors(self) -> None:
        path = f"/api/result.png?id={self.upload()}&seed=1"
        response, body = self.request("GET", path)
        self.assertEqual(response.status, 200)
        self.assertNotEqual(decode_png(body), IMAGE)

    def test_settings_are_applied(self) -> None:
        path = f"/api/result.png?id={self.upload()}&tolerance=0"
        response, body = self.request("GET", path)
        self.assertEqual(response.status, 400)
        self.assertIn("tolerance", json.loads(body)["error"])

    def test_invalid_upload(self) -> None:
        response, body = self.request("POST", "/api/images", b"not a png")
        self.assertEqual(response.status, 400)
        self.assertIn("PNG", json.loads(body)["error"])

    def test_oldest_images_are_discarded(self) -> None:
        image_ids = [self.upload() for _ in range(MAX_STORED_IMAGES + 1)]
        oldest, _ = self.request("GET", f"/api/result.png?id={image_ids[0]}")
        newest, _ = self.request("GET", f"/api/result.png?id={image_ids[-1]}")
        self.assertEqual((oldest.status, newest.status), (404, 200))


if __name__ == "__main__":
    unittest.main()
