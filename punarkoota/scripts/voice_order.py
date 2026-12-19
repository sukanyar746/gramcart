"""Talk to the PunarKoota ordering bot on your laptop: speak or type, hear the answers.

  python scripts/voice_order.py --list-mics            show microphones
  python scripts/voice_order.py --test-mic --lang kn   check the microphone and speech to text
  python scripts/voice_order.py --lang kn              order by voice (add --mic 3 to pick a microphone)

See README.md, section "Voice ordering". Press Enter on an empty line to speak. Type q to quit.
Recordings are saved in audio/ (git-ignored).
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.dialog import OrderDialog
from app.grocery import load_catalog
from app.messages import fmt_qty


def listen(args):
    """Record one utterance and return the transcript ('' if nothing usable)."""
    from app import audio
    from app.stt import transcribe
    path = Path("audio") / f"order_{time.strftime('%Y%m%d_%H%M%S')}.wav"
    try:
        rec = audio.record(path, args.mic, args.silence, args.max_seconds)
    except ImportError:
        print("Install the voice libraries first: pip install -r requirements-voice.txt")
        return ""
    except Exception as exc:
        print(f"Microphone problem: {exc}\nTry: python scripts/voice_order.py --list-mics")
        return ""
    if rec is None:
        print("I did not hear anything. Check your microphone with: python scripts/voice_order.py --test-mic")
        return ""
    print(f"Recorded {rec.seconds:.1f} s. {rec.warning}".strip())
    print("Understanding your voice...")
    try:
        text = transcribe(str(path), args.lang if args.lang != "auto" else None)
    except Exception as exc:
        print(f"Speech to text failed: {exc}")
        return ""
    print(f'I heard: "{text}"' if text else "I could not understand. Please try again.")
    return text


def test_mic(args):
    from app import audio
    from app.stt import transcribe
    from app.tts import play
    path = Path("audio") / "mic_test.wav"
    print("Say a sentence, for example: 2 kg rice and 1 litre milk.")
    rec = audio.record(path, args.mic, fixed_seconds=5)
    print(f"Loudest point: {rec.peak:.2f} (should be above 0.05; below 0.01 means the wrong or a muted microphone).")
    print(rec.warning or "Volume looks fine.")
    print("Playing it back. Do you hear yourself clearly?")
    try:
        import wave
        with wave.open(str(path)) as w:
            play(path.read_bytes())
    except Exception as exc:
        print(f"(could not play it back: {exc}. Open {path} yourself.)")
    try:
        print(f'Speech to text heard: "{transcribe(str(path), args.lang if args.lang != "auto" else None)}"')
    except Exception as exc:
        print(f"Speech to text failed: {exc}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", choices=["kn", "te", "hi", "en", "auto"], default="en",
                    help="language you speak (naming it is more accurate than auto)")
    ap.add_argument("--mic", type=int, help="microphone number from --list-mics")
    ap.add_argument("--silence", type=float, default=4.0, help="seconds of quiet that end the recording")
    ap.add_argument("--max-seconds", type=float, default=90.0, help="longest order you can speak")
    ap.add_argument("--list-mics", action="store_true")
    ap.add_argument("--test-mic", action="store_true")
    ap.add_argument("--no-speak", action="store_true", help="do not play voice replies")
    ap.add_argument("--save", help="write the confirmed list to this CSV file")
    args = ap.parse_args()

    if args.list_mics:
        from app import audio
        for i, name, rate, default in audio.input_devices():
            print(f"{i:3}  {name}  {rate} Hz{'   <- default' if default else ''}")
        return
    if args.test_mic:
        return test_mic(args)

    lang = args.lang if args.lang != "auto" else "en"
    cat = load_catalog()
    dialog = OrderDialog(cat)
    phone = "console"

    def say(reply):
        print("\n" + reply.text + "\n")
        if reply.images:  # the 'which variety?' question: show the pictures in the browser
            from app.varieties import show_menu
            cards = [(n, dialog.cat.name(vid, lang), cap.split(" - ", 1)[-1], vid)
                     for n, (vid, _p, cap) in enumerate(reply.images, 1)]
            path = show_menu(reply.text.splitlines()[0], cards)
            print(f"(Pictures opened in your browser. If not, open {path})\n")
        if not args.no_speak:
            from app.tts import speak
            speak(reply.speech, lang)

    say(dialog.start(phone, lang))
    while True:
        typed = input("You (type, or press Enter to speak): ").strip()
        text = typed if typed else listen(args)
        if not text:
            continue
        reply = dialog.handle(phone, text, lang)
        say(reply)
        if reply.cancelled:
            return
        if reply.done:
            if args.save:
                import csv
                with open(args.save, "w", newline="", encoding="utf-8-sig") as f:
                    w = csv.writer(f)
                    w.writerow(["item", "qty", "unit"])
                    w.writerows([[cat.name(k, lang), fmt_qty(v["qty"]), v["unit"]] for k, v in reply.order.items()])
                print("Saved", args.save)
            return


if __name__ == "__main__":
    main()
