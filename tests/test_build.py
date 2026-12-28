import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import build

D = [{"domain": "rai.it", "broadcaster": "RAI", "country": "IT", "language": "Italian"}]

class T(unittest.TestCase):
    def test_parse_keeps_options_and_counts_bad(self):
        e, bad = build.parse('#EXTM3U\n#EXTINF:-1,قناة\n#EXTVLCOPT:http-referrer=x\nhttps://a.rai.it/1\njunk\n')
        self.assertEqual((len(e), bad, e[0]["extra"]), (1, 1, ["#EXTVLCOPT:http-referrer=x"]))
    def test_header_required(self):
        with self.assertRaises(ValueError): build.parse("<html>")
    def test_official(self):
        self.assertTrue(build.official("https://a.rai.it/x", D))
        for u in ("https://evilrai.it/x", "https://rai.it.evil.com/x", "https://u:p@rai.it/x", "https://rai.it/x?token=1"):
            self.assertIsNone(build.official(u, D), u)
    def test_name_with_comma_in_attribute(self):
        d = build.describe({"extinf": '#EXTINF:-1 tvg-logo="a,b.png",Rai News'}, D[0])
        self.assertEqual((d["name"], d["category"]), ("Rai News", "News"))
    def test_failed_source_is_preserved(self):
        prev = {"k": {"sources": ["a"]}, "j": {"sources": ["b"]}}
        self.assertEqual(list(build.merge({}, prev, {"a"})), ["k"])

if __name__ == "__main__":
    unittest.main()
