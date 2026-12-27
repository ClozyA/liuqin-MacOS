"""Synthetic test data only; never connects to a tablet."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import collect
from layout import integer, read_report, storage

# Fictional test values, not a 12 GiB tablet partition layout.
TOTAL_SECTORS = 1_000_000_000
FIRST_BLOCK = 80_000
HFS_SECTORS = 32*(1<<30)//512
ROWS = (f"P\tliuqin\nM\t10900000\nB\t0\t_b\nD\tsda\t0\t4096\t{TOTAL_SECTORS}\n"
        f"E\tsda\tother\t800\t8000\nE\tsda\thfs\t{FIRST_BLOCK*8}\t{HFS_SECTORS}\n"
        f"E\tsda\tuserdata\t{FIRST_BLOCK*8+HFS_SECTORS+80}\t800000\n")
HERE = Path(__file__).resolve().parent


def run_cli(args, response=None, error=None):
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), patch("collect.subprocess.run") as run:
        if error is not None:
            if isinstance(error, Exception):
                run.side_effect = error
            else:
                run.return_value = error
        elif response is not None:
            run.return_value = subprocess.CompletedProcess([],0,response.encode("utf-8"),b"")
        else:
            run.side_effect = AssertionError("unexpected ADB invocation")
        rc = collect.main([str(x) for x in args])
        return rc, stdout.getvalue()+stderr.getvalue(), run


class Geometry(unittest.TestCase):
    def test_512_to_4k_inclusive(self):
        r = collect.parse(ROWS); f,l = storage(r)
        self.assertEqual((f,l), (FIRST_BLOCK, FIRST_BLOCK+HFS_SECTORS//8-1))
        self.assertEqual((l-f+1)*4096,32*(1<<30))
        self.assertEqual(r["ram"],{"linux_memtotal_kib":10900000})
        self.assertEqual(r["boot"],{"android_reported_lock":"unlocked","slot_suffix":"_b"})
        self.assertEqual(r["disk"]["partitions"][0]["name"],"other-1")

    def test_schema_and_integer_limits(self):
        for n in (True, False, None, -1, 1<<64, "0x032", "-2", "03"):
            with self.subTest(n=n), self.assertRaises(ValueError): integer(n,"n")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"bad.json"; p.write_text('{"disk":1,"disk":2}',encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"duplicate"): read_report(p)

    def test_disk_geometry_guards(self):
        for k,v in (("logical_bytes",512),("lun",1),("sectors512",500_000_000),
                    ("sectors512",2_000_000_000),("sectors512",TOTAL_SECTORS-1)):
            r = collect.parse(ROWS); r["disk"][k]=v
            with self.subTest(k=k,v=v), self.assertRaises(ValueError): storage(r)

    def test_partition_bounds_names_and_alignment(self):
        for k,v in (("start512", FIRST_BLOCK*8+1),("size512",HFS_SECTORS+8),("size512",0),
                    ("start512",TOTAL_SECTORS-8),("start512",800),("name","hfs_a")):
            r = collect.parse(ROWS); r["disk"]["partitions"][1][k]=v
            with self.subTest(k=k,v=v), self.assertRaises(ValueError): storage(r)
        r=collect.parse(ROWS); r["disk"]["partitions"][0]["name"]="hfs"
        with self.assertRaisesRegex(ValueError,"duplicate"): storage(r)

    def test_boundaries_do_not_adjoin_gpt_header(self):
        r=collect.parse(ROWS); hfs,user=r["disk"]["partitions"][1:]
        user["start512"]=hfs["start512"]+hfs["size512"]
        self.assertEqual(storage(r)[0],FIRST_BLOCK)
        r["disk"]["partitions"]=[user,hfs]; hfs["start512"]=8
        with self.assertRaisesRegex(ValueError,"header"): storage(r)

    def test_missing_or_ambiguous_inventory(self):
        for s in (ROWS.replace("liuqin","pipa"), ROWS.replace("other","secret-label"),
                  "P\tliuqin\n", ROWS+"unexpected output\n"):
            with self.subTest(s=s[:20]), self.assertRaises(ValueError):
                collect.parse(s)
        for s in ("P\tliuqin\nM\t\nB\tunknown\tunknown\n",
                  ROWS+"D\tsdc\t0\t4096\t1000000000\nE\tsdc\tuserdata\t900\t9000\n"):
            self.assertIsNone(collect.parse(s)["disk"])


class Cli(unittest.TestCase):
    def test_collect_and_recheck_without_device(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"样本 with space.json"
            rc,msg,run=run_cli(["--adb",r"C:\Android Tools\adb.exe","--output",dest],ROWS)
            self.assertEqual(rc,0,msg)
            self.assertIn("No firmware/boot verification.",msg)
            self.assertEqual(run.call_args.args[0],[r"C:\Android Tools\adb.exe","-d","shell","sh","-s"])
            self.assertEqual(run.call_args.kwargs["input"],collect.QUERY.encode("ascii"))
            self.assertEqual(storage(read_report(dest))[0],FIRST_BLOCK)
            rc,msg,run=run_cli(["--check",dest]); self.assertEqual(rc,0,msg); run.assert_not_called()

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"do-not-replace"; p.write_bytes(b"old")
            rc,_,run=run_cli(["--output",p])
            self.assertEqual(rc,2); self.assertEqual(p.read_bytes(),b"old"); run.assert_not_called()

    def test_hfs_absent_is_not_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"report.json"
            rc,msg,_=run_cli(["--output",dest],ROWS.replace("\thfs\t","\tother\t"))
            self.assertEqual(rc,2); self.assertIn("hfs not found",msg); self.assertTrue(dest.exists())
            self.assertEqual(run_cli(["--check",dest])[0],2)

    def test_usb_failure_or_multiple_are_not_persisted(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"report.json"
            for err in (subprocess.CompletedProcess([],1,b"",b"more than one device SECRET123"),
                        subprocess.TimeoutExpired("adb",30)):
                rc,msg,_=run_cli(["--output",dest],error=err)
                self.assertEqual(rc,2); self.assertFalse(dest.exists()); self.assertNotIn("SECRET123",msg)
            self.assertEqual(run_cli(["--output",dest],ROWS.replace("liuqin","pipa"))[0],2)
            self.assertFalse(dest.exists())

    def test_optimized_python_rejects_wrong_lun(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"sample.json"; r=collect.parse(ROWS); r["disk"]["lun"]=1
            p.write_text(json.dumps(r), encoding="utf-8")
            call=subprocess.run([sys.executable,"-O",str(HERE/"collect.py"),"--check",str(p)], capture_output=True)
            self.assertEqual(call.returncode,2); self.assertIn(b"not LUN 0",call.stdout)

    @unittest.skipUnless(os.name=="posix" and shutil.which("sh"),"POSIX shell/sysfs fixture")
    def test_real_query_with_synthetic_sysfs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); cls=root/"block"; cls.mkdir(); dk=cls/"sda"; (dk/"queue").mkdir(parents=True)
            scsi=root/"0:0:0:0"; scsi.mkdir(); (dk/"device").symlink_to(scsi,target_is_directory=True)
            (dk/"size").write_text(str(TOTAL_SECTORS)); (dk/"queue/logical_block_size").write_text("4096")
            for i,part in enumerate(collect.parse(ROWS)["disk"]["partitions"]):
                partdir=dk/f"sda{i+1}"; partdir.mkdir()
                (partdir/"partition").write_text(str(i+1))
                label="never-share-local-label" if i==0 else part["name"]
                (partdir/"uevent").write_text(f"PARTNAME={label}\nPARTUUID=never-share-uuid\n")
                for field,name in (("start512","start"),("size512","size")):
                    (partdir/name).write_text(str(part[field]))
            mi=root/"meminfo"; mi.write_text("MemTotal: 10900000 kB\n")
            cmd=collect.QUERY.replace("/sys/class/block",str(cls)).replace("/proc/meminfo",str(mi))
            props='getprop() { case "$1" in ro.product.device) echo liuqin;; ro.boot.flash.locked) echo 0;; ro.boot.slot_suffix) echo _b;; *) exit 8;; esac; }\n'
            r=subprocess.run(["sh","-s"], input=props+cmd, capture_output=True, text=True, check=True)
            self.assertNotIn("never-share",r.stdout); self.assertEqual(collect.parse(r.stdout),collect.parse(ROWS))


if __name__ == "__main__":
    unittest.main()
