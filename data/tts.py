"""Create ElevenLabs audio for every card that doesn't have any yet.

Usage:
  python3 -I data/tts.py --dry-run     # list what would be generated and the character cost
  python3 -I data/tts.py --limit 1     # generate one, to check the voice
  python3 -I data/tts.py               # generate everything missing

Reads ELEVENLABS_API_KEY from .env in the project folder (never committed).
Audio is saved as audio/<hash of the Italian text>.mp3, so a corrected sentence gets new
audio and an unchanged one is never paid for twice. Run data/build.py afterwards.
"""
import hashlib, json, os, re, sys, time, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUDIO = os.path.join(ROOT, "audio")
VOICE_ID = "eRBrvT309kYX7gyHkdpH"   # "Matteo HD", same voice as the Anki HyperTTS preset
MODEL_ID = "eleven_v3"
URL = f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}?output_format=mp3_44100_128"


def audio_name(it):
    return hashlib.sha1(it.encode("utf-8")).hexdigest()[:16] + ".mp3"


def spoken(it):
    """Tidy the sheet's text for speech: long dot runs become a pause, stray spaces go."""
    t = re.sub(r"\.{3,}", "… ", it)
    t = re.sub(r"\s+([?!.,;])", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def api_key():
    try:
        for line in open(os.path.join(ROOT, ".env"), encoding="utf-8"):
            if line.strip().startswith("ELEVENLABS_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    sys.exit("No ELEVENLABS_API_KEY found in .env (see the top of this file).")


def generate(text, key):
    body = json.dumps({"text": text, "model_id": MODEL_ID}).encode("utf-8")
    for attempt in range(5):
        req = urllib.request.Request(URL, data=body, method="POST", headers={
            "xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:300]
            if e.code in (429, 500, 502, 503) and attempt < 4:
                time.sleep(5 * (attempt + 1)); continue
            raise SystemExit(f"ElevenLabs error {e.code}: {msg}")
        except urllib.error.URLError as e:
            if attempt < 4: time.sleep(5 * (attempt + 1)); continue
            raise SystemExit(f"Network error: {e}")


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    limit = int(args[args.index("--limit") + 1]) if "--limit" in args else None
    decks = json.load(open(os.path.join(HERE, "cards.json"), encoding="utf-8"))
    os.makedirs(AUDIO, exist_ok=True)
    src_path = os.path.join(AUDIO, "sources.json")
    sources = json.load(open(src_path, encoding="utf-8")) if os.path.exists(src_path) else {}

    todo, seen = [], set()
    for d in decks:
        for c in d["cards"]:
            name = audio_name(c["it"]) if c["it"] else None
            if name and name not in seen and not os.path.exists(os.path.join(AUDIO, name)):
                seen.add(name); todo.append((d["id"], c["n"], c["it"], name))
    chars = sum(len(spoken(t[2])) for t in todo)
    print(f"{len(todo)} cards need audio, about {chars} characters.")
    if dry:
        for deck, n, it, _ in todo[:15]: print(f"  {deck} #{n}: {spoken(it)}")
        return
    key = api_key()
    for i, (deck, n, it, name) in enumerate(todo[:limit] if limit else todo, 1):
        mp3 = generate(spoken(it), key)
        open(os.path.join(AUDIO, name), "wb").write(mp3)
        sources[name] = {"source": f"elevenlabs:{VOICE_ID}:{MODEL_ID}", "text": it}
        json.dump(sources, open(src_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"[{i}/{limit or len(todo)}] {deck} #{n} ✓", flush=True)
    print("done")


if __name__ == "__main__":
    main()
