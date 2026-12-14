from unittest.mock import patch

import requests

from ok_api import OkApi
from tests.helpers import HttpTestCase, reply


class SessionTest(HttpTestCase):
    def test_client_reuses_and_closes_its_session(self):
        with patch('requests.Session', wraps=requests.Session) as create:
            with OkApi('token', 'key', 'secret') as ok:
                session = ok.http
                self.assertIsNot(session, self.ok.http)
                close = patch.object(session, 'close', wraps=session.close)
                closed = close.start()
                self.addCleanup(close.stop)
                friends = ok.friends
                friends.get()
                friends.getOnline()
                self.assertEqual(self.form(0)['method'], ['friends.get'])
                self.assertEqual(self.form(1)['method'], ['friends.getOnline'])
                create.assert_called_once_with()
            closed.assert_called_once_with()

    def test_caller_owns_supplied_session(self):
        with requests.Session() as session, patch.object(session, 'close') as close:
            with OkApi(None, 'key', 'secret', session=session, timeout=90) as ok:
                self.assertIs(ok.http, session)
                ok.events.updates(timeout=60)
                self.assertEqual(self.form()['timeout'], ['60'])
                self.assertEqual(self.send.call_args[1]['timeout'], 90)
            close.assert_not_called()

    def test_private_attributes_are_not_api_methods(self):
        for obj in (self.ok, self.ok.users):
            with self.assertRaises(AttributeError):
                getattr(obj, '_Upload__http')
        self.send.assert_not_called()

    def test_legacy_positional_argument_warns_and_is_ignored(self):
        with self.assertWarns(DeprecationWarning):
            self.ok.friends.get('unused', sort_type='PRESENT')
        self.assertNotIn('unused', self.request().body)
        self.assertEqual(self.form()['sort_type'], ['PRESENT'])

    def test_explicit_retries_only_for_known_reads(self):
        with OkApi('token', 'key', 'secret', retry_reads=True) as ok:
            self.send.side_effect = [requests.Timeout(), reply(['1'])]
            self.assertEqual(ok.friends.get().json(), ['1'])
            self.assertEqual(self.send.call_count, 2)
            for method in (ok.mediatopic.post, ok.photosV2.commit, ok.future.get, self.ok.friends.get):
                self.send.reset_mock()
                self.send.side_effect = requests.ConnectionError()
                with self.assertRaises(requests.ConnectionError):
                    method()
                self.send.assert_called_once()
