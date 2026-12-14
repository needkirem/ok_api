import requests

from ok_api import ApiError, OkApi
from tests.helpers import HttpTestCase, reply


class RequestTest(HttpTestCase):
    def test_dynamic_method_names(self):
        for name in ('friends.get', 'photosV2.getUploadUrl', 'vk.notifications.sendMessage'):
            with self.subTest(method=name):
                method = self.ok
                for part in name.split('.'):
                    method = getattr(method, part)
                method()
                self.assertEqual(self.form()['method'], [name])

    def test_friends_signature(self):
        self.ok.friends.get(sort_type='PRESENT')
        request = self.request()
        self.assertEqual((request.method, request.url), ('POST', 'https://api.ok.ru/fb.do'))
        self.assertEqual(request.headers['Content-Type'], 'application/x-www-form-urlencoded')
        self.assertEqual(
            self.form(),
            {
                'method': ['friends.get'],
                'application_key': ['key'],
                'access_token': ['token'],
                'sort_type': ['PRESENT'],
                'sig': ['917e6e67131b6a59f124b36719574838'],
            },
        )

    def test_photo_commit_special_characters(self):
        self.ok.photosV2.commit(photo_id='abc+/', token='a+b==')
        self.assertEqual(self.form()['photo_id'], ['abc+/'])
        self.assertEqual(self.form()['token'], ['a+b=='])

    def test_default_preserves_raw_response(self):
        response = reply({'error_code': 101}, headers={'invocation-error': '101'})
        self.send.return_value = response
        self.assertIs(self.ok.friends.get(), response)

    def test_http_failure_does_not_expose_raw_body(self):
        self.send.return_value = reply(b'gateway failure sig=private', status=502)
        with self.assertRaises(ApiError) as caught:
            self.ok.friends.get()
        self.assertNotIn('private', str(caught.exception))
        self.assertEqual(caught.exception.status_code, 502)
        self.assertIsNone(caught.exception.code)


class StrictModeTest(HttpTestCase):
    def setUp(self):
        super().setUp()
        self.ok = OkApi('token', 'key', 'secret', raise_on_api_error=True)

    def test_header_and_json_errors(self):
        body = {'error_code': 101, 'error_msg': 'PARAM_API_KEY', 'error_data': {'field': 'key'}}
        header = {'Invocation-Error': '101'}
        for payload, headers in ((body, header), (body, {}), (b'', header), (b'bad', header)):
            with self.subTest(payload=payload, headers=headers):
                self.send.return_value = reply(payload, headers=headers)
                with self.assertRaises(ApiError) as caught:
                    self.ok.friends.get()
                error = caught.exception
                self.assertEqual(
                    (error.code, error.status_code, error.method), (101, 200, 'friends.get')
                )
                if payload == body:
                    self.assertEqual(error.message, 'PARAM_API_KEY')
                    self.assertEqual(error.data, body['error_data'])

    def test_successful_json_and_empty_response(self):
        for payload in (['1', '2'], True, 0, 'ok', None, {'ok': 1}, b''):
            with self.subTest(payload=payload):
                response = reply(payload)
                self.send.return_value = response
                self.assertIs(self.ok.video.update(vid=1), response)

    def test_malformed_json(self):
        self.send.return_value = reply(b'<html>invalid</html>')
        with self.assertRaises(ApiError):
            self.ok.friends.get()

    def test_api_error_does_not_echo_credentials(self):
        self.send.return_value = reply(
            {
                'error_code': 104,
                'error_msg': 'PARAM_SIGNATURE : sig=private',
                'error_data': {'access_token': 'private'},
            }
        )
        with self.assertRaises(ApiError) as caught:
            self.ok.friends.get()
        self.assertEqual(caught.exception.message, 'PARAM_SIGNATURE')
        self.assertNotIn('private', repr(caught.exception))

    def test_transport_timeout_is_distinct_from_api_error(self):
        self.send.side_effect = requests.Timeout()
        with self.assertRaises(requests.Timeout):
            self.ok.friends.get()
