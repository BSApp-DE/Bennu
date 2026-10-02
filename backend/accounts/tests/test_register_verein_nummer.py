"""Serverseitige Validierung/Normalisierung der Vereinsnummer bei der Registrierung (Issue #88)."""
from accounts.tests.test_register_verein import RegisterVereinBase
from django.contrib.auth import get_user_model
from vereinsverwaltung.models import Verein

User = get_user_model()


class RegisterVereinNummerTests(RegisterVereinBase):
    def test_ungueltige_zeichen_422_nichts_angelegt(self):
        for i, nummer in enumerate(['abc-12/x', '1 2', 'A_1', 'ÄÖ1', '12.3', '１２３', 'A\n1', '<b>1']):
            r = self.register(
                username=f'user{i}', email=f'u{i}@test.de', verein_name=f'TV {i}', verein_nummer=nummer
            )
            self.assertEqual(r.status_code, 422, f'{nummer!r}: {r.content}')
        self.assertEqual(Verein.objects.count(), 0)
        self.assertEqual(User.objects.count(), 0)

    def test_zu_lange_nummer_422(self):
        self.assertEqual(self.register(verein_nummer='1' * 21).status_code, 422)

    def test_kleinbuchstaben_werden_grossgeschrieben_gespeichert(self):
        r = self.register(verein_nummer=' ab12 ')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(Verein.objects.get().identifier, 'DWTSTAB12')

    def test_gleiche_nummer_anderer_schreibweise_409(self):
        self.assertEqual(self.register(verein_nummer='ABC12').status_code, 200)
        r = self.register(
            username='zweiter', email='zwei@test.de', verein_name='TV Zwei', verein_nummer='abc12'
        )
        self.assertEqual(r.status_code, 409, r.content)
        self.assertEqual(Verein.objects.count(), 1)
