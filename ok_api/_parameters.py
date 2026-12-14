"""Convert REST parameters to their exact, unsigned form values."""

import json

_CSV_PARAMS = {
    'users.getInfo': {'uids', 'fields'},
    'photosV2.getUploadUrl': {'sizes'},
    'video.update': {'tags'},
}
_JSON_PARAMS = {
    'mediatopic.post': {'attachment'},
    'photosV2.commit': {'photos'},
}
_RESERVED = {
    'method',
    'sig',
    'access_token',
    'session_key',
    'application_key',
    'application_secret_key',
    'session_secret_key',
}


def _scalar(value):
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, bytes):
        return value.decode('utf-8')
    if isinstance(value, (str, int, float)):
        return str(value)
    raise TypeError('Expected a scalar value')


def normalize_params(method, params):
    result = {}
    for name, value in params.items():
        if name in _RESERVED:
            raise ValueError(f'{name} is managed by OkApi')
        if value is None:
            continue
        try:
            if name in _CSV_PARAMS.get(method, ()) and isinstance(value, (list, tuple)):
                result[name] = ','.join(_scalar(item) for item in value)
            elif name in _JSON_PARAMS.get(method, ()) and isinstance(value, (dict, list, tuple)):
                result[name] = json.dumps(
                    value, ensure_ascii=False, separators=(',', ':'), allow_nan=False
                )
            else:
                result[name] = _scalar(value)
        except (ValueError, TypeError) as exc:
            raise TypeError(
                f'Cannot encode {method} parameter {name}. Pass a formatted string.'
            ) from exc
    return result
