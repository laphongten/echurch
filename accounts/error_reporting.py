"""Minimize diagnostic output for sensitive multi-tenant data.

Preserve exception class and stack locations, suppress request values and
traceback locals rather than relying on variable names. This filter does
not sanitize arbitrary exception messages or application logs.
"""
from django.views.debug import SafeExceptionReporterFilter, ExceptionReporter


class PrivateExceptionReporterFilter(SafeExceptionReporterFilter):
    def get_cleansed_cookies(self, request):
        return {key: self.cleansed_substitute for key in request.COOKIES}

    def get_post_parameters(self, request):
        if request is None:
            return {}
        return {key: self.cleansed_substitute for key in request.POST}

    def get_traceback_frame_variables(self, request, tb_frame):
        return [(key, self.cleansed_substitute) for key in tb_frame.f_locals]

    def get_safe_request_meta(self, request):
        return {key: self.cleansed_substitute for key in request.META}


class PrivateExceptionReporter(ExceptionReporter):
    def get_traceback_data(self):
        data = super().get_traceback_data()
        # The default reporter separately renders GET and FILES and the
        # exception value, none of which is covered by a locals filter.
        for key in ("request_GET_items", "request_FILES_items"):
            data[key] = []
        data["exception_value"] = "Chi tiết lỗi đã được ẩn để bảo vệ dữ liệu."
        data["request"] = None
        data["request_meta"] = {}
        data["request_path"] = ""
        return data
