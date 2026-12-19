import engine as e, blender_scene_builder as b, subprocess,sys

for k in e.PRESETS:
    out=e.SAMPLES/k
    p=e.read(out/'plan.json')

    if "--reuse" not in sys.argv:
        b.export(p,out)
        with (out/'survey.log').open('w') as log:
            subprocess.run([b.status()["executable"],'-b','--factory-startup','--python-exit-code','1','-P',str(out/'blender_scene.py'),'--','--survey'],stdout=log,stderr=subprocess.STDOUT,check=True)
    e.visuals.archive_demo(p,out)
    e.dump(out/"plan.json",p)
    e.package(out)
    print(k,flush=True)
