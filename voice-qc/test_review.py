import unittest
from review import assess,error,words

class TestReview(unittest.TestCase):
    def test_equal(self):
        self.assertEqual(assess('तुम आ गए!','तुम आ गए।')['cer'],0)
    def test_script_not_scored(self):
        self.assertIsNone(assess('डरो मत','do not fear')['cer'])
    def test_omission(self):
        self.assertEqual(error(words('मैं घर जा रहा हूँ'),words('मैं घर जा हूँ')),.2)

if __name__=='__main__':unittest.main()
