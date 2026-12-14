"""Run the public examples with fake credentials, in-memory files and no network."""

import json
from io import BytesIO
from unittest.mock import patch

from examples import photos_upload, simple_request, video_upload
from ok_api import UploadVideoError
from tests.helpers import HttpTestCase, reply

URL = 'https://uploads.invalid/send'
VIDEO = {'upload_url': URL, 'video_id': 123}


@patch.dict(
    'os.environ', OK_ACCESS_TOKEN='token', OK_APPLICATION_KEY='key', OK_APPLICATION_SECRET_KEY='secret'
)
class ExampleTest(HttpTestCase):
    def test_friends(self):
        self.send.return_value = reply(['1'])
        with patch('builtins.print') as output:
            simple_request.main()
        output.assert_called_once_with(['1'])

    def run_photo_example(self, commits, group_id=None):
        self.send.side_effect = [
            reply({'upload_url': URL, 'photo_ids': ['one', 'two']}),
            reply({'photos': {'one': {'token': 'a'}, 'two': {'token': 'b'}}}),
            *commits,
        ]
        with patch('builtins.print'), patch(
            'ok_api.ok_upload.open', create=True, side_effect=[BytesIO(b'1'), BytesIO(b'2')]
        ):
            photos_upload.main(group_id)

    def test_album_checks_each_commit(self):
        success = reply({'photos': [{'status': 'SUCCESS', 'assigned_photo_id': '42'}]})
        self.run_photo_example([success, success])
        self.assertEqual(self.form(2)['token'], ['a'])
        self.assertEqual(self.form(3)['token'], ['b'])
        with self.assertRaises(RuntimeError):
            self.run_photo_example([success, reply({'photos': [{'status': 'FAILURE'}]})])

    def test_group_topic_uses_tokens_without_commit(self):
        self.run_photo_example([reply('topic-id')], group_id='123')
        self.assertEqual(self.send.call_count, 3)
        self.assertEqual(self.form(0)['gid'], ['123'])
        self.assertEqual(self.form()['method'], ['mediatopic.post'])
        attachment = json.loads(self.form()['attachment'][0])
        self.assertEqual(attachment['media'][0]['list'], [{'id': 'a'}, {'id': 'b'}])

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
