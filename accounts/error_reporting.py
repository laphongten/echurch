"""Minimize diagnostic output for sensitive multi-tenant data.

Preserve exception class and stack locations, suppress request values and
traceback locals rather than relying on variable names. This filter does
not sanitize arbitrary exception messages or application logs.
"""
from django.views.debug import SafeExceptionReporterFilter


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
