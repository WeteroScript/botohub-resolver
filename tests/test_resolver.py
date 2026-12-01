import unittest
from links import parse_botohub_link, telegram_destination


class ResolverTests(unittest.TestCase):
    def test_valid_botohub_link(self):
        self.assertEqual(
            parse_botohub_link("Смотри https://t.me/botohub/app?startapp=593ndt-UokPDoCXP1cU"),
            "593ndt-UokPDoCXP1cU",
        )

    def test_invalid_botohub_links(self):
        for link in (
            "https://t.me/other/app?startapp=abcdef",
            "https://evil.example/botohub/app?startapp=abcdef",
            "https://t.me/botohub/app?startapp=bad%20param",
            "https://t.me/botohub/app?startapp=a&startapp=b",
            "https://t.me@evil.example/botohub/app?startapp=abcdef",
        ):
            with self.subTest(link=link):
                self.assertIsNone(parse_botohub_link(link))

    def test_redirect(self):
        self.assertEqual(telegram_destination("https://t.me/TGTOXIN"), "https://t.me/TGTOXIN")
        self.assertEqual(telegram_destination("https://t.me/+InviteKey"), "https://t.me/+InviteKey")
        self.assertEqual(telegram_destination("tg://resolve?domain=ExampleBot"), "tg://resolve?domain=ExampleBot")

    def test_not_redirect(self):
        for link in (None, "https://example.com", "https://t.me.evil.org/test", "https://t.me", "tg://evil?x=1"):
            with self.subTest(link=link):
                self.assertIsNone(telegram_destination(link))


if __name__ == "__main__":
    unittest.main()
