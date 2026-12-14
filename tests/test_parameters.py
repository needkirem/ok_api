import json
from hashlib import md5
from urllib.parse import parse_qsl

from ok_api import OkApi
from tests.helpers import HttpTestCase


class ParametersTest(HttpTestCase):
    def assert_signed_form(self, signing_key, token='token'):
        pairs = parse_qsl(self.request().body, keep_blank_values=True)
        params = dict(pairs)
        self.assertEqual(len(params), len(pairs), 'duplicate form parameters')
        self.assertNotIn('session_key', params)
        self.assertEqual(params.pop('access_token', None), token)
        signature = params.pop('sig')
        raw = ''.join(f'{key}={value}' for key, value in sorted(params.items()))
        self.assertEqual(signature, md5((raw + signing_key).encode()).hexdigest())
        return params

    def test_csv_and_optional_values(self):
        self.ok.users.getInfo(
            uids=[1, 2],
            fields=('name', 'pic128x128'),
            emptyPictures=False,
            optional=None,
            zero=0,
            blank='',
        )
        params = self.assert_signed_form(md5(b'tokensecret').hexdigest())
        self.assertEqual(
            params,
            {
                'method': 'users.getInfo',
                'application_key': 'key',
                'uids': '1,2',
                'fields': 'name,pic128x128',
                'emptyPictures': 'false',
                'zero': '0',
                'blank': '',
            },
        )

    def test_attachment_and_preformatted_json(self):
        attachment = {'media': [{'type': 'text', 'text': 'Привет + 1 & 2', 'flag': False}]}
        encoded = json.dumps(attachment, ensure_ascii=False, indent=2)
        for value in (attachment, encoded):
            with self.subTest(value=value):
                self.ok.mediatopic.post(attachment=value)
                params = self.assert_signed_form(md5(b'tokensecret').hexdigest())
                self.assertEqual(json.loads(params['attachment']), attachment)
                if isinstance(value, str):
                    self.assertEqual(params['attachment'], value)

    def test_unsupported_collection_fails_before_network(self):
        for method, name, value in (
            (self.ok.future.method, 'uids', [1]),
            (self.ok.users.getInfo, 'uids', [[1, 2]]),
            (self.ok.users.getInfo, 'uids', {'id': 42}),
            (self.ok.mediatopic.post, 'attachment', {'media': {1, 2}}),
        ):
            with self.subTest(value=value), self.assertRaisesRegex(TypeError, name):
                method(**{name: value})
        self.send.assert_not_called()

    def test_sessionless_method(self):
        client = OkApi(None, 'key', 'secret')
        client.events.updates(count=5)
        self.assertEqual(self.form()['sig'], ['1e78dcc053acf68c9f0633df5abd9aac'])
        self.assert_signed_form('secret', token=None)

    def test_precomputed_session_key_signs_new_methods(self):
        client = OkApi('token', 'key', session_secret_key='session-secret')
        client.future.newMethod(text='A + Б & В')
        params = self.assert_signed_form('session-secret')
        self.assertEqual(params['method'], 'future.newMethod')
        self.assertNotIn('session_secret_key', params)

    def test_contradictory_credentials(self):
        for token, app_secret, session_secret in (
            (None, None, 'session'),
            (None, None, None),
            ('token', None, None),
            ('token', 'secret', 'session'),
            ('', 'secret', None),
            (None, 'secret', 'session'),
        ):
            with self.subTest(token=token), self.assertRaises(ValueError):
                OkApi(token, 'key', app_secret, session_secret_key=session_secret)
        self.send.assert_not_called()

    def test_auth_parameters_cannot_override_signature(self):
        for name in (
            'access_token',
            'session_key',
            'sig',
            'application_key',
            'method',
            'application_secret_key',
            'session_secret_key',
        ):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                self.ok.users.getInfo(**{name: 'other'})
        self.send.assert_not_called()
