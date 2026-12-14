from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import requests

from ok_api import OkApi, Upload, UploadPhotoError
from tests.helpers import HttpTestCase, reply

URL = 'https://uploads.invalid/photos'
RESULT = {'photos': {'one': {'token': 'a'}, 'two': {'token': 'b'}}}


class PhotoTest(HttpTestCase):
    def test_path_and_open_stream(self):
        self.send.side_effect = [reply({'upload_url': URL}), reply(RESULT)]
        stream = BytesIO(b'second')
        stream.name = r'C:\private\two.png'
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'one.jpg'
            path.write_bytes(b'first')
            with OkApi('token', 'key', 'secret', upload_timeout=42) as ok:
                result = Upload(ok).photo([path, stream], sizes=[5, 6])
        self.assertEqual(result, RESULT)
        self.assertEqual(self.form(0)['count'], ['2'])
        self.assertEqual(self.form(0)['sizes'], ['5,6'])
        self.assertEqual(self.send.call_args[1]['timeout'], 42)
        body = self.request().body
        self.assertIn(b'name="pic1"; filename="one.jpg"', body)
        self.assertIn(b'Content-Type: image/jpeg', body)
        self.assertIn(b'name="pic2"; filename="two.png"', body)
        self.assertIn(b'Content-Type: image/png', body)
        self.assertNotIn(folder.encode(), body)
        self.assertNotIn(b'private', body)
        self.assertFalse(stream.closed)

    def test_anonymous_stream(self):
        self.send.side_effect = [reply({'upload_url': URL}), reply({'photos': {'one': {'token': 'a'}}})]
        stream = BytesIO(b'png')
        Upload(self.ok).photo(stream, content_type='image/png')
        self.assertNotIn('content_type', self.form(0))
        self.assertIn(b'name="pic1"; filename="pic1.png"', self.request().body)
        self.assertIn(b'Content-Type: image/png', self.request().body)
        self.assertFalse(stream.closed)

    def test_count_is_checked_before_network(self):
        for photos, kwargs in (([], {}), ([BytesIO()], {'count': 2})):
            with self.assertRaises(ValueError):
                Upload(self.ok).photo(photos, **kwargs)
        self.send.assert_not_called()

    def test_failure_opening_next_file_releases_only_owned_files(self):
        owned = BytesIO()
        borrowed = BytesIO()
        with patch('ok_api.ok_upload.open', create=True, side_effect=[owned, FileNotFoundError()]):
            with self.assertRaises(FileNotFoundError):
                Upload(self.ok).photo(['one.jpg', borrowed, 'missing.jpg'])
        self.assertTrue(owned.closed)
        self.assertFalse(borrowed.closed)
        self.send.assert_not_called()

    def test_placeholders_encode_each_id(self):
        ids = ['one+/=', 'two &']
        self.send.side_effect = [
            reply({'upload_url': URL + '?ids=${photoIds}&sig=keep%2B', 'photo_ids': ids}),
            reply({'photos': {key: {'token': 'token'} for key in ids}}),
        ]
        Upload(self.ok).photo([BytesIO(), BytesIO()], placeholders=True)
        self.assertEqual(self.form(0)['placeholders'], ['true'])
        self.assertEqual(self.request().url, URL + '?ids=one%2B%2F%3D,two%20%26&sig=keep%2B')

    def test_invalid_photo_ids_stop_upload(self):
        for ids in (None, ['one'], ['one', 'one'], ['one', '']):
            with self.subTest(ids=ids):
                self.send.reset_mock()
                self.send.return_value = reply(
                    {'upload_url': URL + '?ids=${photoIds}', 'photo_ids': ids}
                )
                with self.assertRaises(UploadPhotoError):
                    Upload(self.ok).photo([BytesIO(), BytesIO()], placeholders=True)
                self.send.assert_called_once()

    def test_incomplete_upload_is_an_error(self):
        for photos in (
            {},
            {'one': {'token': 'a'}},
            {'one': {'token': 'a'}, 'two': {}},
            {'one': {'token': 'a'}, 'other': {'token': 'b'}},
        ):
            with self.subTest(photos=photos):
                self.send.side_effect = [
                    reply({'upload_url': URL, 'photo_ids': ['one', 'two']}),
                    reply({'photos': photos}),
                ]
                with self.assertRaises(UploadPhotoError):
                    Upload(self.ok).photo([BytesIO(), BytesIO()])

    def test_timeout_closes_owned_files(self):
        self.send.side_effect = [reply({'upload_url': URL}), requests.Timeout()]
        stream = BytesIO()
        with patch('ok_api.ok_upload.open', create=True, return_value=stream):
            with self.assertRaises(UploadPhotoError) as caught:
                Upload(self.ok).photo('one.jpg')
        self.assertTrue(stream.closed)
        self.assertIsInstance(caught.exception.cause, requests.Timeout)
