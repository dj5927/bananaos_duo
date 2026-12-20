#!/usr/bin/env python3
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent
TOOL = BASE / "duolite_emmc_preflight.py"


class OfflinePreflight(unittest.TestCase):
    def invoke(self, path, *args):
        return subprocess.run(
            [sys.executable, str(TOOL), str(path), *args], capture_output=True,
            text=True, encoding="utf-8", timeout=5,
        )

    def fake(self, gb=64):
        return json.loads((BASE / f"synthetic-{gb}gb.json").read_text(encoding="utf-8"))

    def payload(self, data, *args):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "report.json"
            if not isinstance(data, str):
                data = json.dumps(data)
            path.write_text(data, encoding="utf-8")
            original = path.read_bytes()
            result = self.invoke(path, *args)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(sorted(p.name for p in Path(td).iterdir()), ["report.json"])
            return result

    def inspect(self, result, kind="synthetic"):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stderr, "")
        out = json.loads(result.stdout)
        self.assertEqual(out["status"], "BLOCKED_FOR_INSTALL")
        self.assertEqual(out["profile_kind"], kind)
        self.assertIsNone(out["planning"]["verified_installable_bytes"])
        self.assertFalse(out["planning"]["existing_data_preservation_claimed"])
        self.assertFalse(out["planning"]["existing_partition_bytes_counted_as_reclaimable"])
        self.assertIn("all device-local data would be erased", out["next_gate"])
        return out

    def invalid(self, result, substring):
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn(substring, result.stderr)

    def test_both_fixtures_pinned_stay_blocked(self):
        for gb, sector in ((64, 512), (128, 4096)):
            out = self.inspect(self.invoke(BASE / f"synthetic-{gb}gb.json"))
            self.assertEqual(out["profile_match"], f"synthetic-{gb}gb")
            self.assertEqual(out["sector_size_bytes"], sector)
            self.assertEqual(out["raw_capacity_bytes"], gb * 1_000_000_000)
            for part in out["partitions"]:
                self.assertEqual(part["end_byte_exclusive"] - part["first_byte"], part["bytes"])
            self.assertEqual(
                sum(p["bytes"] for p in out["partitions"])
                + sum(g["bytes"] for g in out["unlisted_ranges_inside_declared_usable"])
                + sum(r["bytes"] for r in out["outside_declared_usable"]),
                out["raw_capacity_bytes"],
            )

    def test_order_and_json_spacing_canonicalize(self):
        data = self.fake()
        data["partitions"].reverse()
        self.assertEqual(self.inspect(self.payload(data))["profile_match"], "synthetic-64gb")

    def test_one_sector_change_does_not_match(self):
        data = self.fake()
        data["partitions"][0]["last_lba"] -= 1
        self.assertIsNone(self.inspect(self.payload(data), "unverified")["profile_match"])

    def test_gap_estimates_are_only_arithmetic(self):
        out = self.inspect(self.payload(self.fake(), "--requested-mib", "1024"))
        self.assertTrue(out["planning"]["comparison_only"]["one_declared_gap_large_enough_arithmetically"])
        out = self.inspect(self.payload(self.fake(), "--requested-mib", "64000"))
        self.assertFalse(out["planning"]["comparison_only"]["one_declared_gap_large_enough_arithmetically"])

    def test_fully_occupied_layout_does_not_count_partitions(self):
        data = self.fake()
        data["partitions"] = [{"name":"example", "first_lba":data["first_usable_lba"],
                               "last_lba":data["last_usable_lba"]}]
        out = self.inspect(self.payload(data, "--requested-mib", "1"), "unverified")
        self.assertEqual(out["planning"]["largest_unlisted_range_bytes"], 0)
        self.assertFalse(out["planning"]["comparison_only"]["one_declared_gap_large_enough_arithmetically"])

    def test_layout_arbitrary_extra_keys_rejected_without_echo(self):
        data = self.fake()
        data["serial"] = "private-unneeded-serial"
        result = self.payload(data)
        self.invalid(result, "unrecognized field")
        self.assertNotIn(data["serial"], result.stderr)
        data = self.fake()
        data["partitions"][0]["uuid"] = "no"
        self.invalid(self.payload(data), "unrecognized field")

    def test_duplicate_fields_and_non_numeric_sectors(self):
        self.invalid(self.payload('{"schema":0, "schema":1}'), "duplicate JSON field")
        self.invalid(self.payload('{"sector":NaN}'), "invalid numeric value")
        for value in (True, "512", 512.0, 1024):
            data = self.fake()
            data["logical_sector_bytes"] = value
            self.invalid(self.payload(data), "logical sector size" if value == 1024 else "expected an integer")

    def test_geometry_model_and_requested_capacity_validation(self):
        data = self.fake()
        for field, value, msg in (
            ("model", "Retroid Pocket Duo", "model/board not recognized"),
            ("board", "rgds", "model/board not recognized"),
            ("total_sectors", 1 << 80, "expected an integer"),
            ("capacity_gb", 128, "total bytes do not match"),
            ("first_usable_lba", 1, "expected an integer"),
            ("last_usable_lba", data["total_sectors"]-1, "expected an integer"),
        ):
            with self.subTest(field=field):
                copy_data = copy.deepcopy(data)
                copy_data[field] = value
                self.invalid(self.payload(copy_data), msg)
        self.invalid(self.payload(data, "--requested-mib", "-1"), "requested MiB")

    def test_partition_overlap_duplicate_name_and_bounds_rejected(self):
        data = self.fake()
        data["partitions"][1]["first_lba"] -= 1
        self.invalid(self.payload(data), "overlaps")
        data = self.fake()
        data["partitions"][1]["name"] = data["partitions"][0]["name"].upper()
        self.invalid(self.payload(data), "duplicate partition name")
        data = self.fake()
        data["partitions"][2]["last_lba"] = data["last_usable_lba"] + 1
        self.invalid(self.payload(data), "expected an integer")
        data = self.fake()
        data["partitions"][0]["name"] = "not/a/gpt-label"
        self.invalid(self.payload(data), "sanitized ASCII GPT label")

    def test_refuses_streams_devices_image_paths_and_unc(self):
        for path in ("-", "C:/NUL.json", r"\\.\PhysicalDrive0", r"\\remote\share\report.json",
                     "disk.img", "report.json:stream.json"):
            with self.subTest(path=path):
                self.invalid(self.invoke(path), "local regular .json file")

    def test_file_bounds_and_special_file_guards(self):
        self.invalid(self.payload(" " * (128 * 1024 + 1)), "must be between")
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            # Resolve legitimate temp symlinks first on systems such as macOS.
            base = base.resolve()
            directory = base / "dir.json"
            directory.mkdir()
            self.invalid(self.invoke(directory), "regular non-symlink")
            if hasattr(os, "mkfifo"):
                fifo = base / "pipe.json"
                os.mkfifo(fifo)
                self.invalid(self.invoke(fifo), "regular non-symlink")
            source = base / "source.json"
            source.write_text(json.dumps(self.fake()), encoding="utf-8")
            link = base / "link.json"
            try:
                link.symlink_to(source)
            except OSError:
                return
            self.invalid(self.invoke(link), "regular non-symlink")


if __name__ == "__main__":
    unittest.main(verbosity=2)
