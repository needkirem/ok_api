from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from traceback import format_exception
from unittest.mock import patch

import requests

from examples import video_upload
from ok_api import ApiError, Upload, UploadPhotoError, UploadVideoError
from tests.helpers import HttpTestCase, reply


URL = 'https://uploads.invalid/send?sig=private'
VIDEO = {'upload_url': URL, 'video_id': 123}


def named_stream(name):
    stream = BytesIO(b'file contents')
    stream.name = name
    return stream


class VideoTest(HttpTestCase):
    def test_video_is_sent_to_the_returned_url(self):
        self.send.side_effect = [reply(VIDEO), reply()]
        stream = named_stream('clip.mp4')
        result = Upload(self.ok).video(stream, file_name='clip.mp4')
        self.assertEqual(self.send.call_count, 2)
        self.assertEqual(self.form(0)['method'], ['video.getUploadUrl'])
        request = self.request(1)
        self.assertEqual((request.method, request.url), ('POST', URL))
        self.assertTrue(request.headers['Content-Type'].startswith('multipart/form-data;'))
        self.assertEqual(request.body.count(b'filename='), 1)
        self.assertIn(b'name="data"; filename="clip.mp4"', request.body)
        self.assertIn(stream.getvalue(), request.body)
        self.assertNotIn(b'access_token', request.body)
        self.assertIsNotNone(self.send.call_args[1].get('timeout'))
        self.assertEqual(self.form(0)['file_size'], [str(len(stream.getvalue()))])
        self.assertEqual(result, {'upload_status': 200, 'video_id': 123})
        self.assertFalse(stream.closed)

    def test_path_size_and_name(self):
        self.send.side_effect = [reply(VIDEO), reply()]
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'source.mp4'
            path.write_bytes(b'1234')
            Upload(self.ok).video(path, 'clip.mp4')
        self.assertEqual(self.form(0)['file_size'], ['4'])
        self.assertEqual(self.form(0)['file_name'], ['clip.mp4'])
        self.assertNotIn(folder.encode(), self.request().body)

    def test_unknown_size_stream(self):
        class Stream:
            def read(self):
                return b'streamed'

        self.send.side_effect = [reply(VIDEO), reply()]
        Upload(self.ok).video(Stream(), 'clip.mp4')
        self.assertEqual(self.form(0)['file_size'], ['0'])
        self.assertIn(b'streamed', self.request().body)

    def test_missing_upload_metadata_stops_before_post(self):
        for payload in ({'upload_url': URL}, {'video_id': 1}, [], b'broken'):
            with self.subTest(payload=payload):
                self.send.reset_mock()
                self.send.return_value = reply(payload)
                with self.assertRaises(UploadVideoError):
                    Upload(self.ok).video(named_stream('video.mp4'), 'clip.mp4')
                self.assertEqual(self.send.call_count, 1)

    def test_partial_or_failed_upload_is_not_success(self):
        for status in (201, 403, 500):
            with self.subTest(status=status):
                self.send.side_effect = [reply(VIDEO), reply(b'private', status=status)]
                with self.assertRaises(UploadVideoError) as caught:
                    Upload(self.ok).video(named_stream('clip.mp4'), 'clip.mp4')
                self.assertNotIn('private', str(caught.exception))
                self.assertEqual(caught.exception.__cause__.status_code, status)

    def test_upload_timeout(self):
        timeout = requests.Timeout(URL)
        self.send.side_effect = [reply(VIDEO), timeout]
        with self.assertRaises(UploadVideoError) as caught:
            Upload(self.ok).video(named_stream('clip.mp4'), 'clip.mp4')
        error = caught.exception
        self.assertIs(error.cause, timeout)
        self.assertNotIn('private', ''.join(format_exception(type(error), error, None)))

    def test_example_only_publishes_a_complete_upload(self):
        for status in (200, 403, 500):
            with self.subTest(status=status), patch('ok_api.ok_upload.open', create=True) as opened:
                opened.return_value = BytesIO(b'video')
                self.send.reset_mock()
                self.send.side_effect = [reply(VIDEO), reply(status=status), reply()]
                if status == 200:
                    with patch('builtins.print'):
                        video_upload.main()
                    self.assertEqual(self.send.call_count, 3)
                    self.assertEqual(self.form()['method'], ['video.update'])
                    self.assertEqual(self.form()['vid'], ['123'])
                else:
                    with self.assertRaises(UploadVideoError):
                        video_upload.main()
                    self.assertEqual(self.send.call_count, 2)
                self.assertTrue(opened.return_value.closed)


class UploadErrorTest(HttpTestCase):
    def test_both_stages_always_check_api_errors(self):
        upload = Upload(self.ok)
        for method, exc, args in ((upload.photo, UploadPhotoError, ('photo.jpg',)),
                                  (upload.video, UploadVideoError, ('clip.mp4', 'clip.mp4'))):
            for stage in (1, 2):
                with self.subTest(method=method.__name__, stage=stage):
                    error = reply({'error_code': 10, 'error_msg': 'denied', 'upload_url': URL})
                    self.send.side_effect = [reply(VIDEO)] * (stage - 1) + [error]
                    with self.assertRaises(exc) as caught:
                        method(named_stream(args[0]), *args[1:])
                    self.assertIsInstance(caught.exception.cause, ApiError)
                    self.assertEqual(caught.exception.cause.code, 10)

    def test_photo_invalid_response(self):
        for failure in (reply(b'broken'), reply(b'', status=500), reply(headers={'invocation-error': '10'})):
            with self.subTest(status=failure.status_code):
                self.send.side_effect = [reply({'upload_url': URL}), failure]
                with self.assertRaises(UploadPhotoError):
                    Upload(self.ok).photo(named_stream('photo.jpg'))

    def test_photo_success_preserves_dictionary(self):
        result = {'photos': {'one': {'token': 'abc'}}}
        self.send.side_effect = [reply({'upload_url': URL}), reply(result)]
        self.assertEqual(Upload(self.ok).photo(named_stream('photo.jpg')), result)
