import re
from hashlib import md5

import requests

from .ok_exceptions import ApiError


def _parse_response(response, method, *, expect_json=True):
    """Check HTTP and OK errors even if only one of the header and body is present."""
    data = None
    invalid_json = False
    if response.content:
        try:
            data = response.json()
        except ValueError:
            invalid_json = True

    fields = data if isinstance(data, dict) else {}
    code = fields.get('error_code') or response.headers.get('invocation-error')
    if isinstance(code, str) and code.isdecimal():
        code = int(code)
    if code:
        # Error descriptions can echo signed URLs or request parameters. Keep
        # only the symbolic OK error name in the printable exception.
        name = re.match(r'^([A-Z][A-Z0-9_]+)(?:\s*:|$)', str(fields.get('error_msg', '')))
        message = name.group(1) if name else 'OK API error'
        raise ApiError(message, code=code, method=method, data=fields.get('error_data'),
                       status_code=response.status_code)
    if not response.ok:
        raise ApiError(f'HTTP {response.status_code}', method=method, status_code=response.status_code)
    if expect_json and invalid_json:
        raise ApiError('Invalid JSON response', method=method, status_code=response.status_code)
    return data


class OkApi:
    """Основной класс для работы с REST API OK"""

    def __init__(self, access_token, application_key, application_secret_key, *, raise_on_api_error=False):
        """
        Parameters:
            access_token (str): Токен доступа
            application_key (str): Публичный ключ приложения
            application_secret_key (str): Секретный ключ приложения
            raise_on_api_error (bool): Вызывать ApiError при ошибке ОК даже при HTTP 200

        """
        self.__API_URL = 'https://api.ok.ru/fb.do'
        self.__access_token = access_token
        self.__application_key = application_key
        self.__application_secret_key = application_secret_key
        self.__raise_on_api_error = raise_on_api_error
        self.__methods = None

    @property
    def http(self):
        return requests.Session()

    @property
    def __get_session_secret_key(self):
        return md5('{}{}'.format(self.__access_token,
                                 self.__application_secret_key).encode('utf-8')).hexdigest().lower()

    def __signature(self, params):
        params = ''.join(['{}={}'.format(key, params[key]) for key in sorted(params.keys())])
        return md5('{}{}'.format(params, self.__get_session_secret_key).encode('utf-8')).hexdigest().lower()

    def __getattr__(self, item):
        ok_api = OkApi(access_token=self.__access_token,
                       application_key=self.__application_key,
                       application_secret_key=self.__application_secret_key,
                       raise_on_api_error=self.__raise_on_api_error)
        ok_api.__methods = self.__methods + '.' + item if self.__methods else item
        return ok_api

    def __call__(self, *args, **kwargs):
        return self._request(self.__methods, kwargs)

    def _request(self, method, kwargs, *, return_json=False):
        params = {
            'application_key': self.__application_key,
            'method': method
        }
        params.update(kwargs)
        params['sig'] = self.__signature(params)
        params['access_token'] = self.__access_token
        req = self.http.post(self.__API_URL, data=params, timeout=30)
        if return_json or self.__raise_on_api_error or not req.ok:
            data = _parse_response(req, method)
            if return_json:
                return data
        return req
