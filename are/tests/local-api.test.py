#!/usr/bin/env python3
import importlib.util,tempfile,subprocess,unittest
from pathlib import Path
SPEC=importlib.util.spec_from_file_location("are_local_api",Path(__file__).parents[1]/"local_api.py")
MOD=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(MOD)
class LocalApiTests(unittest.TestCase):
 def git(self,p,*args):
  return subprocess.run(["git","-C",str(p),*args],check=True,capture_output=True,text=True).stdout.strip()
 def test_discovery_and_load_are_read_only(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td); repo=root/"fixture"; repo.mkdir()
   self.git(repo,"init","-b","main"); self.git(repo,"config","user.name","ARE Fixture"); self.git(repo,"config","user.email","fixture@example.invalid")
   (repo/"README.md").write_text("fixture\n"); self.git(repo,"add","."); self.git(repo,"commit","-m","fixture commit")
   status_before=self.git(repo,"status","--porcelain")
   discovered=MOD.discover([str(root)])
   self.assertEqual(len(discovered),1); self.assertEqual(discovered[0]["path"],str(repo))
   loaded=MOD.load_repo(str(repo))
   self.assertTrue(loaded["loaded"]); self.assertEqual(loaded["commit_counts"]["all"],1)
   self.assertEqual(loaded["recent_commits"][0]["subject"],"fixture commit")
   self.assertEqual(status_before,self.git(repo,"status","--porcelain"))
 def test_rejects_non_git_path(self):
  with tempfile.TemporaryDirectory() as td:
   with self.assertRaises(ValueError): MOD.load_repo(td)
if __name__=="__main__": unittest.main()
