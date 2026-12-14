import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs

from requests import Response

from ok_api import OkApi


def reply(body=b'', status=200, headers=None):
    response = Response()
    response.status_code = status
    response._content = body if isinstance(body, bytes) else json.dumps(body).encode()
    response.headers.update(headers or {})
    return response


class HttpTestCase(unittest.TestCase):
    def setUp(self):
        self.ok = OkApi('token', 'key', 'secret')
        self.addCleanup(self.ok.close)
        # Inspect the final request, including requests' form and multipart encoding.
        transport = patch('requests.Session.send', return_value=reply({}))
        self.send = transport.start()
        self.addCleanup(transport.stop)

    def request(self, index=-1):
        return self.send.call_args_list[index][0][0]

    def form(self, index=-1):
        return parse_qs(self.request(index).body, keep_blank_values=True)
