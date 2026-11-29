import tempfile,subprocess,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'are'))
import local_api as api
def git(p,*args):
 return subprocess.run(['git','-C',str(p),*args],check=True,capture_output=True,text=True).stdout.strip()
class ApiTest(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);self.repo=self.root/'repo';self.repo.mkdir()
  git(self.repo,'init','-b','main');git(self.repo,'config','user.name','Fixture');git(self.repo,'config','user.email','fixture@example.test')
  (self.repo/'file.txt').write_text('content');git(self.repo,'add','.');git(self.repo,'commit','-m','first');git(self.repo,'commit','--allow-empty','-m','second')
 def tearDown(self):self.t.cleanup()
 def test_discovery_and_complete_small_history(self):
  found=api.discover([self.root]);self.assertEqual(len(found),1);self.assertGreater(found[0]['refs_count'],0)
  loaded=api.load_repo(str(self.repo),[str(self.root)]);self.assertEqual(loaded['commit_count_total'],2);self.assertEqual(len(loaded['commits']),2);self.assertTrue(loaded['history_is_exhaustive'])
 def test_load_rejects_undiscovered_path(self):
  outside=self.root/'outside';outside.mkdir()
  with self.assertRaises(PermissionError):api.load_repo(str(outside),[str(self.repo)])
 def test_remote_credential_redaction(self):
  self.assertEqual(api.redact('https://user:secret@github.com/example/repo?token=abc'),'https://github.com/example/repo')
if __name__=='__main__':unittest.main()
