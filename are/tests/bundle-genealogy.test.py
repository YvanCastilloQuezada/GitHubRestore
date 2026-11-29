#!/usr/bin/env python3
import importlib.util, tempfile, subprocess, unittest
from pathlib import Path
SCRIPT=Path(__file__).parents[1]/"analysis"/"bundle_genealogy.py"
spec=importlib.util.spec_from_file_location("are_f122",SCRIPT)
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

class BundleGenealogyTests(unittest.TestCase):
 def run_git(self,cwd,*args):
  return subprocess.run(["git",*args],cwd=cwd,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True).stdout.strip()
 def test_analyze_bundle_outputs_genealogy_and_test_cochange(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td); repo=root/"repo"; repo.mkdir()
   self.run_git(repo,"init","-b","main")
   self.run_git(repo,"config","user.name","ARE Test"); self.run_git(repo,"config","user.email","are@example.invalid")
   (repo/"src").mkdir(); (repo/"tests").mkdir()
   (repo/"src"/"geometry.py").write_text("def f(): return 1\n")
   (repo/"tests"/"test_geometry.py").write_text("from geometry import f\n")
   self.run_git(repo,"add","."); self.run_git(repo,"commit","-m","add geometry and tests")
   bundle=root/"test.bundle"; self.run_git(repo,"bundle","create",str(bundle),"--all")
   out=root/"out"; jp,mp,report=mod.bundle_analyze(bundle,out)
   self.assertTrue(jp.exists()); self.assertTrue(mp.exists())
   self.assertEqual(len(report["commits"]),1)
   commit=list(report["commits"].values())[0]
   self.assertEqual(len(commit["test_files"]),1)
   self.assertIn("geometry",commit["themes"])
   self.assertEqual(len(report["recovery_triage"]),1)
if __name__=="__main__": unittest.main()
