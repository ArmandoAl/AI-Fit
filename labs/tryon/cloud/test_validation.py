import base64
import io
import json
import unittest
from unittest.mock import patch
from PIL import Image
from validation import decode_base64, decode_image, validate_body


class ValidationTests(unittest.TestCase):
    def setUp(self):
        b=io.BytesIO(); Image.new('RGB',(4,4),'red').save(b,'PNG'); self.png=b.getvalue()
        self.body={'person_b64':base64.b64encode(self.png).decode(),'garment_b64':base64.b64encode(self.png).decode(),'category':'tops'}

    def test_valid_request(self):
        args=validate_body(json.dumps(self.body).encode()); self.assertEqual(args[2:],('tops',30,42,'model'))
        self.assertEqual(decode_image(args[0]).size,(4,4))

    def test_base64_is_strict(self):
        for value in ['!!!!','aGVsbG8=\n',5,None,'']:
            with self.subTest(value=value),self.assertRaises(ValueError):decode_base64(value)

    def test_reject_corrupt_and_oversize_before_decode(self):
        with self.assertRaises(ValueError):decode_image(b'not image')
        with patch('validation.MAX_BYTES',10), self.assertRaises(ValueError):decode_image(self.png)

    def test_pixels_checked_before_conversion(self):
        with patch('validation.MAX_PIXELS',4), patch.object(Image.Image,'convert',side_effect=AssertionError('must not load')),self.assertRaises(ValueError):decode_image(self.png)

    def test_body_cap_before_json(self):
        with patch('validation.MAX_BODY',5),self.assertRaises(ValueError):validate_body(b'not-json-too-long')

    def test_schema_types_and_unknown_fields(self):
        for field,value in [('steps',True),('steps','30'),('steps',51),('seed',-1),('seed',2.5),('category','shoes'),('garment_photo_type','unknown'),('url','https://attacker')]:
            body={**self.body,field:value}
            with self.subTest(field=field,value=value),self.assertRaises(ValueError):validate_body(json.dumps(body))
        for body in [[],None,{},'x']:
            with self.assertRaises(ValueError):validate_body(json.dumps(body))

if __name__=='__main__':unittest.main()
