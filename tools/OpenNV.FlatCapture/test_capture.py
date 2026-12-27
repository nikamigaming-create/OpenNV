"""Local contract checks. No graphics turn, game, display or recording."""
import tempfile,unittest
from pathlib import Path
import itinerary,fixture,director,speech

class Tests(unittest.TestCase):
    def test_script(self):
        plan=itinerary.load(Path(__file__).with_name('visit.json').read_bytes())
        self.assertEqual(itinerary.item(plan[0]),'world WastelandNV -17 -2')
        self.assertEqual(plan[-1],{'action':'finish'})
    def test_rejections(self):
        for src in ('[{"action":"watch","seconds":true}]','[{"action":"save"}]',
                    '[{"action":"status","action":"finish"}]','[{"action":"cell","id":"bad\\nquit"}]',
                    '[{"action":"look","yaw":NaN,"pitch":1}]','[{"action":"film","seconds":4,"name":"../other"}]',
                    '[{"action":"finish"},{"action":"status"}]','[{"action":"film","seconds":99,"name":"long"}]'):
            with self.subTest(src=src),self.assertRaises(ValueError):itinerary.load(src)
    def test_isolation(self):
        data=b'[General]\r\nbFull Screen=1\r\nbSaveOnTravel=1\r\n'
        out=fixture.change('Fallout.ini',data,'base')
        for s in (b'bAlwaysActive=1',b'bFull Screen=0',b'bSaveOnTravel=0'):self.assertIn(s,out)
        self.assertEqual(fixture.change('Fallout.ini',out,'base'),out)
        self.assertEqual(fixture.change('modlist.txt',b'+05 Test\n+04 Cast\n+Other','base'),b'-05 Test\r\n-04 Cast\r\n+Other\r\n')
    def test_ack_owner(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'runtime.log'
            f.write_bytes(b'0 pid 4\n3 ready 0 ttw=1\n10 do')
            self.assertEqual(director.messages(f,4)[-1]['event'],'ready')
            with self.assertRaises(ValueError):director.messages(f,5)
            f.write_bytes(b'0 pid 4\n20 save_or_load 1\n')
            with self.assertRaises(RuntimeError):director.messages(f,4)
    def test_only_submitted_speech(self):
        def record(t,kind,body=b''):
            return speech.event.pack(t,kind,11,22050,1,16,4410,0,len(body),0,22050)+body
        data=b'\x01\x00'*2205
        raw=record(10000000,1,data)+record(11000000,2)
        play,=speech.playbacks(speech.unpack(raw),1,1)
        self.assertEqual(play['offset'],2205)
        self.assertTrue((play['samples'][2205:4410]==1).all())
        self.assertEqual(play['samples'].sum(),2205)
        with self.assertRaises(ValueError):speech.unpack(raw[:-1])

if __name__=='__main__':unittest.main()
