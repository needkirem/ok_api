class OkApiException(Exception):
    pass


class ApiError(OkApiException):

    def __init__(self, message, *, code=None, method=None, data=None, status_code=None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.method = method
        self.data = data
        self.status_code = status_code


class OkUploadException(OkApiException):

    def __init__(self, message, *, cause=None):
        super().__init__(message)
        self.message = message
        self.cause = cause


class UploadPhotoError(OkUploadException):
    pass


class UploadVideoError(OkUploadException):
    pass
