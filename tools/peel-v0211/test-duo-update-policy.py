#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline regression of the .11 release selector and separate Duo guard."""
import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path
import re
import tarfile
import tempfile

from duo_update_policy import SETTINGS_ACTION, decide, valid_bundle_inventory, valid_profile

ARCHIVE = "3d5366e3077b9756090c784be836bba435cd497f781e0d3138c16a33516bd3fd"
UPDATER = "47eceec329ce1aae5b46c1258fdd4aac4816025eb9146942dea40156fc30ca60"
SOURCE_TAG = "v0.2.11"
MOCK_TAG = "v0.2.12"  # Test fixture, not a claim this release exists.
ASSET = f"Peel-3DS-{MOCK_TAG}-BananaOS-aarch64.zip"
TABLE = [
    {"tag_name":SOURCE_TAG,"assets":[{"name":f"Peel-3DS-{SOURCE_TAG}-BananaOS-aarch64.zip",
                                     "size":31234,"state":"uploaded","digest":"sha256:"+"a"*64}]},
    {"tag_name":MOCK_TAG,"prerelease":True,"assets":[{"name":ASSET,"size":31235,
                                                      "state":"uploaded","digest":"sha256:"+"b"*64}]},
]

def need(ok, reason):
    if not ok:
        raise AssertionError(reason)

def official_selector(archive):
    with archive.open("rb") as source:
        need(hashlib.file_digest(source,"sha256").hexdigest()==ARCHIVE,"not the exact official source bundle")
    with tarfile.open(archive,"r:gz") as bundle:
        item=bundle.getmember("./standalone/update.py")
        need(item.isfile() and item.size<128000,"unexpected official updater member")
        raw=bundle.extractfile(item).read()
    need(hashlib.sha256(raw).hexdigest()==UPDATER,"wrong upstream updater source")
    tree=ast.parse(raw)
    constants=[n for n in tree.body if isinstance(n,ast.Assign) and
               any(isinstance(x,ast.Name) and x.id in {"TAG","LIMIT"} for x in n.targets)]
    helpers=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in {"resolve","number"}]
    need(len(constants)==len(helpers)==2,"upstream selector layout changed")
    # Run only the pinned pure selection functions and their known constants;
    # do not import the updater, subprocess/network or any verifier/install code.
    scope={"re":re,"__builtins__":{"tuple":tuple,"map":map,"int":int,"type":type}}
    exec(compile(ast.Module(body=constants+helpers,type_ignores=[]),"<Peel v0.2.11 selector only>","exec"),scope)
    return scope["resolve"]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("official_v0211_archive",type=Path)
    a=p.parse_args()
    profile=json.loads(Path(__file__).with_name("duo-trial-update-profile.json").read_text())
    select=official_selector(a.official_v0211_archive)
    need(select(TABLE,True)[0]==MOCK_TAG and select(TABLE,False)[0]==SOURCE_TAG,
         "pure official selector behavior changed")
    rgds=copy.deepcopy(TABLE[-1]["assets"][0])
    rgds.update({"tag":MOCK_TAG,"claimed_board":"duolite","claimed_channel":"trial","claimed_signed":True})
    need(valid_profile(profile),"fixture profile invalid")

    with tempfile.TemporaryDirectory(prefix="peel-update-sandbox-") as temp:
        root=Path(temp)
        for n in ["download","launcher","cache","save"]:
            (root/n).mkdir()
            (root/n/"previous").write_bytes(("original:"+n).encode())
        def snapshot():
            return {p.relative_to(root).as_posix(): (p.read_bytes(),p.stat().st_mtime_ns)
                    for p in root.rglob("*") if p.is_file()}
        baseline=snapshot()
        effects=[]
        def call_legacy_backend():
            for n in ["download","launcher","cache","save"]:
                effects.append(n)
                (root/n/"previous").write_text("mutated")
                (root/n/"new").write_text("unexpected")
        count=0
        for action in ["check","release-notes","offer","download","install","autoupdate",SETTINGS_ACTION]:
            d=decide("duolite",profile,action,local_button=True,candidate=rgds)
            if d.offer_package or d.allow_download or d.allow_install:
                call_legacy_backend()
            need(d.status=="deny_external_package" and d.destination is None,"generic fixture offered")
            count+=1
        for action in ["autocheck","offer","download","install","recovery",SETTINGS_ACTION]:
            d=decide("duolite",profile,action)
            need(d.status=="deny_in_app_update" and d.destination is None,"upstream path escaped")
            count+=1
        for bad in [dict(profile, app_installs=True),dict(profile, app_downloads=0),dict(profile, channel="beta"),{}]:
            need(decide("duolite",bad,SETTINGS_ACTION,local_button=True).status=="deny_profile","bad profile accepted")
            count+=1
        for board in ["rgdsplus","rgds","",None]:
            need(decide(board,profile,SETTINGS_ACTION,local_button=True).status=="deny_profile","wrong board accepted")
            count+=1
        m=decide("duolite",profile,SETTINGS_ACTION,local_button=True)
        need(m.destination=="bananaos.settings.updates.trial" and
             not any((m.offer_package,m.allow_download,m.allow_install)), "local route gets package authority")
        need(effects==[] and snapshot()==baseline,"downloader/launcher/cache/save mutation")
        bundle=[("duo-trial-update-profile.json","profile"),("bin/peel-duo","frontend")]
        need(valid_bundle_inventory(profile,bundle),"inert bundle rejected")
        for row in [
            ("vendor/"+ASSET,"resource"),("vendor/"+ASSET+".sig","resource"),
            ("libexec/Update.py","resource"),("payload/renamed-helper","app-updater"),
            ("../duo-trial-update-profile.json","profile"),("BIN/PEEL-DUO","frontend"),
            ("C:/payload/peel-duo","frontend"),("asset/twice","untrusted-role"),
        ]:
            need(not valid_bundle_inventory(profile,bundle+[row]),"bad future bundle accepted")
            count+=1
        need(not valid_bundle_inventory(profile,[("DUO-TRIAL-UPDATE-PROFILE.JSON","profile"),bundle[-1]]),
             "wrong-case package profile accepted on case-sensitive targets")
        count+=1
    print(f"PEEL_DUO_TRIAL_GUARD_OK denials={count} allowed=local_settings_only upstream_selector=unchanged")
    print("PEEL_DUO_TRIAL_NO_EFFECTS download=0 launch=0 cache=unchanged save=unchanged network=0")
    print("PEEL_DUO_TRIAL_SCOPE source_only=yes live_app=untouched ota=untouched signature_policy=untouched")

if __name__=="__main__":
    main()
