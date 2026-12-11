from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from validation import validate_document,validate_phone,login_key


class Validation(unittest.TestCase):
    def test_uruguayan_ci_format_and_checksum(self):
        self.assertEqual(validate_document('UY_CI','12345672'),'1.234.567-2')
        self.assertEqual(validate_document('UY_CI','1.234.567-2'),'1.234.567-2')
        self.assertEqual(validate_document('UY_CI','11111111'),'1.111.111-1')
        for value in ['12345673','abc12345672','00000000','1234','123456789']:
            with self.subTest(value=value),self.assertRaises(ValueError): validate_document('UY_CI',value)

    def test_brazilian_cpf_checksum(self):
        self.assertEqual(validate_document('BR_CPF','52998224725'),'529.982.247-25')
        self.assertEqual(validate_document('BR_CPF','10000098744'),'100.000.987-44')
        for value in ['52998224726','11111111111','123','ABC52998224725']:
            with self.subTest(value=value),self.assertRaises(ValueError): validate_document('BR_CPF',value)

    def test_other_document_formats(self):
        self.assertEqual(validate_document('BR_RG','12.345.678-X'),'12345678X')
        self.assertEqual(validate_document('PASSPORT','ab 123456'),'AB123456')
        self.assertEqual(validate_document('OTHER','DNI 12345678'),'DNI 12345678')
        for kind,value in [('PASSPORT','abcd'),('PASSPORT','<script>12345'),('OTHER','????'),('BR_RG','ABCDEF'),('INVALID','123456')]:
            with self.subTest(kind=kind),self.assertRaises(ValueError): validate_document(kind,value)

    def test_uruguayan_mobile_and_landline(self):
        for value in ['099123456','99123456','+59899123456','0059899123456']:
            self.assertEqual(validate_phone('UY',value),'+598 99 123 456')
        self.assertEqual(validate_phone('UY','46221234'),'+598 4622 1234')
        for value in ['hola099123456','12345','+5555999991234','11111111']:
            with self.subTest(value=value),self.assertRaises(ValueError): validate_phone('UY',value)

    def test_brazilian_mobile_and_landline(self):
        for value in ['55999991234','+55 (55) 99999-1234','005555999991234']:
            self.assertEqual(validate_phone('BR',value),'+55 (55) 99999-1234')
        self.assertEqual(validate_phone('BR','5541234567'),'+55 (55) 4123-4567')
        for value in ['(00)999991234','559999999','55112345678','+59899123456','ABC55999991234']:
            with self.subTest(value=value),self.assertRaises(ValueError): validate_phone('BR',value)

    def test_other_country_and_names(self):
        self.assertEqual(validate_phone('OTHER','+54 911 1234 5678'),'+5491112345678')
        with self.assertRaises(ValueError): validate_phone('OTHER','5491112345678')
        self.assertEqual(login_key('  ÁLVARO   Silva '),login_key('álvaro silva'))


if __name__=='__main__': unittest.main()
