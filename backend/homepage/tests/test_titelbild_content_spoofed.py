"""Regressionstest: Titelbild-Upload verifiziert den tatsächlichen Bildinhalt,
nicht nur den client-gesendeten content_type (Issue #107)."""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT, encode_multipart, BOUNDARY

from homepage.models import HomepageWidgetBild
from tests_base import BaseAPITestCase

_FAKE_HTML_PAYLOAD = b'<script>alert(document.cookie)</script>'


def _titelbild_url(widget_id):
    return f'/api/homepage/config/widgets/{widget_id}/titelbild'


class TitelbildContentValidationTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()

    def test_spoofed_content_type_with_non_image_payload_rejected(self):
        upload = SimpleUploadedFile('titelbild.png', _FAKE_HTML_PAYLOAD, content_type='image/png')
        data = encode_multipart(BOUNDARY, {'cover_image': upload})
        r = self.client.patch(
            _titelbild_url('widget-spoof'),
            data=data, content_type=MULTIPART_CONTENT, **self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 400)
        self.assertFalse(HomepageWidgetBild.objects.filter(widget_id='widget-spoof').exists())
