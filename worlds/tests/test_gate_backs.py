"""What one uses at a stop can be walked around, so it has a back."""
import unittest
from unittest import mock

from worlds.crosscountry import gates, lining
from worlds.crosscountry.records import SELF


class Shelf:
    def named(self, tag):
        models = 0xe7953, 0x35ea, 0x9874e, 0x17f2d, 0x19fa2, 0x1eff7, 0x31c2e
        return [(form, ((b'OBND', bytes(12)), (b'MODL', b'Own\\Thing%x.NIF\0' % form))) for form in models] if tag == b'CONT' else []


class Backs(unittest.TestCase):
    def test_the_freight_locker_has_a_back_and_the_rest_keep_their_own_model(self):
        made = {}
        with mock.patch.object(gates, 'rec', wraps=gates.rec) as rec:
            gates.posts([Shelf()])
        for call in rec.call_args_list:
            if call.args[0] == 'ACTI':
                made[call.args[1]] = call.args[2]
        locker = made[SELF + 0xa00 + gates.STASH]
        self.assertIn(lining.path('Own\\Thing19fa2.NIF').encode(), locker)
        self.assertIn(b'Freight Locker', locker)
        self.assertIn(b'Own\\Thing35ea.NIF', made[SELF + 0xa00 + gates.CAR])


if __name__ == '__main__':
    unittest.main()
