from contextlib import ExitStack, contextmanager
from mimetypes import guess_type
from os.path import basename

from requests import RequestException
from requests.utils import super_len

from .ok_api import OkApi, _parse_response
from .ok_exceptions import ApiError, UploadPhotoError, UploadVideoError


_UPLOAD_TIMEOUT = 300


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

    def photo(self, photos, album='', group_id='', **kwargs):
        """Загрузка изображений

        Notes:
            - Данный метод может загружать множество изображений за раз

            - Возможно потребуется дополнительно вызвать метод photosV2.commit
            (https://apiok.ru/dev/methods/rest/photosV2/photosV2.commit)

        Parameters:
            photos (str, file-object or list): Путь к изображениям или file-like объекты
            album (str, optional): Id альбома, в который добавляется фото
            group_id (str, optional): Id группы, в которую добавляется фото
            **kwargs: Дополнительные именованые аргументы (https://apiok.ru/dev/methods/rest/photosV2/photosV2.getUploadUrl)

        Returns:
            JSON: Ответ сервера в виде JSON объекта

        """
        amount_photos = len(photos) if isinstance(photos, list) else 1

        params = {
            'count': amount_photos,
            'aid': album,
            'gid': group_id
        }
        params.update(kwargs)

        with _upload_errors(UploadPhotoError):
            answer = self._start_upload('photosV2.getUploadUrl', params)
            with FileOpener(photos, content_type='image') as open_photos:
                req = self.__ok_api.http.post(answer['upload_url'], files=open_photos,
                                              timeout=_UPLOAD_TIMEOUT)
            result = _parse_response(req, 'photo upload')
            if not isinstance(result, dict):
                raise ApiError('Invalid photo upload response', method='photo upload')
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
                answer['upload_url'], files={'data': (name, stream, content_type)},
                timeout=_UPLOAD_TIMEOUT, allow_redirects=False,
            )
            _parse_response(req, 'video upload', expect_json=False)
            # OK uses 201 for an accepted range, not a completed upload.
            if req.status_code != 200:
                raise ApiError('Incomplete video upload', method='video upload', status_code=req.status_code)
            return {'upload_status': req.status_code, 'video_id': answer['video_id']}


class FileOpener:

    def __init__(self, files_, content_type):
        if not isinstance(files_, list):
            files_ = [files_]
        self.files = files_
        self.content_type = content_type
        self.opened_files = list()

    def __enter__(self):
        return self.open_files()

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close_files()

    def open_files(self):
        files = list()
        for i, file in enumerate(self.files):
            if hasattr(file, 'read'):
                temp_file = file
            else:
                temp_file = open(file, 'rb')
                self.opened_files.append(temp_file)
            files.append((f'{i}_{temp_file.name}', (temp_file.name, temp_file, self.content_type)))
        return files

    def close_files(self):
        for file in self.opened_files:
            file.close()
        self.opened_files.clear()
