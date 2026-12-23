import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from gb_upn_validation_claim_audit.audit import audit, claims, evidence, prose


class AuditTests(unittest.TestCase):
    def test_claims(self):
        for subject in ('UPN', 'Unique Pupil Number', 'English UPN', 'UK UPN', 'GB UPN', 'gb.upn'):
            with self.subTest(subject=subject):
                self.assertEqual(claims('We validate ' + subject), (True, False))
                self.assertEqual(claims(subject + ' is verified'), (True, False))
                self.assertEqual(claims('We do not check ' + subject), (False, True))
        self.assertEqual(claims('We validate pupil number'), (False, False))
        self.assertEqual(claims(prose('```python\nvalidate UPN\n```\n~~~\ncheck gb.upn\n~~~')), (False, False))

    def test_evidence(self):
        for source in ('import stdnum.gb.upn\nstdnum.gb.upn.validate(x)', 'import stdnum.gb.upn as c\nc.is_valid(x)', 'from stdnum.gb import upn as c\nc.validate(x)', 'from stdnum.gb.upn import validate as v\nv(x)', 'validate_upn(x)', 'is_valid_unique_pupil_number(x)', 'check_gb_upn(x)'):
            self.assertTrue(evidence(source), source)
        for source in ('from stdnum.gb.upn import validate as v\nv = other\nv(x)', 'from stdnum.gb import upn as c\nc = other\nc.validate(x)', 'validate_upn = other\nvalidate_upn(x)', 'broken !'):
            self.assertFalse(evidence(source), source)
        for module in ('stdnum.gb.nhs', 'stdnum.gb.sedol', 'stdnum.gb.utr', 'stdnum.gb.vat', 'stdnum.fr.tva'):
            package, name = module.rsplit('.', 1)
            for source in ('import %s\n%s.validate(x)' % (module, module), 'import %s as c\nc.is_valid(x)' % module, 'from %s import validate as validate_upn\nvalidate_upn(x)' % module, 'from %s import %s as c\nc.validate(x)' % (package, name)):
                self.assertFalse(evidence(source), source)

    def test_findings_and_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'README.md').write_text('We validate UPN.\n')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'HIGH')
            (root / 'tests').mkdir()
            (root / 'tests/test_sample.py').write_text('from stdnum.gb.upn import validate\nvalidate(x)\n')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'MEDIUM')
            cmd = [sys.executable, '-m', 'gb_upn_validation_claim_audit', 'audit', temp]
            env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'), PYTHONDONTWRITEBYTECODE='1')
            def run(*args):
                return subprocess.run(cmd + list(args), env=env, text=True, capture_output=True)
            finding = 'documented-gb-upn-validation-claim-false'
            self.assertEqual(run().returncode, 1)
            self.assertEqual(run('--ignore', finding).returncode, 0)
            self.assertEqual(json.loads(run('--json', '--verbose').stdout)['findings'][0]['id'], finding)
            (root / 'README.md').write_text('It does not validate UPN.\n')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'MEDIUM')
            (root / 'app.py').write_text('from stdnum.gb.upn import is_valid\nis_valid(x)\n')
            self.assertEqual(audit(root)['findings'][0]['id'], 'documented-no-gb-upn-validation-claim-false')
            self.assertEqual(audit(root)['findings'][0]['severity'], 'HIGH')
            (root / 'README.md').write_text('We check UPN.\n')
            self.assertFalse(audit(root)['findings'])
            self.assertEqual(run('--bad').returncode, 2)
            self.assertEqual(subprocess.run(cmd[:-1] + [str(root / 'missing')], env=env, capture_output=True).returncode, 2)

    def test_self_audit_and_version(self):
        self.assertFalse(audit(ROOT)['findings'])
        env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'), PYTHONDONTWRITEBYTECODE='1')
        result = subprocess.run([sys.executable, '-m', 'gb_upn_validation_claim_audit', '--version'], env=env, text=True, capture_output=True)
        self.assertEqual((result.returncode, result.stdout.strip()), (0, '0.1.0'))
        for args in (['audit', str(ROOT)], [str(ROOT)]):
            result = subprocess.run([sys.executable, '-m', 'gb_upn_validation_claim_audit'] + args, env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


@unittest.skipUnless(importlib.util.find_spec('stdnum'), 'python-stdnum not installed')
class LiveFacts(unittest.TestCase):
    def test_interface(self):
        import pkgutil
        import stdnum.gb
        from stdnum.gb import upn
        self.assertTrue({'nhs', 'sedol', 'upn', 'utr', 'vat'}.issubset({m.name for m in pkgutil.iter_modules(stdnum.gb.__path__)}))
        self.assertEqual((len(upn._la_numbers), min(upn._la_numbers), max(upn._la_numbers)), (152, 201, 938))
        self.assertTrue({0, 1, 100, 900, 999}.isdisjoint(upn._la_numbers))
        for name in ('compact', 'validate', 'is_valid', 'calc_check_digit'):
            self.assertTrue(callable(getattr(upn, name)))
        for name in ('format', 'calc_check_digits', 'checksum', 'info', 'split', 'mask', 'get_type'):
            self.assertFalse(hasattr(upn, name), name)

    def test_valid_and_errors(self):
        from stdnum.gb import upn
        from stdnum.exceptions import InvalidFormat, InvalidLength, InvalidChecksum, InvalidComponent
        for value, expected in (('B801200005001', 'B801200005001'), ('N201200005001', 'N201200005001'), ('F802200005001', 'F802200005001'), ('M80120000500A', 'M80120000500A'), ('m80120000500a', 'M80120000500A'), ('B801 2000 05001', 'B801200005001'), (' \tB801200005001\n', 'B801200005001')):
            self.assertEqual(upn.validate(value), expected)
            self.assertTrue(upn.is_valid(value))
        cases = ((InvalidLength, ('', ' ', 'B801', 'B80120000500', 'B8012000050011', 'B801-2000-05001', 'B801.2000.05001')), (InvalidFormat, ('X80120000A001', 'B8012000050AA')), (InvalidComponent, ('E000200005001', 'A000200005001', 'B000200005001', 'J001200005001', 'G100200005001', 'Z900200005001', 'T999200005001')), (InvalidChecksum, ('A801200005001', '1801200005001', 'B80120000500A', 'Ｂ８０１２００００５００１')))
        for error, values in cases:
            for value in values:
                with self.subTest(value=value), self.assertRaises(error):
                    upn.validate(value)
                self.assertFalse(upn.is_valid(value))
        for letter in 'ACDEFGHIJKLMNOPQRSTUVWXYZ':
            with self.subTest(letter=letter), self.assertRaises(InvalidChecksum):
                upn.validate(letter + '801200005001')

    def test_helpers(self):
        from stdnum.gb import upn
        for value, expected in (('', ''), ('abc', 'ABC'), ('b801 2000-05001', 'B8012000-05001'), ('B801/200005001', 'B801/200005001'), ('a_b=c\\d', 'A_B=C\\D'), ('a\tb\nc', 'A\tB\nC')):
            self.assertEqual(upn.compact(value), expected)
        for value, expected in (('801200005001', 'B'), ('80120000500A', 'M'), ('000200005001', 'E'), ('', 'A'), ('80120000501', 'A'), ('B801200005001', 'B')):
            self.assertEqual(upn.calc_check_digit(value), expected)
        self.assertTrue(set(upn.calc_check_digit(str(i).zfill(12)) for i in range(10000)).issubset(set('ABCDEFGHJKLMNPQRTUVWXYZ')))
