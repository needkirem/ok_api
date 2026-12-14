from contextlib import ExitStack, contextmanager
from mimetypes import guess_extension, guess_type
from ntpath import basename
from os import fsdecode
from urllib.parse import quote

from requests import RequestException
from requests.utils import super_len

from .ok_api import OkApi, _parse_response
from .ok_exceptions import ApiError, UploadPhotoError, UploadVideoError


@contextmanager
def _open_photos(photos, content_type):
    # Register each owned file before opening the next one.
    with ExitStack() as stack:
        files = []
        for index, photo in enumerate(photos, 1):
            if hasattr(photo, 'read'):
                stream = photo
                name = getattr(photo, 'name', None)
            else:
                stream = stack.enter_context(open(photo, 'rb'))
                name = photo
            filename = basename(fsdecode(name)) if name and not isinstance(name, int) else ''
            field = f'pic{index}'
            mime = content_type or guess_type(filename)[0] or 'image/jpeg'
            if not mime.startswith('image/') or not mime[6:] or any(ch.isspace() for ch in mime):
                raise ValueError('Expected an image MIME type')
            if not filename:
                filename = field + (guess_extension(mime) or '.img')
            files.append((field, (filename, stream, mime)))
        yield files


def _photo_url(answer, count, placeholders):
    url = answer['upload_url']
    ids = answer.get('photo_ids')
    if ids is not None or placeholders or '${photoIds}' in url:
        if (
            not isinstance(ids, list)
            or len(ids) != count
            or not all(isinstance(item, str) and item for item in ids)
            or len(set(ids)) != count
        ):
            raise UploadPhotoError('Invalid photo_ids for this batch')
    if '${photoIds}' in url:
        # Keep commas as separators and preserve the rest of the signed URL.
        return url.replace('${photoIds}', ','.join(quote(item, safe='') for item in ids))
    if placeholders:
        raise UploadPhotoError('Missing photoIds placeholder')
    return url


def _check_photos(result, count, ids):
    photos = result.get('photos') if isinstance(result, dict) else None
    if not isinstance(photos, dict) or len(photos) != count or (ids and set(photos) != set(ids)):
        raise UploadPhotoError('Incomplete photo upload')
    for photo in photos.values():
        token = photo.get('token') if isinstance(photo, dict) else None
        if not isinstance(token, str) or not token:
            raise UploadPhotoError('Missing photo token')


@contextmanager
def _upload_errors(error_type):
    try:
        yield
    except ApiError as exc:
        raise error_type(exc.message, cause=exc) from exc
    except RequestException as exc:
        # A requests error may contain the entire signed upload URL.
        raise error_type(type(exc).__name__, cause=exc) from None


class Upload:
    """Загрузка файлов с помощью API"""

    def __init__(self, ok_api):
        """
        Parameters:
            ok_api (OkApi): Объект OkApi

        """
        if not isinstance(ok_api, OkApi):
            raise TypeError('The argument must be of type OkApi')
        self.__ok_api = ok_api

    def _start_upload(self, method, params):
        answer = self.__ok_api._request(method, params, return_json=True)
        if not isinstance(answer, dict) or not answer.get('upload_url'):
            raise ApiError('Missing upload_url', method=method)
        return answer

    def photo(self, photos, album='', group_id='', *, content_type=None, **kwargs):
        """Загрузить один снимок или список путей и бинарных потоков.

        Для безымянного потока по умолчанию используется image/jpeg.
        Переданные пользователем потоки остаются открытыми.
        """
        photos = photos if isinstance(photos, list) else [photos]
        count = len(photos)
        if not count or str(kwargs.pop('count', count)) != str(count):
            raise ValueError('count must match a non-empty list of photos')
        params = {'count': count, 'aid': album or None, 'gid': group_id or None}
        params.update(kwargs)
        placeholders = str(params.get('placeholders', False)).lower() == 'true'

        with _upload_errors(UploadPhotoError), _open_photos(photos, content_type) as files:
            answer = self._start_upload('photosV2.getUploadUrl', params)
            url = _photo_url(answer, count, placeholders)
            req = self.__ok_api.http.post(url, files=files, timeout=self.__ok_api.upload_timeout)
            result = _parse_response(req, 'photo upload')
            _check_photos(result, count, answer.get('photo_ids'))
            return result

    def video(self, video, file_name, **kwargs):
        """Загрузка видео

        Notes:
            - Данный метод загружает только одно видео за раз

            - После получения video_id необходимо дополнительно вызвать метод video.update
            для завершения иницированной процедуры загрузки видео
            (https://apiok.ru/dev/methods/rest/video/video.update)

        Parameters:
            video (str or file-object): Путь к видео или file-like объект
            file_name (str): Название загружаемого файла
            **kwargs: Дополнительные именованые аргументы (https://apiok.ru/dev/methods/rest/video/video.getUploadUrl)

        Returns:
            dict: Словарь с ключами upload_status и video_id

        """
        with _upload_errors(UploadVideoError), ExitStack() as stack:
            stream = video if hasattr(video, 'read') else stack.enter_context(open(video, 'rb'))
            name = basename(file_name)
            params = {'file_name': name, 'file_size': super_len(stream)}
            params.update(kwargs)
            answer = self._start_upload('video.getUploadUrl', params)
            if not answer.get('video_id'):
                raise ApiError('Missing video_id', method='video.getUploadUrl')

            content_type = guess_type(name)[0] or 'application/octet-stream'
            req = self.__ok_api.http.post(
                answer['upload_url'],
                files={'data': (name, stream, content_type)},
                timeout=self.__ok_api.upload_timeout,
                allow_redirects=False,
            )
            _parse_response(req, 'video upload', expect_json=False)
            # OK uses 201 for an accepted range, not a completed upload.
            if req.status_code != 200:
                raise ApiError(
                    'Incomplete video upload', method='video upload', status_code=req.status_code
                )
            return {'upload_status': req.status_code, 'video_id': answer['video_id']}
