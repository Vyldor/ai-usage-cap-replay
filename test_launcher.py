import os, subprocess, sys, tempfile, unittest
from pathlib import Path
from package_watch import build

class Launcher(unittest.TestCase):
    def invoke(self,*args,**env):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'vyldor.pyz'
            build(target)
            return subprocess.run([sys.executable,'-I',str(target),*args],env=env,capture_output=True,text=True,timeout=5)

    def test_examples(self):
        for provider in ['vapi','openrouter']:
            result=self.invoke('--provider',provider,'--demo')
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('SIMULATION',result.stdout)

    def test_none_or_ambiguous(self):
        for env in [{},dict(VAPI_PRIVATE_KEY='invalid',OPENROUTER_API_KEY='invalid')]:
            self.assertIn('Configure one',self.invoke(**env).stderr)

    def test_voice_budget(self):
        self.assertIn('per assistant',self.invoke('--budget','0',VAPI_PRIVATE_KEY='invalid').stderr)

    def test_offline(self):
        self.assertIn('cannot send',self.invoke('--demo','--email','a@example.org').stderr)

    def test_minutes(self):
        result=self.invoke('--minutes','49','--demo')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('minutes over',result.stdout)
        for args in [['--budget','1'],['--provider','openrouter']]:
            self.assertIn('Vapi only',self.invoke('--minutes','49','--demo',*args).stderr)
        self.assertEqual(self.invoke('--minutes','0','--demo').returncode,2)
