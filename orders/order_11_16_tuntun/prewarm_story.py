"""Run from the order directory. Existing valid audio is reused by core.reading."""
from core.companion import PRESETS, campaign, wake_line, ZONES
from core.reading import synthesize


def recordings():
    for act in campaign()["acts"]:
        for row in act["beats"] + act["choices"]:
            yield row["spokenText"], row["voice"]
            if row.get("spokenHint"):
                yield row["spokenHint"], row["voice"]
    for act in campaign()["acts"]:
        if "confirmation" in act:
            for voice in ("Cherry", "Ethan", "Serena"):
                yield act["confirmation"], voice
    for p in PRESETS:
        yield "走进光柱或点击地标，和我一起去看看今天的校园故事吧。", p["voice"]
        yield f"我是{p['name']}。今天过得怎么样？想找人搭把手，也可以直接告诉我。", p["voice"]
        other = next(zone for zone in ZONES if zone != "枫园3栋")
        for habits in ([], ["常在"+other], ["怕突发下雨忘带伞"], ["常在"+other, "怕突发下雨忘带伞"]):
            for scene in ("lunch", "rain", "night", "parcel"):
                line = wake_line(scene, dict(p, habits=habits))
                yield line["spokenText"], line["voice"]


if __name__ == "__main__":
    failed = []
    for i, (text, voice) in enumerate(dict.fromkeys(recordings()), 1):
        try:
            response = synthesize(text, voice)
            assert response.media_type == "audio/wav"
            print(i, voice, response.headers["X-TTS-Cache"], flush=True)
        except Exception as exc:
            failed.append(i)
            print(i, type(exc).__name__, str(exc), flush=True)
    if failed:
        raise SystemExit(f"Failed recordings: {failed}")
